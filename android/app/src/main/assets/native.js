// Runs only in the packaged WebView, after the unchanged root index.html boots.
(function () {
  if (window.__deskpetNativeReady || !window.deskpet || !window.DeskPetNative) return;
  window.__deskpetNativeReady = true;
  document.body.classList.add('native-app');
  var style = document.createElement('style');
  style.textContent = [
    'html,body.native-app{background:#000}',
    'body.native-app{--screen:#000;--stage-glow:#092017}',
    'body.native-app.night{--stage-glow:#160b04}',
    'body.native-app .unit{width:100%;max-width:none;height:var(--app-height,100vh);max-height:none;padding:0;border-radius:0;background:#000;box-shadow:none}',
    'body.native-app .bezel-top{display:none}',
    'body.native-app .screen{border-radius:0;background:#000;box-shadow:none}',
    'body.native-app .bezel-bottom{display:none}',
    'body.native-app .live{grid-template-columns:minmax(0,1.04fr) minmax(0,1fr)}',
    'body.native-app .panel{justify-content:center;gap:clamp(4px,1.2vh,9px);padding:clamp(22px,6vh,36px) clamp(10px,1.8vw,26px) clamp(8px,2.4vh,18px)}',
    'body.native-app #pcStatus{margin-top:0;flex:0 0 auto;min-height:0;display:flex;flex-direction:column}',
    'body.native-app #pcStatus .pc-grid{grid-template-rows:auto auto;gap:clamp(3px,.9vh,6px)}',
    'body.native-app #pcStatus .pc-card{height:clamp(54px,17.5vh,96px);min-height:0;grid-template-rows:auto minmax(0,1fr) clamp(3px,1vh,6px);padding:clamp(4px,1.2vh,8px) clamp(6px,1.2vw,12px);gap:clamp(2px,.65vh,5px)}',
    'body.native-app #pcStatus .pc-card-vals{align-self:center}',
    'body.native-app #pcStatus .pc-card-label{font-size:clamp(10px,2.65vh,15px)}',
    'body.native-app #pcStatus .pc-usage{font-size:clamp(18px,min(3.3vw,6.6vh),34px)}',
    'body.native-app #pcStatus .pc-temp{font-size:clamp(12px,min(2.25vw,4.75vh),24px)}',
    'body.native-app #pcStatus .pc-meter{height:clamp(3px,1vh,6px)}',
    'body.native-app #pcStatus .pc-ram-row{padding:clamp(3px,1.05vh,7px) 10px}',
    'body.native-app #pcStatus .pc-ram-row .pc-meter{height:clamp(7px,2.15vh,12px);min-width:0;background:rgba(190,255,205,.18)}',
    'body.native-app.night #pcStatus .pc-ram-row .pc-meter{background:rgba(255,180,100,.18)}',
    'body.native-app #pcStatus .pc-ram-val{font-size:clamp(12px,3.9vh,20px)}',
    'body.native-app #pcStrip{flex:0 0 auto}',
    'body.native-app .clock-wrap{flex:0 0 auto;display:grid;grid-template-columns:minmax(0,1fr) auto;grid-template-rows:auto auto;column-gap:clamp(6px,1vw,12px);row-gap:clamp(3px,.7vh,6px);align-items:center}',
    'body.native-app .clock-wrap.weather-off{grid-template-columns:minmax(0,1fr)}',
    'body.native-app .clock{grid-column:1/-1;grid-row:1;font-size:clamp(38px,min(12vw,26vh),160px);line-height:.9;font-variant-numeric:tabular-nums}',
    'body.native-app .clock .clk-ss{font-size:.28em}',
    'body.native-app .date-row{grid-column:1;grid-row:2;min-width:0}',
    'body.native-app .date-line{font-size:clamp(12px,min(2.0vw,4.5vh),24px);gap:.38em;white-space:normal;flex-wrap:wrap;row-gap:1px}',
    'body.native-app .status-block,body.native-app .strip-block{padding-top:clamp(3px,1vh,7px)}',
    'body.native-app .sec-head{margin-bottom:clamp(3px,.75vh,6px)}',
    'body.native-app #nativeWeather{grid-column:2;grid-row:2;display:grid;grid-template-columns:minmax(0,1fr) auto;grid-template-rows:auto auto;align-items:center;column-gap:clamp(4px,1vw,10px);row-gap:2px;max-width:clamp(100px,24vw,250px);padding:0;text-align:right;color:var(--text-2);font-size:clamp(11px,min(1.8vw,3.7vh),19px);line-height:1.05;white-space:normal}',
    'body.native-app #nativeWeather .weather-meta{grid-column:1;grid-row:1/3;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;min-width:0;text-align:center}',
    'body.native-app #nativeWeather .weather-name{font-weight:600}',
    'body.native-app #nativeWeather .weather-icon{width:clamp(18px,min(3.2vw,6.5vh),36px);height:clamp(18px,min(3.2vw,6.5vh),36px);flex:none;image-rendering:pixelated;image-rendering:crisp-edges;display:block}',
    'body.native-app.night #nativeWeather .weather-icon{filter:sepia(1) saturate(1.4);opacity:.76}',
    'body.native-app #nativeWeather strong{grid-column:2;grid-row:1/3;font-family:var(--mono);font-size:clamp(24px,min(5.4vw,12.4vh),64px);color:var(--accent);font-weight:700;white-space:nowrap}',
    'body.native-app #nativeWeather .weather-condition{font-size:.86em;overflow-wrap:anywhere;color:var(--text-2)}',
    'body.native-app .screen .corner{top:2px;right:4px}',
    '@media(max-height:330px) and (orientation:landscape){body.native-app .panel{padding-top:24px;padding-bottom:6px;gap:3px}body.native-app .clock{font-size:clamp(36px,min(11.8vw,25vh),100px)}body.native-app .date-line{font-size:clamp(11px,4vh,14px)}body.native-app #nativeWeather strong{font-size:clamp(23px,min(5vw,11.8vh),40px)}body.native-app #pcStatus .pc-ram-row{padding:3px 8px}}'
  ].join('\n');
  document.head.appendChild(style);
  var clockWrap = document.querySelector('.clock-wrap');
  clockWrap.classList.add('weather-off');
  var weather = document.createElement('button');
  weather.type = 'button';
  weather.id = 'nativeWeather';
  weather.setAttribute('aria-label','날씨 설정');
  weather.hidden = true;
  weather.addEventListener('click', function () { DeskPetNative.configureWeather(); });
  clockWrap.appendChild(weather);
  // Original 16×16 pixel weather symbols: static, no external assets or animation.
  function weatherIcon(condition) {
    var kinds = {'맑음':'clear','구름 조금':'partly','흐림':'cloudy','안개':'fog','이슬비':'drizzle','비':'rain','눈':'snow','뇌우':'thunder'};
    var kind = kinds[condition];
    if (!kind) return null;
    var canvas = document.createElement('canvas');
    canvas.width = 16;
    canvas.height = 16;
    canvas.className = 'weather-icon';
    canvas.setAttribute('data-kind', kind);
    canvas.setAttribute('aria-hidden', 'true');
    var ctx = canvas.getContext('2d');
    if (!ctx) return null;
    function rect(x,y,w,h,color) { ctx.fillStyle = color; ctx.fillRect(x,y,w,h); }
    function sun(x,y) {
      var yellow = '#ffe07b';
      rect(x+6,y,2,2,yellow); rect(x+6,y+12,2,2,yellow);
      rect(x,y+6,2,2,yellow); rect(x+12,y+6,2,2,yellow);
      rect(x+2,y+2,2,2,yellow); rect(x+10,y+2,2,2,yellow);
      rect(x+2,y+10,2,2,yellow); rect(x+10,y+10,2,2,yellow);
      rect(x+5,y+3,4,8,yellow); rect(x+3,y+5,8,4,yellow);
      rect(x+4,y+4,6,6,yellow);
    }
    function cloud(x,y) {
      var light = '#c9e2dc', shade = '#789b94';
      rect(x+4,y,5,7,light); rect(x+2,y+2,9,5,light);
      rect(x+9,y+3,3,4,light); rect(x,y+4,13,3,light);
      rect(x+1,y+7,11,1,shade);
    }
    if (kind === 'clear') sun(1,1);
    else if (kind === 'partly') { sun(0,0); cloud(3,7); }
    else if (kind === 'fog') {
      cloud(1,1); rect(1,10,13,1,'#a9c5c0'); rect(3,13,12,1,'#a9c5c0');
    } else {
      cloud(1,kind==='cloudy'?4:0);
      if (kind === 'rain' || kind === 'drizzle') {
        var blue = '#7dc8ff';
        rect(3,9,2,kind==='rain'?3:2,blue); rect(8,10,2,kind==='rain'?4:2,blue);
        rect(12,9,2,kind==='rain'?3:2,blue);
      } else if (kind === 'snow') {
        var white = '#e9fbff';
        rect(3,10,1,5,white); rect(1,12,5,1,white);
        rect(11,9,1,5,white); rect(9,11,5,1,white);
      } else if (kind === 'thunder') {
        var bolt = '#ffe07b';
        rect(8,7,3,3,bolt); rect(6,10,5,2,bolt);
        rect(7,12,2,2,bolt); rect(6,14,2,2,bolt);
      }
    }
    return canvas;
  }
  window.deskpetNativeWeather = function (city, temp, condition, stale) {
    weather.hidden = !city;
    clockWrap.classList.toggle('weather-off', !city);
    weather.textContent = '';
    if (!city) return;
    var meta = document.createElement('span');
    meta.className = 'weather-meta';
    var name = document.createElement('span');
    name.className = 'weather-name';
    name.textContent = city;
    meta.appendChild(name);
    if (typeof temp === 'number' && Number.isFinite(temp)) {
      var symbol = weatherIcon(condition);
      if (symbol) meta.appendChild(symbol);
    }
    weather.appendChild(meta);
    if (typeof temp === 'number') {
      var strong = document.createElement('strong');
      strong.textContent = temp + '°C';
      weather.appendChild(strong);
    }
    var detail = document.createElement('span');
    detail.className = 'weather-condition';
    detail.textContent = (condition || '날씨 정보 없음') + (stale ? ' · 이전' : '');
    meta.appendChild(detail);
  };
  var display = document.getElementById('displayCard');
  // The footer is gone; explicit day/night control stays available inside Settings.
  if (display) {
    var nightRow = document.createElement('div');
    nightRow.className = 'shift-line';
    var nightHelp = document.createElement('span');
    nightHelp.className = 'txt';
    nightHelp.textContent = '낮 / 야간 모드 직접 변경';
    var nightButton = document.createElement('button');
    nightButton.type = 'button';
    nightButton.className = 'mini-btn';
    nightButton.textContent = '전환';
    nightButton.style.minHeight = '36px';
    nightButton.addEventListener('click', function () {
      var old = document.getElementById('keyNight');
      if (old) old.click();
    });
    nightRow.appendChild(nightHelp);
    nightRow.appendChild(nightButton);
    display.appendChild(nightRow);
  }
  var weatherRow = document.createElement('div');
  weatherRow.className = 'shift-line';
  var weatherLabel = document.createElement('span');
  weatherLabel.className = 'txt';
  weatherLabel.textContent = '날씨 · 현재 위치 자동 / Open-Meteo';
  var weatherButton = document.createElement('button');
  weatherButton.type = 'button';
  weatherButton.className = 'mini-btn';
  weatherButton.textContent = '날씨 설정';
  weatherButton.style.minHeight = '36px';
  weatherButton.addEventListener('click', function () { DeskPetNative.configureWeather(); });
  weatherRow.appendChild(weatherLabel);
  weatherRow.appendChild(weatherButton);
  if (display) display.appendChild(weatherRow);
  var card = document.getElementById('pcCard');
  var row = document.createElement('div');
  row.className = 'shift-line';
  row.style.marginTop = '8px';
  row.style.marginBottom = '12px';
  row.style.gap = '10px';
  var label = document.createElement('span');
  label.className = 'txt';
  label.id = 'nativePcAddress';
  label.style.minWidth = '0';
  label.style.overflowWrap = 'break-word';
  var button = document.createElement('button');
  button.type = 'button';
  button.className = 'mini-btn';
  button.textContent = 'PC 연결 설정';
  button.style.minHeight = '36px';
  button.style.padding = '6px 12px';
  button.style.flexShrink = '0';
  button.addEventListener('click', function () { DeskPetNative.configure(); });
  row.appendChild(label);
  row.appendChild(button);
  card.insertBefore(row, document.getElementById('srcSeg'));
  var fields = document.querySelector('#livePane .fields');
  if (fields) fields.style.display = 'none';
  var hint = document.querySelector('#livePane .shift-line .txt');
  if (hint) hint.textContent = 'PC 연결 설정에서 QR 주소 입력 · 토큰은 앱에만 저장';
  var wake = document.getElementById('chkWake');
  if (wake) {
    wake.parentNode.style.display = 'none';
    var nativeWake = document.createElement('div');
    nativeWake.className = 'set-row';
    nativeWake.textContent = '화면 켜짐 유지 · APK 실행 중 항상 ON';
    wake.parentNode.parentNode.insertBefore(nativeWake, wake.parentNode);
  }
  var wakeHint = document.getElementById('wakeHint');
  if (wakeHint) wakeHint.parentNode.style.display = 'none';
  var updateRow = document.createElement('div');
  updateRow.className = 'shift-line';
  updateRow.style.marginTop = '12px';
  var updateText = document.createElement('span');
  updateText.className = 'txt';
  updateText.textContent = 'GitHub 배포 버전 확인';
  var updateBtn = document.createElement('button');
  updateBtn.type = 'button';
  updateBtn.className = 'mini-btn';
  updateBtn.style.minHeight = '36px';
  updateBtn.textContent = '앱 업데이트';
  updateBtn.addEventListener('click', function () { DeskPetNative.checkUpdate(); });
  updateRow.appendChild(updateText);
  updateRow.appendChild(updateBtn);
  if (wakeHint) wakeHint.parentNode.parentNode.appendChild(updateRow);
  else card.appendChild(updateRow);
  // Native owns the token; do not expose it to JavaScript or the DOM.
  var unpair = document.getElementById('unpairPc');
  if (unpair) unpair.addEventListener('click', function (e) {
    e.preventDefault(); e.stopImmediatePropagation(); DeskPetNative.unpair();
  }, true);
  window.deskpetNativeConnection = function (address, mode) {
    label.textContent = address || '연결된 PC 없음';
    if (mode === 'live') { window.deskpet.setSource('live'); window.deskpet.closeDrawer(); }
    else if (mode === 'sim') window.deskpet.setSource('sim');
    else window.deskpet.kick();
  };
})();
