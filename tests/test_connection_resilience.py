"""Exercise retries and stale metrics in Chromium with deterministic fake PC responses."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
MOCK = r"""
(() => {
  let seq = 0, session = 'initial';
  window.__mode = 'ok';
  window.__calls = 0;
  const original = window.fetch.bind(window);
  window.fetch = (url, opts) => {
    if (!String(url).includes('/api/v1/metrics')) return original(url, opts);
    window.__calls++;
    const mode = window.__mode;
    if (mode === 'alternating' && window.__calls % 2 === 0) return Promise.resolve(new Response('{"error":"pc_reset"}',{status:503}));
    if (mode === 'recovered') return Promise.resolve(new Response(JSON.stringify({
      v:1,session_id:session,seq:++seq,cpu:{usage_pct:20,temp_c:50},memory:{usage_pct:46},gpus:[],activity:{idle_s:0}
    }),{status:200,headers:{'X-DeskPet-Recovered':'pc_eof'}}));
    if (mode === 'fail') return Promise.resolve(new Response('{"error":"pc_unreachable"}',{status:503}));
    if (mode === 'hung') return new Promise(() => {});
    if (mode === 'newsession') { session = 'restarted'; seq = 0; window.__mode = 'ok'; }
    const sample = () => new Response(JSON.stringify({
      v:1,session_id:session,seq:mode === 'frozen' ? seq : ++seq,
      cpu:{usage_pct:20,temp_c:50},memory:{usage_pct:46},gpus:[],activity:{idle_s:0}
    }),{status:200});
    if (mode === 'slow') return new Promise(resolve => setTimeout(() => resolve(sample()),4500));
    return Promise.resolve(sample());
  };
})();
"""

def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path=os.environ.get("CHROMIUM_EXECUTABLE"), args=['--no-sandbox'])
        page = browser.new_page(viewport={'width':844,'height':390})
        page.add_init_script(MOCK)
        page.clock.install()
        page.goto((ROOT/'index.html').as_uri())
        page.evaluate("window.deskpet.setSource('live')")
        def advance(ms): page.clock.run_for(ms)
        def state(): return page.evaluate("window.deskpet.state().pc")
        def expect(value):
            d = state()
            assert d['conn'] == value, d
            return d
        advance(200)
        expect('live')
        page.evaluate("window.__mode='slow'")
        advance(5000)
        assert expect('retry')['metrics']['cpu'] == 20
        advance(1200)
        expect('live')
        page.evaluate("window.__mode='fail'")
        advance(9000)
        d = expect('retry')
        assert '네트워크' in d['lastFault'], d
        assert d['metrics']['ram'] == 46, d
        advance(16000)
        expect('offline')
        page.evaluate("window.__mode='ok'; window.deskpet.kick()")
        advance(600)
        expect('live')
        page.evaluate("window.__mode='frozen'")
        advance(16000)
        d = expect('offline')
        assert '갱신 지연' in d['lastFault'], d
        page.evaluate("window.__mode='newsession'; window.deskpet.kick()")
        advance(600)
        expect('live')
        page.evaluate("window.__mode='hung'")
        advance(8500)
        assert '시간 초과' in expect('retry')['lastFault']
        advance(16000)
        expect('offline')
        page.evaluate("window.__mode='ok'; window.deskpet.kick()")
        advance(8000)
        expect('live')
        page.evaluate("window.__mode='alternating'")
        advance(9000)
        d = expect('retry')
        assert 'RESET' in d['lastFault'] and d['totalFailures'] >= 2, d
        # Repeated fast failures must not cause LIVE/RETRY to flicker.
        for _ in range(6):
            advance(500)
            expect('retry')
        page.evaluate("window.__mode='ok'")
        advance(12000)
        expect('live')
        page.evaluate("window.__mode='recovered'")
        advance(3000)
        assert expect('live')['recovered'] >= 1
        print('PASS: slow response, network loss, offline, frozen seq, restart, timeout, alternating errors and transport recovery')
        browser.close()

if __name__ == '__main__':
    main()
