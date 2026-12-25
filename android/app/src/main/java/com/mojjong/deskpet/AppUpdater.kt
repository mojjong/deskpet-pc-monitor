package com.mojjong.deskpet

import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.content.ClipData
import android.content.pm.PackageInfo
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.provider.Settings
import androidx.core.content.FileProvider
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import org.json.JSONArray
import java.io.File
import java.io.IOException
import java.security.MessageDigest
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit

internal data class UpdateVersion(val major: Int, val minor: Int, val patch: Int, val beta: Int) : Comparable<UpdateVersion> {
    override fun compareTo(other: UpdateVersion): Int =
        compareValuesBy(this, other, { it.major }, { it.minor }, { it.patch }, { it.beta })
    companion object {
        private val pattern = Regex("^v?([0-9]+)\\.([0-9]+)\\.([0-9]+)(?:-beta\\.([0-9]+))?$")
        fun parse(value: String): UpdateVersion? {
            val match = pattern.matchEntire(value) ?: return null
            val (a, b, c, d) = match.destructured
            return UpdateVersion(a.toIntOrNull() ?: return null, b.toIntOrNull() ?: return null,
                c.toIntOrNull() ?: return null, if (d.isEmpty()) Int.MAX_VALUE else d.toIntOrNull() ?: return null)
        }
    }
}

