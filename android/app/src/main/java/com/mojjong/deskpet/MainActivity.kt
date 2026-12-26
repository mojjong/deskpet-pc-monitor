package com.mojjong.deskpet

import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.content.Context
import android.net.ConnectivityManager
import android.net.Network
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.text.InputType
import android.view.View
import android.view.WindowInsets
import android.view.WindowInsetsController
import android.view.WindowManager
import android.webkit.JavascriptInterface
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView
import androidx.webkit.WebViewAssetLoader
import com.google.zxing.integration.android.IntentIntegrator
import okhttp3.HttpUrl
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.ResponseBody
import okio.Buffer
import org.json.JSONObject
import java.io.ByteArrayInputStream
import java.io.IOException
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit

class MainActivity : Activity() {
    private data class Connection(val origin: HttpUrl, val token: String)
    @Volatile private var connection: Connection? = null
    private val prefs by lazy { getSharedPreferences("deskpet_connection", Context.MODE_PRIVATE) }
    private lateinit var web: WebView
    private lateinit var connectivity: ConnectivityManager
    private var callbackRegistered = false
    private var pageReady = false
    private var firstPage = true
    private var setupDialog: AlertDialog? = null
    private var setupAddress: EditText? = null
    private var setupCode: EditText? = null
    private var setupStatus: TextView? = null
    private var pendingPairLink: String? = null
    private var resumed = false
    private val weatherDelegate = lazy {
        WeatherController(this) { city, temp, condition, stale ->
            if (pageReady && !isFinishing && !isDestroyed) {
                web.evaluateJavascript(
                    "window.deskpetNativeWeather && window.deskpetNativeWeather(${JSONObject.quote(city)}, ${temp ?: "null"}, ${JSONObject.quote(condition)}, $stale)", null
                )
            }
        }
    }
    private val weather by weatherDelegate
    private val updaterDelegate = lazy { AppUpdater(this) }
    private val updater by updaterDelegate
    private var picker: ValueCallback<Array<Uri>>? = null
    private val worker = Executors.newSingleThreadExecutor()
    private val http = OkHttpClient.Builder()
        .connectTimeout(3, TimeUnit.SECONDS)
        .readTimeout(4, TimeUnit.SECONDS)
        .writeTimeout(3, TimeUnit.SECONDS)
        .callTimeout(5, TimeUnit.SECONDS)
        .followRedirects(false)
        .followSslRedirects(false)
        .retryOnConnectionFailure(false)
        .build()

