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
    'body.native-app .bezel-bottom{background:#000;height:24px;padding:0 12px 2px;justify-content:flex-end}',
    'body.native-app .bezel-bottom .stamp{display:none}',
    'body.native-app .key{background:#000;border-color:#1a2a25;color:var(--text-2);font-size:11px}',
    'body.native-app .panel{justify-content:center;gap:clamp(3px,1.1vh,8px);padding:clamp(5px,1.6vh,18px) clamp(12px,2.4vw,34px)}',
    'body.native-app .clock-wrap{gap:clamp(2px,.65vh,5px)}',
    'body.native-app .clock{font-size:clamp(30px,min(8.4vw,16vh),110px);line-height:.93}',
    'body.native-app .date-line{font-size:clamp(12px,min(2.1vw,4.3vh),23px);gap:.42em}',
    'body.native-app .status-block,body.native-app .strip-block{padding-top:clamp(3px,1vh,7px)}',
    'body.native-app .sec-head{margin-bottom:clamp(3px,.75vh,6px)}',
    'body.native-app #nativeWeather{font-size:clamp(11px,min(1.8vw,3.7vh),18px);color:var(--text-2);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;line-height:1.12}',
    'body.native-app #nativeWeather b{color:var(--accent);font-weight:700}',
    '@media(max-height:330px) and (orientation:landscape){body.native-app .clock{font-size:clamp(28px,min(8vw,14vh),46px)}body.native-app .date-line{font-size:clamp(11px,4vh,14px)}body.native-app .bezel-bottom{height:20px}}'
  ].join('\n');
  document.head.appendChild(style);
  var weather = document.createElement('div');
  weather.id = 'nativeWeather';
  weather.hidden = true;
  document.querySelector('.clock-wrap').appendChild(weather);
  window.deskpetNativeWeather = function (city, temp, condition, stale) {
    weather.hidden = !city;
    weather.textContent = '';
    if (!city) return;
    weather.appendChild(document.createTextNode(city + ' · '));
    if (typeof temp === 'number') {
      var strong = document.createElement('b');
      strong.textContent = temp + '°C';
      weather.appendChild(strong);
      weather.appendChild(document.createTextNode('  ' + condition + (stale ? ' · 이전 정보' : '')));
    } else weather.appendChild(document.createTextNode(condition || '날씨 정보 없음'));
  };
  var display = document.getElementById('displayCard');
  var weatherRow = document.createElement('div');
  weatherRow.className = 'shift-line';
  var weatherLabel = document.createElement('span');
  weatherLabel.className = 'txt';
  weatherLabel.textContent = '날씨 · Open-Meteo (개인용 베타)';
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