/** GitHub sideload builds only. No background polling, no arbitrary URLs from the WebView. */
internal class AppUpdater(private val activity: Activity) {
    private data class Release(val tag: String, val version: UpdateVersion, val url: String, val digest: String, val size: Long)
    private val worker = Executors.newSingleThreadExecutor()
    private val client = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS).readTimeout(25, TimeUnit.SECONDS)
        .callTimeout(180, TimeUnit.SECONDS).followRedirects(false).followSslRedirects(false).build()
    private var generation = 0
    private var progress: AlertDialog? = null
    private var pending: File? = null
    private var closed = false

    fun check() {
        if (closed || progress != null) return
        val installed = try { installedInfo() } catch (_: Exception) { message("현재 앱 버전을 확인할 수 없습니다."); return }
        val currentName = installed.versionName.orEmpty()
        val current = UpdateVersion.parse(currentName) ?: run { message("이 앱의 버전을 비교할 수 없습니다."); return }
        val id = begin("업데이트 확인 중…")
        worker.execute {
            val result = runCatching { latest(current) }
            activity.runOnUiThread {
                if (!finish(id)) return@runOnUiThread
                result.onSuccess { release ->
                    if (release == null) message("현재 버전 $currentName · 최신 배포 버전입니다.")
                    else AlertDialog.Builder(activity)
                        .setTitle("새 버전 ${release.tag}")
                        .setMessage("현재 버전: $currentName\nAPK ${(release.size + 1023) / 1024} KB\n다운로드하고 설치할까요? 기존 PC 연결·GIF는 같은 서명에서 유지됩니다.")
                        .setNegativeButton("취소", null)
                        .setPositiveButton("다운로드 및 설치") { _, _ -> download(release) }.show()
                }.onFailure { message(it.message ?: "업데이트 확인 실패") }
            }
        }
    }

    private fun latest(current: UpdateVersion): Release? {
        val request = Request.Builder().url("https://api.github.com/repos/$REPO/releases?per_page=30")
            .header("Accept", "application/vnd.github+json").header("User-Agent", "DeskPet-Android").build()
        client.newCall(request).execute().use { response ->
            if (!response.isSuccessful) throw IOException("GitHub 업데이트 조회 실패 (HTTP ${response.code})")
            val input = response.body?.byteStream() ?: throw IOException("업데이트 정보 없음")
            val content = java.io.ByteArrayOutputStream()
            val buffer = ByteArray(8192)
            while (true) {
                val n = input.read(buffer)
                if (n < 0) break
                if (content.size() + n > 2_000_000) throw IOException("업데이트 정보가 너무 큽니다.")
                content.write(buffer, 0, n)
            }
            val list = JSONArray(content.toString("UTF-8"))
            var best: Release? = null
            for (i in 0 until list.length()) {
                val entry = list.optJSONObject(i) ?: continue
                if (entry.optBoolean("draft")) continue
                val tag = entry.optString("tag_name")
                val version = UpdateVersion.parse(tag) ?: continue
                if (version <= current) continue
                val assets = entry.optJSONArray("assets") ?: continue
                for (j in 0 until assets.length()) {
                    val asset = assets.optJSONObject(j) ?: continue
                    if (asset.optString("name") != "DeskPet.apk" || asset.optString("state") != "uploaded") continue
                    val url = asset.optString("browser_download_url")
                    if (url != "https://github.com/$REPO/releases/download/$tag/DeskPet.apk") continue
                    val digest = asset.optString("digest").lowercase(java.util.Locale.ROOT)
                    val size = asset.optLong("size", -1)
                    if (!digest.matches(Regex("sha256:[0-9a-f]{64}")) || size !in 1..MAX_APK_BYTES) continue
                    val candidate = Release(tag, version, url, digest.removePrefix("sha256:"), size)
                    if (best == null || candidate.version > best.version) best = candidate
                }
            }
            return best
        }
    }

    private fun download(release: Release) {
        if (closed || progress != null) return
        val id = begin("APK 다운로드 및 검증 중…")
        worker.execute {
            val result = runCatching { fetchAndVerify(release) }
            activity.runOnUiThread {
                if (!finish(id)) return@runOnUiThread
                result.onSuccess { file ->
                    pending = file
                    if (activity.packageManager.canRequestPackageInstalls()) installPending()
                    else AlertDialog.Builder(activity).setTitle("출처 허용 필요")
                        .setMessage("DeskPet에서 앱 설치를 허용한 후 돌아오면 Android 설치 확인 화면이 열립니다.")
                        .setNegativeButton("나중에", null)
                        .setPositiveButton("설정 열기") { _, _ ->
                            try {
                                @Suppress("DEPRECATION")
                                activity.startActivityForResult(Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                                    Uri.parse("package:${activity.packageName}")), REQUEST_INSTALL_PERMISSION)
                            } catch (_: Exception) { message("앱 설치 권한 설정을 열 수 없습니다.") }
                        }.show()
                }.onFailure { message(it.message ?: "다운로드 실패") }
            }
        }
    }

    private fun fetchAndVerify(release: Release): File {
        val dir = File(activity.cacheDir, "updates").apply { if (!exists() && !mkdirs()) throw IOException("저장 공간 없음") }
        val file = File(dir, "DeskPet-${release.tag}.apk")
        val tmp = File.createTempFile("download-", ".apk", dir)
        try {
            openDownload(release.url).use { response ->
                val input = response.body?.byteStream() ?: throw IOException("APK 다운로드 응답 없음")
                val hash = MessageDigest.getInstance("SHA-256")
                var count = 0L
                tmp.outputStream().use { out ->
                    val buf = ByteArray(32768)
                    while (true) {
                        val n = input.read(buf)
                        if (n < 0) break
                        count += n
                        if (count > release.size || count > MAX_APK_BYTES) throw IOException("APK 크기 불일치")
                        hash.update(buf, 0, n)
                        out.write(buf, 0, n)
                    }
                }
                if (count != release.size || hex(hash.digest()) != release.digest) throw IOException("APK SHA-256 검증 실패")
            }
            @Suppress("DEPRECATION")
            val archive = activity.packageManager.getPackageArchiveInfo(tmp.absolutePath, signatureFlags())
                ?: throw IOException("APK 패키지 검증 실패")
            val installed = installedInfo()
            if (archive.packageName != activity.packageName || versionCode(archive) <= versionCode(installed) ||
                archive.versionName != release.tag.removePrefix("v")) throw IOException("패키지 이름 또는 버전이 일치하지 않습니다.")
            val oldSigners = signers(installed)
            if (oldSigners.isEmpty() || oldSigners != signers(archive)) throw IOException("서명이 다릅니다. 설치하지 않았습니다.")
            if (file.exists() && !file.delete()) throw IOException("기존 다운로드 파일 삭제 실패")
            if (!tmp.renameTo(file)) throw IOException("APK 저장 실패")
            return file
        } finally { tmp.delete() }
    }

    private fun openDownload(url: String): Response {
        var current = url.toHttpUrlOrNull() ?: throw IOException("잘못된 다운로드 주소")
        repeat(6) {
            if (current.scheme != "https" || current.host !in DOWNLOAD_HOSTS ||
                current.username.isNotEmpty() || current.password.isNotEmpty()) throw IOException("허용되지 않은 다운로드 주소")
            val request = Request.Builder().url(current).header("User-Agent", "DeskPet-Android").build()
            val response = client.newCall(request).execute()
            if (response.isSuccessful) return response
            val next = if (response.code in 300..399) response.header("Location")?.let { current.resolve(it) } else null
            val code = response.code
            response.close()
            current = next ?: throw IOException("APK 다운로드 실패 (HTTP $code)")
        }
        throw IOException("다운로드 리디렉션 초과")
    }

    fun onInstallPermissionResult() {
        if (closed) return
        if (activity.packageManager.canRequestPackageInstalls()) installPending()
        else message("앱 설치 권한이 허용되지 않았습니다.")
    }

    private fun installPending() {
        val file = pending?.takeIf { it.isFile } ?: return
        try {
            val uri = FileProvider.getUriForFile(activity, "${activity.packageName}.updates", file)
            val intent = Intent(Intent.ACTION_VIEW).setDataAndType(uri, "application/vnd.android.package-archive")
                .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            intent.clipData = ClipData.newRawUri("DeskPet update", uri)
            activity.startActivity(intent)
            pending = null
        } catch (_: Exception) { message("Android 설치 화면을 열 수 없습니다.") }
    }

    private fun begin(text: String): Int {
        val id = ++generation
        progress = AlertDialog.Builder(activity).setTitle("DeskPet 업데이트").setMessage(text)
            .setCancelable(false).setNegativeButton("취소") { _, _ ->
                generation++
                progress = null
                client.dispatcher.cancelAll()
            }.show()
        return id
    }
    private fun finish(id: Int): Boolean {
        if (closed || generation != id || activity.isFinishing || activity.isDestroyed) return false
        progress?.dismiss()
        progress = null
        return true
    }
    private fun message(text: String) {
        if (!closed && !activity.isFinishing && !activity.isDestroyed)
            AlertDialog.Builder(activity).setTitle("DeskPet 업데이트").setMessage(text).setPositiveButton("확인", null).show()
    }
    fun close() {
        closed = true
        generation++
        progress?.dismiss()
        progress = null
        client.dispatcher.cancelAll()
        worker.shutdownNow()
    }

    @Suppress("DEPRECATION")
    private fun signatureFlags() = if (Build.VERSION.SDK_INT >= 28) PackageManager.GET_SIGNING_CERTIFICATES else PackageManager.GET_SIGNATURES
    @Suppress("DEPRECATION")
    private fun installedInfo() = activity.packageManager.getPackageInfo(activity.packageName, signatureFlags())
    @Suppress("DEPRECATION")
    private fun versionCode(info: PackageInfo) = if (Build.VERSION.SDK_INT >= 28) info.longVersionCode else info.versionCode.toLong()
    @Suppress("DEPRECATION")
    private fun signers(info: PackageInfo): Set<String> {
        val signatures = if (Build.VERSION.SDK_INT >= 28) info.signingInfo?.apkContentsSigners else info.signatures
        return signatures.orEmpty().map { hex(MessageDigest.getInstance("SHA-256").digest(it.toByteArray())) }.toSet()
    }
    private fun hex(bytes: ByteArray) = bytes.joinToString("") { "%02x".format(it.toInt() and 255) }
    companion object {
        const val REQUEST_INSTALL_PERMISSION = 702
        private const val REPO = "mojjong/deskpet-pc-monitor"
        private const val MAX_APK_BYTES = 50L * 1024 * 1024
        private val DOWNLOAD_HOSTS = setOf("github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com", "github-releases.githubusercontent.com")
    }
}
