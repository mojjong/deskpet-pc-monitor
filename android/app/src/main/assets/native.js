// Runs only in the packaged WebView, after the unchanged root index.html boots.
(function () {
  if (window.__deskpetNativeReady || !window.deskpet || !window.DeskPetNative) return;
  window.__deskpetNativeReady = true;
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
