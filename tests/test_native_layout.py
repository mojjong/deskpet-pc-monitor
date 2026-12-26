"""Verify native layout in mobile-sized Chromium viewports with a stub native bridge."""
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / 'android/app/src/main/assets/native.js'

def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=['--no-sandbox'])
        for w,h in [(844,390), (740,310), (640,360), (1280,720)]:
            page = browser.new_page(viewport={'width':w,'height':h})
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
                    let r=s=>{let e=document.querySelector(s),a=e.getBoundingClientRect();return {left:a.left,top:a.top,right:a.right,bottom:a.bottom,height:a.height,width:a.width,display:getComputedStyle(e).display}};
                    return {footer:r('.bezel-bottom'),screen:r('.screen'),clock:r('.clock'),hm:r('#clkHM'),ss:r('#clkSS'),date:r('.date-row'),weather:r('#nativeWeather'),pc:r('#pcStatus'),summary:r('#pcStrip'),menu:r('#cornerBtn'),cpu:r('#pcCardCpu'),gpu:r('#pcCardGpu'),ram:r('#pcCardRam'),usage:r('#pcCpuVal'),temp:r('#pcCpuTempVal')};
                }""")
                assert data['footer']['display']=='none', data
                assert data['menu']['display']!='none', data
                assert data['clock']['height']>28, data
                assert 0<=data['pc']['top']-data['date']['bottom']<=12, data
                assert 0<=data['summary']['top']-data['pc']['bottom']<=12, data
                assert data['summary']['bottom']<=data['screen']['bottom']+1, data
                assert data['cpu']['height']>=55 and data['gpu']['height']>=55, data
                assert data['cpu']['bottom']<=data['ram']['top']+1, data
                assert data['usage']['right']<=data['temp']['left']+1 and data['temp']['right']<=data['cpu']['right']+1, data
                assert data['cpu']['top']<=data['usage']['top'] and data['usage']['bottom']<=data['cpu']['bottom'], data
                assert data['screen']['bottom']-data['summary']['bottom']<=25, data
                if weather:
                    assert data['weather']['display']!='none', data
                    assert data['ss']['right'] <= data['weather']['left']+1, data
                    assert data['weather']['bottom']<=data['pc']['top']+1, data
                print(f"PASS {w}x{h} weather={weather} clock-PC gap={data['pc']['top']-data['date']['bottom']:.1f}px CPU card={data['cpu']['height']:.1f}px")
            page.close()
        browser.close()
if __name__ == '__main__': main()
