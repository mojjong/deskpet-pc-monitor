package com.mojjong.deskpet

import okhttp3.HttpUrl
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull

/** Only explicit PC origins, not arbitrary URLs, paths, credentials or redirects. */
internal data class PairingAddress(val origin: HttpUrl, val code: String?) {
    companion object {
        private fun unwrapAppLink(input: String): String {
            require(input.length <= 1024) { "주소가 너무 깁니다." }
            if (!input.startsWith("deskpet:", ignoreCase = true)) return input
            // Parse the envelope only; never load an external URL into the WebView.
            require(input.startsWith("deskpet://pair?")) { "DeskPet QR 주소가 아닙니다." }
            val link = ("https://" + input.removePrefix("deskpet://")).toHttpUrlOrNull()
                ?: throw IllegalArgumentException("DeskPet QR 주소가 올바르지 않습니다.")
            require(link.host == "pair" && link.port == 443 && link.username.isEmpty() &&
                link.password.isEmpty() && link.encodedPath == "/" && link.fragment == null &&
                link.querySize == 1 && link.queryParameterName(0) == "url") { "DeskPet QR 주소가 올바르지 않습니다." }
            val server = link.queryParameter("url").orEmpty()
            require(server.startsWith("http://") || server.startsWith("https://")) { "PC 주소가 올바르지 않습니다." }
            require(server.toHttpUrlOrNull()?.fragment?.startsWith("pair=") == true) { "페어링 코드가 필요합니다." }
            return server
        }

        fun parse(input: String, manualCode: String = ""): PairingAddress {
            val trimmed = unwrapAppLink(input.trim())
            require(trimmed.isNotEmpty() && trimmed.length <= 512) { "PC 주소를 입력하세요." }
            val raw = if (trimmed.contains("://")) trimmed else "http://$trimmed"
            val url = raw.toHttpUrlOrNull() ?: throw IllegalArgumentException("올바른 PC 주소가 아닙니다.")
            require(url.scheme == "http" || url.scheme == "https")
            require(url.username.isEmpty() && url.password.isEmpty() &&
                url.encodedPath == "/" && url.query == null) { "PC 주소 또는 페어링 QR URL만 입력하세요." }
            // A bare host uses the agent default port; an explicit port is retained.
            val authority = raw.substringAfter("://").substringBefore('/').substringBefore('#').substringBefore('?')
            val hasPort = if (authority.startsWith("[")) authority.substringAfter(']').startsWith(":") else authority.contains(':')
            val origin = url.newBuilder().fragment(null).apply { if (!hasPort) port(8765) }.build()
            val fragment = url.fragment
            require(fragment == null || fragment.startsWith("pair=")) { "일회용 #pair= URL을 사용하세요." }
            val fromUrl = fragment?.removePrefix("pair=")?.trim().orEmpty()
            val code = manualCode.trim().ifEmpty { fromUrl }.uppercase(java.util.Locale.ROOT)
            require(code.isEmpty() || code.matches(Regex("[A-Z0-9]{8}"))) { "페어링 코드는 영문/숫자 8자리입니다." }
            require(manualCode.isBlank() || fromUrl.isEmpty() || code.equals(fromUrl, true)) { "URL과 입력한 코드가 다릅니다." }
            return PairingAddress(origin, code.ifEmpty { null })
        }
    }
}
