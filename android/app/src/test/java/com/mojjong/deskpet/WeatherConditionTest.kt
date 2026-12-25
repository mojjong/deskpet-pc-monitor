package com.mojjong.deskpet

import org.junit.Assert.assertEquals
import org.junit.Test

class WeatherConditionTest {
    @Test fun roundsApproximateCoordinates() {
        assertEquals("37.6", weatherCoordinate(37.5665))
        assertEquals("127.0", weatherCoordinate(126.9780))
        assertEquals("-12.3", weatherCoordinate(-12.345))
        assertEquals("0.0", weatherCoordinate(-0.001))
    }
    @Test fun mapsCurrentWeatherCodes() {
        assertEquals("맑음", weatherCondition(0))
        assertEquals("흐림", weatherCondition(3))
        assertEquals("비", weatherCondition(80))
        assertEquals("눈", weatherCondition(73))
        assertEquals("뇌우", weatherCondition(95))
        assertEquals("날씨 정보", weatherCondition(-1))
    }
}
