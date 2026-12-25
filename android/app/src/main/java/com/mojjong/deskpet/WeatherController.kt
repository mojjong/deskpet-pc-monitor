package com.mojjong.deskpet

import android.Manifest
import android.app.Activity
import android.app.AlertDialog
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.location.LocationManager
import android.net.Uri
import android.os.CancellationSignal
import android.provider.Settings
import androidx.core.content.ContextCompat
import androidx.core.location.LocationManagerCompat
import android.os.Handler
import android.os.Looper
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.OkHttpClient
import okhttp3.Request
import org.json.JSONObject
import java.util.Locale
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import kotlin.math.roundToInt

/** Optional foreground weather; approximate location only, never PC credentials. */
internal class WeatherController(
    private val activity: Activity,
    private val display: (String, Int?, String, Boolean) -> Unit
) {
    private data class City(val name: String, val lat: String, val lon: String, val key: String = name) {
        val area: String get() = "$lat,$lon"
    }
    private val cities = listOf(
        City("서울", "37.57", "126.98"), City("인천", "37.46", "126.71"),
        City("수원", "37.26", "127.03"), City("대전", "36.35", "127.38"),
        City("대구", "35.87", "128.60"), City("광주", "35.16", "126.85"),
        City("부산", "35.18", "129.08"), City("울산", "35.54", "129.31"),
        City("제주", "33.50", "126.53"), City("강릉", "37.75", "128.90"),
        City("청주", "36.64", "127.49"), City("전주", "35.82", "127.15"),
        City("춘천", "37.88", "127.73"), City("세종", "36.48", "127.29")
    )
    private val prefs = activity.getSharedPreferences("deskpet_weather", Context.MODE_PRIVATE)
    private val handler = Handler(Looper.getMainLooper())
    private val worker = Executors.newSingleThreadExecutor()
    private val client = OkHttpClient.Builder().callTimeout(8, TimeUnit.SECONDS)
        .followRedirects(false).followSslRedirects(false).retryOnConnectionFailure(false).build()
    private var active = false
    private var closed = false
    private var running = false
    private val tick = Runnable { refresh() }
    private var area: City? = null
    private var areaTime = 0L
    private var nextLocation = 0L
    private var locationSignal: CancellationSignal? = null
    private fun mode(): String = prefs.getString("mode", null)
        ?: if (prefs.getString("city", "").isNullOrEmpty()) "off" else "auto"
    private fun selected() = cities.firstOrNull { it.name == prefs.getString("city", "") }
    private fun permitted() = ContextCompat.checkSelfPermission(activity, Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED
    private fun cancelLocation() {
        locationSignal?.cancel()
        locationSignal = null
    }
    private fun locate() {
        if (!active || closed || !permitted() || locationSignal != null || mode() != "auto") return
        val now = System.currentTimeMillis()
        if (now < nextLocation) return
        nextLocation = now + 15 * 60 * 1000L
        val manager = activity.getSystemService(LocationManager::class.java) ?: run {
            display("현재 위치", null, "위치 서비스 없음", false)
            return
        }
        val providers = runCatching {
            manager.getProviders(true).filter { it == "fused" || it == LocationManager.NETWORK_PROVIDER }
                .sortedBy { if (it == LocationManager.NETWORK_PROVIDER) 0 else 1 }
        }.getOrDefault(emptyList())
        if (providers.isEmpty()) {
            if (area == null) display("현재 위치", null, "기기 위치 켜기", false)
            return
        }
        fun attempt(index: Int) {
            if (!active || closed || !permitted() || mode() != "auto") return
            if (index >= providers.size) {
                if (area == null) display("현재 위치", null, "위치 확인 불가", false)
                return
            }
            val signal = CancellationSignal()
            locationSignal = signal
            val timeout = Runnable {
                if (locationSignal === signal) {
                    signal.cancel()
                    locationSignal = null
                    attempt(index + 1)
                }
            }
            handler.postDelayed(timeout, 12_000L)
            try {
                LocationManagerCompat.getCurrentLocation(manager, providers[index], signal,
                    ContextCompat.getMainExecutor(activity)) { location ->
                    handler.removeCallbacks(timeout)
                    if (locationSignal === signal) {
                        locationSignal = null
                        val valid = location != null && location.latitude.isFinite() && location.longitude.isFinite() &&
                            location.latitude in -90.0..90.0 && location.longitude in -180.0..180.0
                        if (valid && location != null && active && !closed && permitted() && mode() == "auto") {
                            area = City("현재 위치", weatherCoordinate(location.latitude), weatherCoordinate(location.longitude), "auto")
                            areaTime = System.currentTimeMillis()
                            nextLocation = areaTime + 30 * 60 * 1000L
                            refresh()
                        } else attempt(index + 1)
                    }
                }
            } catch (_: RuntimeException) {
                handler.removeCallbacks(timeout)
                signal.cancel()
                if (locationSignal === signal) {
                    locationSignal = null
                    attempt(index + 1)
                }
            }
        }
        // Approximate location provider only. Do not request GPS/precise/background access.
        attempt(0)
    }

    fun onPermissionResult() {
        nextLocation = 0
        if (active && !closed) refresh()
    }

    fun configure() {
        if (closed) return
        val labels = arrayOf("현재 위치 자동", "표시 안 함") + cities.map { it.name }.toTypedArray()
        var choice = when (mode()) {
            "auto" -> 0
            "off" -> 0 // Make automatic location the suggested choice on first use.
            else -> labels.indexOf(selected()?.name ?: "").coerceAtLeast(0)
        }
        AlertDialog.Builder(activity)
            .setTitle("날씨 · 개인·비상업용 베타")
            .setMessage("현재 위치 자동을 선택하면 앱 사용 중 대략적인 위치 권한으로 지역을 찾습니다. 좌표는 0.1도 단위로 줄여 Open-Meteo에 IP와 함께 전송합니다. 정확한 위치·백그라운드 추적은 사용하지 않습니다. 권한을 거부하면 도시를 직접 선택할 수 있습니다.")
            .setPositiveButton("날씨 설정") { _, _ ->
                AlertDialog.Builder(activity).setTitle("날씨 표시 위치")
                    .setSingleChoiceItems(labels, choice) { _, index -> choice = index }
                    .setNegativeButton("취소", null)
                    .setNeutralButton("기기 권한 설정") { _, _ ->
                        runCatching { activity.startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                            Uri.parse("package:" + activity.packageName))) }
                    }
                    .setPositiveButton("적용") { _, _ ->
                        cancelLocation()
                        area = null
                        areaTime = 0
                        nextLocation = 0
                        val edit = prefs.edit()
                        when (choice) {
                            0 -> edit.putString("mode", "auto")
                            1 -> edit.putString("mode", "off")
                            else -> edit.putString("mode", "manual").putString("city", labels[choice])
                        }
                        if (choice != 0) {
                            for (suffix in listOf("area", "time", "temp", "code", "next")) edit.remove("auto." + suffix)
                        }
                        edit.apply()
                        if (choice == 0 && !permitted()) {
                            activity.requestPermissions(arrayOf(Manifest.permission.ACCESS_COARSE_LOCATION), REQUEST_LOCATION)
                        }
                        refresh()
                    }.show()
            }
            .setNegativeButton("취소", null)
            .show()
    }

    fun start() { if (!closed) { active = true; refresh() } }
    fun stop() {
        active = false
        handler.removeCallbacks(tick)
        if (locationSignal != null) nextLocation = 0
        cancelLocation()
    }
    fun close() {
        stop()
        closed = true
        client.dispatcher.cancelAll()
        worker.shutdownNow()
    }

    private fun showCached(city: City, now: Long, forceStale: Boolean = false) {
        val fetched = prefs.getLong(city.key + ".time", 0)
        if (fetched > 0 && now >= fetched && now - fetched < 24 * 60 * 60 * 1000L) {
            val temp = prefs.getInt(city.key + ".temp", Int.MIN_VALUE)
            val code = prefs.getInt(city.key + ".code", -1)
            display(city.name, temp.takeIf { it != Int.MIN_VALUE }, weatherCondition(code), forceStale || now - fetched > 90 * 60 * 1000L)
        } else display(city.name, null, "날씨 정보 없음", false)
    }

    private fun refresh() {
        handler.removeCallbacks(tick)
        if (!active || closed) return
        val now = System.currentTimeMillis()
        val selectedMode = mode()
        if (selectedMode == "off") {
            display("", null, "", false)
            return
        }
        handler.postDelayed(tick, 5 * 60 * 1000L)
        val city = if (selectedMode == "auto") {
            if (!permitted()) {
                cancelLocation()
                area = null
                if (prefs.contains("auto.area")) {
                    val edit = prefs.edit()
                    for (suffix in listOf("area", "time", "temp", "code", "next")) edit.remove("auto." + suffix)
                    edit.apply()
                }
                display("현재 위치", null, "위치 권한 설정", false)
                return
            }
            if (area == null || now - areaTime > 60 * 60 * 1000L) {
                if (prefs.getLong("auto.time", 0) > 0) showCached(City("현재 위치", "", "", "auto"), now, true)
                else display("현재 위치", null, "위치 확인 중", false)
                locate()
                return
            }
            locate()
            area ?: return
        } else selected() ?: return
        if (city.key == "auto" && prefs.getString("auto.area", "") != city.area) {
            prefs.edit().putString("auto.area", city.area).remove("auto.time")
                .remove("auto.temp").remove("auto.code").remove("auto.next").apply()
        }
        showCached(city, now)
        if (running || now < prefs.getLong(city.key + ".next", 0)) return
        running = true
        // Persist a backoff before requesting (also survives process restarts).
        prefs.edit().putLong(city.key + ".next", now + 15 * 60 * 1000L).apply()
        worker.execute {
            var retry = 15 * 60 * 1000L
            val reading = runCatching {
                val url = "https://api.open-meteo.com/v1/forecast".toHttpUrl().newBuilder()
                    .addQueryParameter("latitude", city.lat)
                    .addQueryParameter("longitude", city.lon)
                    .addQueryParameter("current", "temperature_2m,weather_code")
                    .addQueryParameter("temperature_unit", "celsius")
                    .addQueryParameter("timezone", "auto").build()
                client.newCall(Request.Builder().url(url).build()).execute().use { response ->
                    if (response.code == 429) retry = 3 * 60 * 60 * 1000L
                    check(response.isSuccessful)
                    val source = response.body?.source() ?: error("Missing weather")
                    // Weather response is small; bound download and JSON parsing.
                    check(!source.request(65537L))
                    val current = JSONObject(source.readUtf8()).getJSONObject("current")
                    val temp = current.getDouble("temperature_2m")
                    val code = current.getInt("weather_code")
                    check(temp.isFinite() && temp in -100.0..70.0 && code in 0..99)
                    temp.roundToInt() to code
                }
            }.getOrNull()
            handler.post {
                running = false
                if (closed) return@post
                val finished = System.currentTimeMillis()
                if (city.key == "auto" && (prefs.getString("auto.area", "") != city.area ||
                    mode() != "auto" || !permitted())) {
                    if (active) refresh()
                    return@post
                }
                val edit = prefs.edit()
                if (reading != null) {
                    edit.putInt(city.key + ".temp", reading.first)
                        .putInt(city.key + ".code", reading.second)
                        .putLong(city.key + ".time", finished)
                    retry = 30 * 60 * 1000L
                }
                edit.putLong(city.key + ".next", finished + retry).apply()
                if (active) refresh()
            }
        }
    }

    companion object {
        const val REQUEST_LOCATION = 709
    }
}

// At most one decimal place (~11 km); no raw coordinates stored or sent.
internal fun weatherCoordinate(value: Double): String {
    val rounded = (value * 10.0).roundToInt() / 10.0
    return String.format(Locale.US, "%.1f", if (rounded == 0.0) 0.0 else rounded)
}

internal fun weatherCondition(code: Int): String = when (code) {
    0 -> "맑음"
    1, 2 -> "구름 조금"
    3 -> "흐림"
    45, 48 -> "안개"
    in 51..57 -> "이슬비"
    in 61..67, in 80..82 -> "비"
    in 71..77, 85, 86 -> "눈"
    in 95..99 -> "뇌우"
    else -> "날씨 정보"
}
