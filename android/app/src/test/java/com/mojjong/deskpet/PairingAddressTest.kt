package com.mojjong.deskpet

import org.junit.Assert.*
import org.junit.Test

class PairingAddressTest {
    @Test fun parsesQrAndTailnet() {
        val pair = PairingAddress.parse("http://100.80.10.2:8765/#pair=AB12CD34")
        assertEquals("http://100.80.10.2:8765/", pair.origin.toString())
        assertEquals("AB12CD34", pair.code)
    }
    @Test fun defaultPortAndManualCode() {
        val pair = PairingAddress.parse("192.168.0.3", "ab12cd34")
        assertEquals(8765, pair.origin.port)
        assertEquals("AB12CD34", pair.code)
    }
    @Test fun ipv6AndExplicitPort() {
        val pair = PairingAddress.parse("http://[fd7a:115c:a1e0::1]:8877/")
        assertEquals(8877, pair.origin.port)
        assertNull(pair.code)
    }
    @Test fun rejectsUnexpectedUrls() {
        for (value in listOf("file:///etc/passwd", "http://user:pass@pc:8765",
            "http://pc:8765/api/v1/pair", "http://pc/?x=1", "http://pc/#token=secret",
            "http://pc/#pair=1")) {
            assertThrows(IllegalArgumentException::class.java) { PairingAddress.parse(value) }
        }
    }
    @Test fun rejectsConflictingCodes() {
        assertThrows(IllegalArgumentException::class.java) {
            PairingAddress.parse("http://pc:8765/#pair=AB12CD34", "XY12AB34")
        }
    }
}
