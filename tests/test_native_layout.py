"""Verify native layout in mobile-sized Chromium viewports with a stub native bridge."""
from pathlib import Path
from datetime import datetime, timezone
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / 'android/app/src/main/assets/native.js'

def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=['--no-sandbox'])
        for w,h in [(844,390), (740,310), (640,360), (1280,720)]:
            page = browser.new_page(viewport={'width':w,'height':h}, timezone_id='UTC')
            page.add_init_script("window.DeskPetNative={configure(){},configureWeather(){},checkUpdate(){},unpair(){}}")
            page.goto((ROOT/'index.html').as_uri())
            page.wait_for_function("window.deskpet !== undefined")
            page.add_script_tag(path=str(NATIVE))
            for weather in (False, True):
                if weather:
                    page.evaluate("window.deskpetNativeWeather('현재 위치', -12, '구름 조금', false)")
                else:
                    page.evaluate("window.deskpetNativeWeather('', null, '', false)")
                page.wait_for_timeout(100)
                data = page.evaluate("""() => {
                    for (const id of ['pcCpuVal','pcGpuVal']) document.getElementById(id).innerHTML='100<small>%</small>';
                    for (const id of ['pcCpuTempVal','pcGpuTempVal']) document.getElementById(id).innerHTML='100<small>°C</small>';
                    let r=s=>{let e=document.querySelector(s);if(!e)return null;let a=e.getBoundingClientRect();return {font:parseFloat(getComputedStyle(e).fontSize),left:a.left,top:a.top,right:a.right,bottom:a.bottom,height:a.height,width:a.width,display:getComputedStyle(e).display}};
                    return {footer:r('.bezel-bottom'),screen:r('.screen'),clock:r('.clock'),hm:r('#clkHM'),ss:r('#clkSS'),date:r('.date-row'),clockWrap:r('.clock-wrap'),weather:r('#nativeWeather'),pc:r('#pcStatus'),summary:r('#pcStrip'),menu:r('#cornerBtn'),cpu:r('#pcCardCpu'),gpu:r('#pcCardGpu'),ram:r('#pcCardRam'),usage:r('#pcCpuVal'),temp:r('#pcCpuTempVal'),weatherTemp:r('#nativeWeather strong'),weatherIcon:r('#nativeWeather .weather-icon')};
                }""")
                assert data['footer']['display']=='none', data
                assert data['menu']['display']!='none', data
                assert data['hm']['font']>=2.6*data['usage']['font'], data
                assert data['ss']['right']<=data['clock']['right']+1, data
                assert 0<=data['pc']['top']-data['clockWrap']['bottom']<=12, data
                assert 0<=data['summary']['top']-data['pc']['bottom']<=12, data
                assert data['summary']['bottom']<=data['screen']['bottom']+1, data
                assert 53<=data['cpu']['height']<=97 and 53<=data['gpu']['height']<=97, data
                assert data['cpu']['bottom']<=data['ram']['top']+1, data
                assert data['usage']['right']<=data['temp']['left']+1 and data['temp']['right']<=data['cpu']['right']+1, data
                assert data['cpu']['top']<=data['usage']['top'] and data['usage']['bottom']<=data['cpu']['bottom'], data
                if weather:
                    assert data['weather']['display']!='none', data
                    assert data['date']['right']<=data['weather']['left']+1, data
                    assert data['weatherTemp']['font']>=1.35*data['usage']['font'], data
                    assert data['weatherIcon'] is not None and data['weatherIcon']['width']>=18, data
                    assert data['weatherIcon']['right']<=data['weatherTemp']['left']+1, data
                    assert data['weather']['top']>=data['clock']['bottom']-1, data
                    assert data['weather']['bottom']<=data['pc']['top']+1, data
                print(f"PASS {w}x{h} weather={weather} clock-PC gap={data['pc']['top']-data['clockWrap']['bottom']:.1f}px CPU card={data['cpu']['height']:.1f}px")
            # All eight pixel weather states render a distinct, nonempty icon; no false
            # weather symbol appears when a reading is unavailable.
            icons = page.evaluate("""() => {
                const kinds={'맑음':'clear','구름 조금':'partly','흐림':'cloudy','안개':'fog',
                             '이슬비':'drizzle','비':'rain','눈':'snow','뇌우':'thunder'};
                const seen = [];
                for (const [condition,kind] of Object.entries(kinds)) {
                    window.deskpetNativeWeather('현재 위치', -12, condition, false);
                    const icon=document.querySelector('#nativeWeather .weather-icon');
                    if (!icon || icon.dataset.kind!==kind ||
                        !Array.from(icon.getContext('2d').getImageData(0,0,16,16).data).some((v,i)=>i%4===3 && v>0)) return [];
                    seen.push(icon.toDataURL());
                }
                window.deskpetNativeWeather('현재 위치', null, '위치 권한 설정', false);
                if(document.querySelector('#nativeWeather .weather-icon')) return [];
                return seen;
            }""")
            assert len(set(icons))==8, icons
            print(f'PASS {w}x{h} all 8 weather icons and missing-reading handling')
            # Exercise the real SIM RAM rendering, not just the presence of a DOM element.
            colors = []
            for percent in (46, 90):
                page.evaluate("""percent => {
                    const slider = document.getElementById('simRam');
                    slider.value = percent;
                    slider.dispatchEvent(new Event('input', {bubbles:true}));
                }""", percent)
                page.wait_for_timeout(550)
                meter = page.evaluate("""() => {
                    const fill = document.getElementById('pcRamFill'), track=fill.parentElement;
                    return {ratio:fill.getBoundingClientRect().width/track.getBoundingClientRect().width,
                        height:track.getBoundingClientRect().height,color:getComputedStyle(fill).backgroundColor,
                        label:document.getElementById('pcRamVal').textContent};
                }""")
                assert abs(meter['ratio'] - percent/100)<0.03, meter
                assert meter['height']>=7 and meter['color'] not in ('transparent','rgba(0, 0, 0, 0)'), meter
                assert meter['label']==str(percent)+'%', meter
                colors.append(meter['color'])
            assert colors[0]!=colors[1], colors
            print(f'PASS {w}x{h} RAM fill at 46%/90%, normal/warning colors {colors}')
            # Noon/midnight, saved choice, and AM/PM fit inside the clock at all tested sizes.
            for hour, expected in ((0,'AM'),(12,'PM'),(23,'PM')):
                page.clock.set_fixed_time(datetime(2026,12,26,hour,34,56,tzinfo=timezone.utc))
                page.evaluate("window.deskpet.openDrawer()")
                page.locator('#clockFormat').select_option('24')
                page.locator('#clockFormat').select_option('12')
                page.evaluate("window.deskpet.closeDrawer()")
                assert page.locator('#clkHM').inner_text() == f'{hour%12 or 12:02d}:34'
                assert page.locator('#clkPeriod').inner_text() == expected
                assert page.locator('#clkPeriod').is_visible()
                assert page.evaluate("""() => {
                  const c=document.querySelector('.clock').getBoundingClientRect(), p=document.querySelector('#clkPeriod').getBoundingClientRect();
                  return p.left >= c.left && p.right <= c.right+1 && p.top >= c.top-1 && p.bottom <= c.bottom+1;
                }""")
            page.reload()
            page.wait_for_function("window.deskpet !== undefined")
            assert page.locator('#clockFormat').input_value() == '12'
            assert page.locator('#clkPeriod').is_visible()
            page.evaluate("window.deskpet.openDrawer()")
            page.locator('#clockFormat').select_option('24')
            assert page.locator('#clkHM').inner_text() == '23:34'
            assert not page.locator('#clkPeriod').is_visible()
            print(f'PASS {w}x{h} 12/24-hour clock, persistence and boundaries')
            page.close()
        browser.close()
if __name__ == '__main__': main()
