package com.mojjong.deskpet

import java.io.EOFException
import java.io.IOException
import java.io.InterruptedIOException
import java.net.ConnectException
import java.net.NoRouteToHostException
import java.net.ProtocolException
import java.net.SocketException
import java.net.UnknownHostException
import javax.net.ssl.SSLException

internal class InvalidMetricsResponse(message: String) : IOException(message)

internal object MetricsFailure {
    fun code(e: Exception): String = when (e) {
        is InvalidMetricsResponse -> "pc_response"
        is InterruptedIOException -> "pc_timeout"
        is UnknownHostException -> "pc_dns"
        is NoRouteToHostException -> "pc_route"
        is ConnectException -> "pc_connection_refused"
        is SSLException -> "pc_tls"
        is EOFException -> "pc_eof"
        is ProtocolException -> "pc_protocol"
        is SocketException -> "pc_reset"
        is IOException -> "pc_io"
        else -> "pc_internal"
    }
    fun retryable(code: String): Boolean = code in setOf("pc_reset", "pc_eof", "pc_protocol", "pc_io", "pc_connection_refused")
}
