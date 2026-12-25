package com.mojjong.deskpet

import org.junit.Assert.*
import org.junit.Test

class UpdateVersionTest {
    @Test fun comparesBetaNumerically() {
        assertTrue(UpdateVersion.parse("v0.5.0-beta.10")!! > UpdateVersion.parse("0.5.0-beta.5")!!)
        assertTrue(UpdateVersion.parse("0.5.0")!! > UpdateVersion.parse("0.5.0-beta.999")!!)
        assertTrue(UpdateVersion.parse("0.6.0-beta.1")!! > UpdateVersion.parse("0.5.9")!!)
        assertEquals(UpdateVersion.parse("v0.5.0-beta.5"), UpdateVersion.parse("0.5.0-beta.5"))
        assertNull(UpdateVersion.parse("unrelated"))
    }
}