    private val networkCallback = object : ConnectivityManager.NetworkCallback() {
        override fun onAvailable(network: Network) = requestKick()
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        pendingPairLink = if (savedInstanceState == null) pairingLink(intent) else null
        val savedOrigin = prefs.getString("origin", null)?.toHttpUrlOrNull()
        val savedToken = prefs.getString("token", null)
        if (savedOrigin != null && !savedToken.isNullOrBlank()) connection = Connection(savedOrigin, savedToken)

        val assetLoader = WebViewAssetLoader.Builder()
            .addPathHandler("/assets/", WebViewAssetLoader.AssetsPathHandler(this))
            .build()
        val nativeScript = assets.open("native.js").bufferedReader().use { it.readText() }
        web = WebView(this)
        web.setBackgroundColor(0xff000000.toInt())
        web.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            allowFileAccess = false
            allowContentAccess = true // SAF file chooser; external navigation is blocked.
            javaScriptCanOpenWindowsAutomatically = false
            setSupportMultipleWindows(false)
            mixedContentMode = android.webkit.WebSettings.MIXED_CONTENT_NEVER_ALLOW
            mediaPlaybackRequiresUserGesture = true
        }
        WebView.setWebContentsDebuggingEnabled(false)
        web.addJavascriptInterface(NativeBridge(), "DeskPetNative")
        web.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean = true
            @Suppress("DEPRECATION")
            override fun shouldOverrideUrlLoading(view: WebView, url: String): Boolean = true
            override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest): WebResourceResponse {
                val url = request.url
                if (url.scheme != "https" || url.host != APP_HOST || url.port !in listOf(-1, 443)) {
                    return reply(403, """{"error":"blocked_origin"}""")
                }
                if (request.method != "GET") return reply(405, """{"error":"method_not_allowed"}""")
                if (url.path == "/api/v1/metrics") return metrics()
                if (url.path != "/assets/index.html") return reply(404, """{"error":"not_found"}""")
                val response = assetLoader.shouldInterceptRequest(url) ?: return reply(404, """{"error":"asset_missing"}""")
                response.responseHeaders = mapOf(
                    "Cache-Control" to "no-store",
                    "Content-Security-Policy" to "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src 'self' data: blob:; font-src data:; connect-src 'self'; frame-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'"
                )
                return response
            }
            override fun onPageFinished(view: WebView, url: String) {
                if (url != APP_URL || isFinishing || isDestroyed) return
                web.evaluateJavascript(nativeScript) {
                    if (isFinishing || isDestroyed) return@evaluateJavascript
                    pageReady = true
                    if (resumed) weather.start()
                    updatePage()
                    if (firstPage) {
                        firstPage = false
                        val link = pendingPairLink
                        pendingPairLink = null
                        if (link != null) showSetup(link)
                        else if (connection == null) showSetup()
                    }
                }
            }
        }
        web.webChromeClient = object : WebChromeClient() {
            override fun onShowFileChooser(
                webView: WebView, filePathCallback: ValueCallback<Array<Uri>>,
                fileChooserParams: FileChooserParams
            ): Boolean {
                picker?.onReceiveValue(null)
                picker = filePathCallback
                val intent = Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
                    addCategory(Intent.CATEGORY_OPENABLE)
                    type = "image/gif"
                    addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                }
                try {
                    @Suppress("DEPRECATION")
                    startActivityForResult(intent, PICK_GIF)
                } catch (_: android.content.ActivityNotFoundException) {
                    picker?.onReceiveValue(null)
                    picker = null
                }
                return true
            }
        }
        setContentView(web)
        // The window decor must exist before accessing its insets controller.
        immersive()
        web.loadUrl(APP_URL)
        connectivity = getSystemService(ConnectivityManager::class.java)
        try {
            connectivity.registerDefaultNetworkCallback(networkCallback)
            callbackRegistered = true
        } catch (_: RuntimeException) { /* resume still retries */ }
    }

    private inner class NativeBridge {
        @JavascriptInterface fun configureWeather() = runOnUiThread {
            if (!isFinishing && !isDestroyed) weather.configure()
        }
        @JavascriptInterface fun checkUpdate() = runOnUiThread {
            if (!isFinishing && !isDestroyed) updater.check()
        }
        @JavascriptInterface fun configure() = runOnUiThread { if (!isFinishing && !isDestroyed) showSetup() }
        @JavascriptInterface fun unpair() = runOnUiThread {
            if (isFinishing || isDestroyed) return@runOnUiThread
            AlertDialog.Builder(this@MainActivity)
                .setTitle("PC 페어링 해제")
                .setMessage("이 폰의 주소와 토큰만 삭제합니다. PC의 기기 등록은 별도로 해제하세요.")
                .setNegativeButton("취소", null)
                .setPositiveButton("해제") { _, _ ->
                    if (prefs.edit().clear().commit()) {
                        connection = null
                        updatePage("sim")
                    } else AlertDialog.Builder(this@MainActivity).setMessage("저장 정보 삭제 실패").setPositiveButton("확인", null).show()
                }.show()
        }
    }

    private fun requestKick() = runOnUiThread {
        if (pageReady && !isFinishing && !isDestroyed)
            web.evaluateJavascript("window.deskpet && window.deskpet.kick()", null)
    }

    private fun updatePage(mode: String = "") {
        if (!pageReady || isFinishing || isDestroyed) return
        val origin = JSONObject.quote(connection?.origin?.toString().orEmpty())
        web.evaluateJavascript("window.deskpetNativeConnection && window.deskpetNativeConnection($origin, ${JSONObject.quote(mode)})", null)
    }

    private fun pairingLink(intent: Intent?): String? {
        if (intent?.action != Intent.ACTION_VIEW || intent.data?.scheme != "deskpet") return null
        val raw = intent.dataString ?: return null
        val pair = runCatching { PairingAddress.parse(raw) }.getOrNull() ?: return null
        val code = pair.code ?: return null
        return "${pair.origin}#pair=$code"
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        val link = pairingLink(intent) ?: return
        if (pageReady) showSetup(link) else pendingPairLink = link
    }

    private fun showSetup(prefill: String? = null, scan: Boolean = false) {
        if (setupDialog?.isShowing == true) {
            if (prefill != null && setupDialog?.getButton(AlertDialog.BUTTON_POSITIVE)?.isEnabled == true) {
                setupAddress?.setText(prefill)
                setupCode?.setText("")
                if (scan) setupDialog?.getButton(AlertDialog.BUTTON_POSITIVE)?.performClick()
                else setupStatus?.text = "QR에서 받은 PC 주소입니다. 확인 후 연결하세요."
            }
            return
        }
        val container = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            val p = (20 * resources.displayMetrics.density).toInt()
            setPadding(p, 0, p, 0)
        }
        val address = EditText(this).apply {
            hint = "192.168.0.10:8765 또는 QR URL"
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_URI
            setSingleLine(true)
            setText(prefill ?: connection?.origin?.toString().orEmpty())
        }
        val code = EditText(this).apply {
            hint = "페어링 코드 8자리 (QR URL이면 생략)"
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_CAP_CHARACTERS or InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS
            setSingleLine(true)
        }
        val status = TextView(this).apply {
            text = if (prefill != null) "QR에서 받은 PC 주소입니다. 확인 후 연결하세요." else "PC 트레이의 QR을 스캔하거나 주소와 코드를 입력하세요."
        }
        val scanner = Button(this).apply {
            text = "QR 스캔"
            setOnClickListener {
                try {
                    IntentIntegrator(this@MainActivity)
                        .setDesiredBarcodeFormats(IntentIntegrator.QR_CODE)
                        .setPrompt("PC 트레이의 DeskPet QR을 스캔하세요")
                        .setBeepEnabled(false)
                        .setOrientationLocked(true)
                        .initiateScan()
                } catch (_: RuntimeException) {
                    status.text = "카메라를 열 수 없습니다. 주소와 코드를 직접 입력하세요."
                }
            }
        }
        container.addView(status)
        container.addView(scanner)
        container.addView(address)
        container.addView(code)
        val dialog = AlertDialog.Builder(this).setTitle("PC 연결 설정")
            .setView(container).setNegativeButton("취소", null).setPositiveButton("연결", null).create()
        setupDialog = dialog
        setupAddress = address
        setupCode = code
        setupStatus = status
        dialog.setOnDismissListener {
            setupDialog = null
            setupAddress = null
            setupCode = null
            setupStatus = null
            immersive()
        }
        dialog.show()
        dialog.window?.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_HIDDEN)
        dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener {
            val pair = try { PairingAddress.parse(address.text.toString(), code.text.toString()) }
            catch (e: IllegalArgumentException) {
                status.text = e.message ?: "주소를 확인하세요."
                return@setOnClickListener
            }
            val old = connection
            val pairCode = pair.code
            if (pairCode == null) {
                if (old?.origin == pair.origin) { dialog.dismiss(); updatePage("live") }
                else status.text = "새 PC는 일회용 페어링 코드가 필요합니다."
                return@setOnClickListener
            }
            dialog.getButton(AlertDialog.BUTTON_POSITIVE).isEnabled = false
            dialog.getButton(AlertDialog.BUTTON_NEGATIVE).isEnabled = false
            dialog.setCancelable(false)
            scanner.isEnabled = false
            status.text = "페어링 중…"
            worker.execute {
                val result = runCatching { pairWithPc(pair.origin, pairCode) }
                runOnUiThread {
                    if (isFinishing || isDestroyed || !dialog.isShowing) return@runOnUiThread
                    result.onSuccess { token ->
                        if (prefs.edit().putString("origin", pair.origin.toString()).putString("token", token).commit()) {
                            connection = Connection(pair.origin, token)
                            dialog.dismiss()
                            updatePage("live")
                        } else status.text = "토큰 저장 실패. PC에서 새 코드를 발급하세요."
                    }.onFailure { e ->
                        // Never display exception URLs or credentials.
                        status.text = if (e is PairRejected) e.message else "연결 실패 · PC 실행, 주소, 방화벽, Wi-Fi/Tailscale을 확인하세요."
                    }
                    if (dialog.isShowing) {
                        dialog.getButton(AlertDialog.BUTTON_POSITIVE).isEnabled = true
                        dialog.getButton(AlertDialog.BUTTON_NEGATIVE).isEnabled = true
                        dialog.setCancelable(true)
                        scanner.isEnabled = true
                    }
                }
            }
        }
        if (scan) dialog.getButton(AlertDialog.BUTTON_POSITIVE).performClick()
    }

    private class PairRejected(message: String) : IOException(message)

    private fun pairWithPc(origin: HttpUrl, code: String): String {
        val payload = JSONObject().put("code", code).put("device_name", "DeskPet Android").toString()
        val req = Request.Builder().url(origin.newBuilder().addPathSegments("api/v1/pair").build())
            .post(payload.toRequestBody("application/json".toMediaType())).header("Cache-Control", "no-store").build()
        http.newCall(req).execute().use { res ->
            if (!res.isSuccessful) throw PairRejected(if (res.code == 403) "코드가 만료됐거나 이미 사용되었습니다. 새 QR을 발급하세요." else "페어링 실패 (HTTP ${res.code})")
            val token = JSONObject(readLimited(res.body).toString(Charsets.UTF_8)).optString("token")
            if (!token.matches(Regex("[A-Za-z0-9_-]{20,256}"))) throw PairRejected("PC 토큰 응답이 올바르지 않습니다.")
            return token
        }
    }

    private fun metrics(): WebResourceResponse {
        val current = connection ?: return reply(401, """{"error":"not_paired"}""")
        val started = android.os.SystemClock.elapsedRealtime()
        val req = Request.Builder().url(current.origin.newBuilder().addPathSegments("api/v1/metrics").build())
            .header("Authorization", "Bearer ${current.token}")
            .header("Cache-Control", "no-store")
            .header("Connection", "close").build()
        var recovered = ""
        for (attempt in 0..1) {
            try {
                val remaining = 5000L - (android.os.SystemClock.elapsedRealtime() - started)
                if (remaining <= 0) return reply(504, """{"error":"pc_timeout"}""")
                val call = http.newCall(req)
                call.timeout().timeout(remaining, TimeUnit.MILLISECONDS)
                call.execute().use { res ->
                    if (res.code in 300..399) return reply(502, """{"error":"redirect_blocked"}""")
                    val bytes = readLimited(res.body)
                    val headers = mutableMapOf("Cache-Control" to "no-store")
                    if (recovered.isNotEmpty()) headers["X-DeskPet-Recovered"] = recovered
                    return WebResourceResponse("application/json", "UTF-8", res.code, "PC response",
                        headers, ByteArrayInputStream(bytes))
                }
            } catch (e: Exception) {
                val code = MetricsFailure.code(e)
                val elapsed = android.os.SystemClock.elapsedRealtime() - started
                // GET only: retry once for a fast connection failure. Never replay pairing POST.
                // Keep both attempts inside the existing 5s deadline.
                if (attempt == 0 && elapsed < 1500 && connection === current && MetricsFailure.retryable(code)) {
                    recovered = code
                    continue
                }
                android.util.Log.w("DeskPetNet", "metrics $code (${e.javaClass.simpleName}), ${elapsed}ms, attempt=${attempt+1}")
                return reply(if (code == "pc_timeout") 504 else 503, """{"error":"$code"}""")
            }
        }
        return reply(503, """{"error":"pc_internal"}""")
    }

    private fun readLimited(body: ResponseBody?): ByteArray {
        if (body == null) throw InvalidMetricsResponse("Missing response")
        val source = body.source()
        val buffer = Buffer()
        while (true) {
            val n = source.read(buffer, minOf(8192L, MAX_RESPONSE + 1 - buffer.size))
            if (n == -1L) return buffer.readByteArray()
            if (buffer.size > MAX_RESPONSE) throw InvalidMetricsResponse("Response too large")
        }
    }

    private fun reply(code: Int, json: String) = WebResourceResponse(
        "application/json", "UTF-8", code, "DeskPet response",
        mapOf("Cache-Control" to "no-store"), ByteArrayInputStream(json.toByteArray(Charsets.UTF_8))
    )

    @Deprecated("Legacy platform callback used for API 26 compatibility")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        val scanned = IntentIntegrator.parseActivityResult(requestCode, resultCode, data)
        if (scanned != null) {
            val value = scanned.contents
            if (value != null) {
                val valid = runCatching { PairingAddress.parse(value) }.getOrNull()
                if (valid?.code != null && (value.startsWith("http://") || value.startsWith("https://") || value.startsWith("deskpet://"))) {
                    showSetup("${valid.origin}#pair=${valid.code}", scan = true)
                } else {
                    setupStatus?.text = "DeskPet 일회용 페어링 QR을 스캔하세요."
                }
            }
            immersive()
            return
        }
        if (requestCode == AppUpdater.REQUEST_INSTALL_PERMISSION) {
            updater.onInstallPermissionResult()
            return
        }
        if (requestCode == PICK_GIF) {
            val uri = data?.data?.takeIf { it.scheme == "content" }
            picker?.onReceiveValue(if (resultCode == RESULT_OK && uri != null) arrayOf(uri) else null)
            picker = null
            immersive()
        }
    }

    @Suppress("DEPRECATION")
    private fun immersive() {
        // getDecorView installs the decor if it has not been created yet.
        val decor = window.decorView
        if (Build.VERSION.SDK_INT >= 30) {
            window.setDecorFitsSystemWindows(false)
            // The view controller may be null until attachment; onWindowFocusChanged retries.
            decor.windowInsetsController?.apply {
                systemBarsBehavior = WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
                hide(WindowInsets.Type.systemBars())
            }
        } else {
            decor.systemUiVisibility = (
                View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY or View.SYSTEM_UI_FLAG_FULLSCREEN or
                View.SYSTEM_UI_FLAG_HIDE_NAVIGATION or View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN or
                View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION or View.SYSTEM_UI_FLAG_LAYOUT_STABLE)
        }
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == WeatherController.REQUEST_LOCATION && weatherDelegate.isInitialized()) weather.onPermissionResult()
    }

    override fun onResume() {
        super.onResume()
        resumed = true
        if (pageReady) weather.start()
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        immersive()
        if (::web.isInitialized) web.onResume()
        requestKick()
    }
    override fun onPause() {
        resumed = false
        if (weatherDelegate.isInitialized()) weather.stop()
        if (::web.isInitialized) web.onPause()
        super.onPause()
    }
    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (hasFocus) immersive()
    }
    @Deprecated("Legacy platform callback used for API 26 compatibility")
    override fun onBackPressed() {
        if (!pageReady) { super.onBackPressed(); return }
        web.evaluateJavascript("(function(){if(window.deskpet.state().drawerOpen){window.deskpet.closeDrawer();return true;}return false;})()") {
            if (it != "true") finish()
        }
    }
    override fun onDestroy() {
        pageReady = false
        if (weatherDelegate.isInitialized()) weather.close()
        if (updaterDelegate.isInitialized()) updater.close()
        if (callbackRegistered) connectivity.unregisterNetworkCallback(networkCallback)
        picker?.onReceiveValue(null)
        picker = null
        http.dispatcher.cancelAll()
        worker.shutdownNow()
        setupDialog?.dismiss()
        if (::web.isInitialized) {
            web.removeJavascriptInterface("DeskPetNative")
            web.stopLoading()
            web.destroy()
        }
        super.onDestroy()
    }

    companion object {
        private const val APP_HOST = "appassets.androidplatform.net"
        private const val APP_URL = "https://appassets.androidplatform.net/assets/index.html"
        private const val PICK_GIF = 701
        private const val MAX_RESPONSE = 131072L
    }
}
