# DeskPet PC Monitor · v0.5 Open Beta

서랍 속 안드로이드 공기기를 움직이는 PC 보조 모니터로 바꿔 보세요.
Windows의 CPU/GPU/RAM 사용량과 온도에 따라 픽셀 펫이 반응합니다.

- Windows 10/11 x64 PC와 Android 스마트폰 브라우저
- Wi-Fi/LAN 또는 신뢰하는 Tailscale 네트워크에서 사용 (인터넷 서버 없음)
- 상태별 기본 픽셀 GIF 3종, 커스텀 GIF, 탁상시계, 야간 모드, 픽셀 시프트
- 일회용 QR 페어링; 기기 토큰의 SHA-256 해시만 PC에 저장
- GPU 및 온도 센서 지원은 기종별로 다르며, WMI 온도는 CPU Package와 다를 수 있음
- 베타는 PRO 기능을 기본 활성화합니다. 정식 구매 및 APK는 포함되지 않습니다.

## Windows EXE로 시작하기

1. [Releases](https://github.com/mojjong/deskpet-pc-monitor/releases)에서 최신 베타의 `DeskPetAgent.exe`와 선택적으로 SHA-256 체크섬을 받습니다.
2. EXE를 실행하고 콘솔의 LAN 또는 Tailscale 접속 QR을 공기기에서 스캔합니다. QR의 페어링 코드는 5분간 한 번만 사용 가능합니다.
3. 모바일 브라우저에서 LIVE 연결을 확인합니다. 새 QR이 필요하면 에이전트를 종료한 뒤 다시 실행하세요.
4. Tailscale을 같이 쓰면 PC와 폰을 같은 신뢰된 tailnet에 연결하고 콘솔의 100.x 주소를 사용하세요. 일반 LAN 폰에는 PC의 LAN 주소가 포함된 URL을 사용합니다.

PC와 공기기는 해당 네트워크에서 서로 통신할 수 있어야 합니다. 포트포워딩은 필요하지 않으며 사용하지 마세요.

## 주의사항

- **SmartScreen:** 코드 서명되지 않은 초기 베타 EXE에는 보안 경고가 나타날 수 있습니다. 공식 릴리스에서 내려받았는지와 제공된 SHA-256을 확인하고, 출처가 불명확하거나 보안 경고가 의심스러우면 실행하지 마세요.
- **방화벽:** TCP 8765 인바운드만 신뢰하는 개인 LAN의 로컬 서브넷 또는 필요한 Tailscale 기기/인터페이스에 한해 허용하세요. 전체 방화벽을 끄거나 공용 Wi-Fi/인터넷에 포트를 노출하지 마세요.
- **피드백:** 연결 실패, 센서 미지원, 오래된 WebView 등은 [GitHub Issues](https://github.com/mojjong/deskpet-pc-monitor/issues)에 알려 주세요. 페어링 QR, 토큰, IP 주소, `devices.json`은 첨부하지 마세요.

## 보안 및 개인정보

- 기본 동작은 인증을 요구합니다. `--no-auth`, `--legacy-token`은 개발·호환성 테스트용이며 공개 베타의 일반 사용에서는 권장하지 않습니다.
- 로컬 HTTP는 암호화되지 않으므로 신뢰하는 네트워크에서만 사용하세요. Tailscale 사용 시 tailnet 접근 정책에서 필요한 기기만 허용하세요.
- 앱은 메트릭과 재생 GIF를 기기에서 처리하며, 이 버전에는 자체 클라우드 서버가 없습니다. GIF는 브라우저 저장소에 저장됩니다.
- 페어링 정보는 Windows `%APPDATA%\DeskPetAgent\devices.json`에 저장됩니다. 모든 등록 기기를 해제하려면 에이전트를 끄고 다음 명령을 실행하세요.

```powershell
.\DeskPetAgent.exe --revoke-devices
```

## 소스에서 실행하기

Python 3.12 및 PowerShell 기준:

```powershell
py -3.12 -m pip install psutil==7.2.2 qrcode==8.2
py -3.12 deskpet_agent.py
```

테스트용 옵션:

```powershell
py -3.12 deskpet_agent.py --bind 127.0.0.1 --no-gpu
py -3.12 deskpet_agent.py --qr-ip 192.168.0.10
py -3.12 deskpet_agent.py --list-devices
```

`--qr-ip`에는 실제 PC 주소를 입력하세요. 브라우저의 `?pro=0`은 무료 모드 테스트용입니다.

## Windows 빌드

```powershell
py -3.12 -m pip install psutil==7.2.2 qrcode==8.2 pyinstaller==6.22.3
py -3.12 -m PyInstaller --noconfirm --clean --onefile --console --name DeskPetAgent --add-data "index.html:." deskpet_agent.py
```

생성 파일: `dist/DeskPetAgent.exe`. HTML은 EXE에 포함되며 별도 Python 설치 없이 사용할 수 있습니다.

GitHub Actions의 **Build Windows**는 main 푸시/수동 실행 시 EXE 빌드와 테스트를 수행합니다. `v*` 태그를 푸시하면 검증된 EXE 및 SHA-256 파일을 GitHub Release의 프리릴리스에 첨부합니다.

```powershell
git tag v0.5.0-beta.1
git push origin v0.5.0-beta.1
```

APK 및 결제 연동은 이 베타 범위에 포함하지 않습니다. 공개 베타 소스의 재배포 및 라이선스 정책은 아직 별도로 정해지지 않았습니다.
