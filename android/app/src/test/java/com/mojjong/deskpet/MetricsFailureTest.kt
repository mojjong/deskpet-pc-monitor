package com.mojjong.deskpet

import java.io.EOFException
import java.io.IOException
import java.net.ConnectException
import java.net.NoRouteToHostException
import java.net.ProtocolException
import java.net.SocketException
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import javax.net.ssl.SSLException
import org.junit.Assert.*
import org.junit.Test

class MetricsFailureTest {
    @Test fun classifiesTransportErrors() {
        val cases = listOf(
            SocketException() to "pc_reset", EOFException() to "pc_eof",
            ProtocolException() to "pc_protocol", SocketTimeoutException() to "pc_timeout",
            NoRouteToHostException() to "pc_route", ConnectException() to "pc_connection_refused",
            UnknownHostException() to "pc_dns", SSLException("x") to "pc_tls",
            InvalidMetricsResponse("x") to "pc_response", IOException() to "pc_io",
            IllegalArgumentException() to "pc_internal"
        )
        for ((error, code) in cases) assertEquals(code, MetricsFailure.code(error))
        assertTrue(MetricsFailure.retryable("pc_reset"))
        assertTrue(MetricsFailure.retryable("pc_io"))
        for (code in listOf("pc_timeout", "pc_route", "pc_dns", "pc_tls", "pc_response", "pc_internal"))
            assertFalse(MetricsFailure.retryable(code))
    }
}
