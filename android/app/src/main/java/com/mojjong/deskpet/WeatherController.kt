package com.mojjong.deskpet

import android.app.Activity
import android.app.AlertDialog
import android.content.Context
import android.os.Handler
import android.os.Looper
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.OkHttpClient
import okhttp3.Request
import org.json.JSONObject
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import kotlin.math.roundToInt

/** Optional, non-commercial beta weather; no GPS, no PC address or token sent. */
internal class WeatherController(
    private val activity: Activity,
    private val display: (String, Int?, String, Boolean) -> Unit
) {
    private data class City(val name: String, val lat: String, val lon: String)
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
    private fun selected() = cities.firstOrNull { it.name == prefs.getString("city", "") }

    fun configure() {
        if (closed) return
        val labels = arrayOf("표시 안 함") + cities.map { it.name }.toTypedArray()
        var choice = labels.indexOf(selected()?.name ?: "표시 안 함").coerceAtLeast(0)
        AlertDialog.Builder(activity)
            .setTitle("날씨 · 개인·비상업용 베타")
            .setMessage("Open-Meteo 예측 기반 현재 날씨입니다. 도시를 선택하면 GPS 없이 해당 도시 좌표와 인터넷 IP가 날씨 서비스로 전송됩니다. 무료 API는 비상업용으로만 사용하세요.")
            .setPositiveButton("도시 선택") { _, _ ->
                AlertDialog.Builder(activity).setTitle("날씨 표시 도시")
                    .setSingleChoiceItems(labels, choice) { _, index -> choice = index }
                    .setNegativeButton("취소", null)
                    .setPositiveButton("적용") { _, _ ->
                        prefs.edit().putString("city", if (choice == 0) "" else labels[choice]).apply()
                        refresh()
                    }.show()
            }
            .setNegativeButton("취소", null)
            .show()
    }

    fun start() { if (!closed) { active = true; refresh() } }
    fun stop() { active = false; handler.removeCallbacks(tick) }
    fun close() {
        stop()
        closed = true
        client.dispatcher.cancelAll()
        worker.shutdownNow()
    }

    private fun showCached(city: City, now: Long) {
        val fetched = prefs.getLong(city.name + ".time", 0)
        if (fetched > 0 && now >= fetched && now - fetched < 24 * 60 * 60 * 1000L) {
            val temp = prefs.getInt(city.name + ".temp", Int.MIN_VALUE)
            val code = prefs.getInt(city.name + ".code", -1)
            display(city.name, temp.takeIf { it != Int.MIN_VALUE }, weatherCondition(code), now - fetched > 90 * 60 * 1000L)
        } else display(city.name, null, "날씨 정보 없음", false)
    }

    private fun refresh() {
        handler.removeCallbacks(tick)
        if (!active || closed) return
        val city = selected()
        if (city == null) {
            display("", null, "", false)
            return
        }
        val now = System.currentTimeMillis()
        showCached(city, now)
        handler.postDelayed(tick, 5 * 60 * 1000L)
        if (running || now < prefs.getLong(city.name + ".next", 0)) return
        running = true
        // Persist a backoff before requesting (also survives process restarts).
        prefs.edit().putLong(city.name + ".next", now + 15 * 60 * 1000L).apply()
        worker.execute {
            var retry = 15 * 60 * 1000L
            val reading = runCatching {
                val url = "https://api.open-meteo.com/v1/forecast".toHttpUrl().newBuilder()
                    .addQueryParameter("latitude", city.lat)
                    .addQueryParameter("longitude", city.lon)
                    .addQueryParameter("current", "temperature_2m,weather_code")
                    .addQueryParameter("temperature_unit", "celsius")
                    .addQueryParameter("timezone", "Asia/Seoul").build()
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
                val edit = prefs.edit()
                if (reading != null) {
                    edit.putInt(city.name + ".temp", reading.first)
                        .putInt(city.name + ".code", reading.second)
                        .putLong(city.name + ".time", finished)
                    retry = 30 * 60 * 1000L
                }
                edit.putLong(city.name + ".next", finished + retry).apply()
                if (active) refresh()
            }
        }
    }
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
