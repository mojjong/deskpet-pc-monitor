# DeskPet PC Monitor · v0.5 Open Beta

서랍 속 안드로이드 공기기를 움직이는 PC 보조 모니터로 바꿔 보세요.
Windows의 CPU/GPU/RAM 사용량과 온도에 따라 픽셀 펫이 반응합니다.

- Windows 10/11 x64 PC와 Android 스마트폰 앱 또는 브라우저
- Wi-Fi/LAN 또는 신뢰하는 Tailscale 네트워크에서 사용 (인터넷 서버 없음)
- 상태별 기본 픽셀 GIF 3종, 커스텀 GIF, 탁상시계, 야간 모드, 픽셀 시프트
- 일회용 QR 페어링; 기기 토큰의 SHA-256 해시만 PC에 저장
- GPU 및 온도 센서 지원은 기종별로 다르며, WMI 온도는 CPU Package와 다를 수 있음
- 베타는 PRO 기능을 기본 활성화합니다. 정식 구매는 포함되지 않습니다.

## Windows EXE로 시작하기

1. [Releases](https://github.com/mojjong/deskpet-pc-monitor/releases)에서 최신 베타의 `DeskPetAgent.exe`와 선택적으로 SHA-256 체크섬을 받습니다.
2. EXE를 실행하면 Windows 알림 영역(트레이)에 표시됩니다. 트레이 아이콘의 **PC 연결 / QR**을 열고 LAN 또는 Tailscale 주소를 선택합니다. 앱 연결 QR이 기본입니다. QR의 페어링 코드는 5분간 한 번만 사용 가능합니다.
3. DeskPet 앱에서 **PC 연결 설정 → QR 스캔**으로 QR을 읽으면 브라우저 없이 바로 페어링합니다. 웹 사용자는 PC 트레이에서 **브라우저 연결**을 선택하세요. 새 QR이 필요하면 트레이에서 새 페어링 코드를 발급하세요.
4. Tailscale을 같이 쓰면 PC와 폰을 같은 신뢰된 tailnet에 연결하고 트레이 QR의 100.x 주소를 사용하세요. 일반 LAN 폰에는 PC의 LAN 주소가 포함된 URL을 사용합니다.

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

GitHub Actions의 **Build Android & Windows**는 main 푸시 및 버전 태그에서 두 플랫폼을 빌드하고 검증합니다. `v*` 태그를 푸시하면 두 파일과 SHA-256 체크섬을 같은 Pre-release에 첨부합니다. Windows만 빌드하려면 **Build Windows**를 수동 실행하세요.

## Android APK 설치 (API 26 이상)

beta.4: 설정 메뉴의 테두리 미리보기 펄스를 야간 모드에서도 표시하고 PC 연결 설정 버튼의 여백을 늘렸습니다. 실제 야간 화면 FX 정지 및 시스템 모션 감소 설정은 유지합니다.

beta.3: 앱 시작 시 WindowInsetsController 초기화 순서로 인한 즉시 종료 문제를 수정했습니다.

1. [v0.5.0-beta.14 릴리스](https://github.com/mojjong/deskpet-pc-monitor/releases/tag/v0.5.0-beta.14)에서 `DeskPet.apk`와 체크섬을 받습니다. 다운로드 출처 및 SHA-256을 확인하세요.
2. Android 설정에서 APK를 여는 브라우저 또는 파일 관리자에 **출처를 알 수 없는 앱 설치**를 일시적으로 허용하고 설치한 뒤 허용을 다시 끕니다. 보안 경고가 의심스러우면 설치하지 마세요.
3. PC에서 EXE를 실행한 다음 앱의 **PC 연결 설정 → QR 스캔**을 누릅니다. 최초 카메라 권한을 허용하고 트레이의 QR을 읽으면 바로 LIVE 연결됩니다. 기존 HTTP QR도 지원합니다. 외부 스캐너가 `deskpet://` 링크를 지원하면 설치된 앱을 열고 연결을 확인할 수 있습니다. 외부 스캐너의 사용자 정의 링크 지원은 기기마다 다릅니다. 앱 내 스캔 또는 웹 주소 복사/수동 입력을 쓰면 됩니다.
4. LIVE 확인. PC의 전원이 꺼져도 내장 시계/GIF 화면과 OFFLINE 표시는 유지됩니다. 연결 복귀 시 재시도합니다. PC 연결 해제는 설정 드로어에서 실행합니다.

- Android 8.0 이상, 최신 Android System WebView 권장. APK 실행 중 가로 전체화면 및 화면 자동 꺼짐 방지를 적용합니다. 홈/수동 잠금, OS 강제 종료, 과열/전원 차단은 예외입니다.
- 앱 전용 저장소에 PC 주소와 토큰을 보관하며 백업하지 않습니다. 네이티브 프록시는 등록된 PC에만 메트릭 요청을 전달합니다. GIF는 시스템 파일 선택기 및 IndexedDB를 사용합니다.
- beta.5부터 고정된 소유자 서명 키로 APK를 배포합니다. 이전 임시 debug 서명 APK(beta.4 이하)에서 최초 1회는 기존 앱을 제거해야 하며 설정/GIF는 삭제됩니다. 이후 같은 패키지명·서명 키와 증가하는 versionCode로 업데이트하면 앱 데이터를 유지할 수 있습니다.

## Android 소스 빌드

JDK 17, Android SDK 35, Gradle 8.9를 설치하거나 Android Studio에서 `android/` 프로젝트를 열고 Gradle 8.9 로컬 배포판을 선택하세요. 빌드 시 루트 `index.html`을 자동 복사합니다(생성된 파일은 Git에 중복 저장하지 않음).

```bash
cd android
gradle :app:testDebugUnitTest :app:assembleDebug
```

APK: `android/app/build/outputs/apk/debug/app-debug.apk`.

결제 연동은 이 베타 범위에 포함하지 않습니다. 공개 베타 소스의 재배포 및 라이선스 정책은 아직 별도로 정해지지 않았습니다.

## Android 배포 서명 (저장소 관리자 1회 설정)

Windows에서 GitHub CLI와 JDK/Android Studio가 설치된 상태로 `scripts/setup-android-signing.ps1`을 실행합니다. 이 스크립트는 사용자 홈의 `DeskPetSigning/deskpet-release.p12`에 키를 생성하거나 기존 키를 재사용하고, 암호와 키는 Actions Secrets에 등록합니다. 공개 인증서 SHA-256은 Actions Variable에 저장합니다. 개인 키를 Git에 추가하지 마세요. 키 파일과 암호를 안전한 오프라인 백업에 따로 보관하세요. 키를 잃거나 교체하면 기존 APK에 업데이트할 수 없습니다.

Actions는 서명 정보가 없거나 인증서 SHA-256이 일치하지 않으면 배포를 중단합니다. 로컬 개발용 debug APK와 공개 배포 APK는 서명이 다릅니다. 미래 버전의 `versionCode`는 반드시 증가시킵니다. Play Store 배포 시 같은 앱 서명 키의 사용 가능 여부와 별도 업로드 키 정책을 확인해야 합니다.

### 앱 내 업데이트

APK 설정 메뉴의 **앱 업데이트**에서 GitHub 베타/정식 버전을 확인하고 다운로드할 수 있습니다. 다운로드 크기·SHA-256·패키지명·버전·기존 앱 서명을 검사하고 Android 설치 확인 화면을 엽니다. 출처 허용과 설치 확인은 사용자가 직접 해야 합니다. GitHub 직접 배포 전용 기능이며 Play Store 배포 시에는 해당 설치 권한과 자체 업데이트 기능을 제거하고 Play 업데이트 정책을 따릅니다.

## Windows 트레이 및 자동 업데이트 (beta.6부터)

- EXE를 더블클릭하면 콘솔을 숨기고 트레이에서 실행합니다. 처음 실행 시 Windows 콘솔이 잠깐 보일 수 있습니다. 알림 영역의 숨겨진 아이콘도 확인하세요. 기존 터미널을 공유하는 경우에는 그 터미널을 숨기지 않습니다.
- 트레이 메뉴: PC 연결 / QR, 지금 업데이트 확인, 자동 업데이트 ON/OFF, 콘솔 보기/숨기기, 종료. 기존 CLI는 `DeskPetAgent.exe --console`로 사용합니다.
- 자동 업데이트는 시작 15초 후 및 24시간마다 확인합니다. GitHub Release의 서명된 업데이트 메타데이터, 고정 공개 인증서 지문, 버전, EXE 크기 및 SHA-256을 검사합니다. Android와 동일한 소유자 인증서를 사용해 Windows 전용 도메인으로 메타데이터를 별도 서명하며, EXE Authenticode 서명은 아직 없습니다.
- 검증된 새 EXE를 준비한 후 기존 프로세스 종료→교체→재시작하며, 정상 시작 신호가 없으면 백업 파일로 복구합니다. 사용자 데이터(페어링/설정)는 기존 폴더에 유지합니다. 자동 업데이트는 쓰기 가능한 폴더의 DeskPetAgent.exe로 실행해야 합니다. 관리자로 실행할 필요는 없습니다.
- beta.5 이하 EXE는 자동 업데이트 기능이 없으므로 자동 업데이트가 포함된 버전으로 한 번 직접 교체해야 합니다. 이후에는 beta.6 이상에서 자동 갱신됩니다. 업데이트 중 잠시 LIVE가 끊길 수 있습니다.

## Windows 로그인 시 자동 실행 · beta.8

- 일반 배포 EXE 첫 실행 시 현재 사용자 Windows 로그인 자동 실행을 등록합니다. 관리자 권한은 필요 없습니다.
- 트레이 → **Windows 로그인 시 자동 실행**에서 ON/OFF를 바꿀 수 있습니다. OFF로 두면 다음 실행 시 다시 켜지지 않습니다.
- EXE는 이동하지 않을 폴더에 두세요. Windows의 시작 앱 설정이 별도로 차단하면 그곳에서 허용해야 합니다. 커스텀 데이터 디렉터리로 실행하는 테스트/개발용 인스턴스에는 자동 등록하지 않습니다.

## Android 전체화면과 자동 위치 날씨 · beta.10

- 하단 낮/메뉴 버튼을 없애고 우측 상단 메뉴만 유지합니다. 직접 낮/야간 전환은 화면 설정에서 가능합니다. 시계를 오른쪽 영역의 가로 전체로 확대하고 날짜 옆에 큰 날씨 온도와 상태별 오리지널 픽셀 날씨 아이콘을 표시합니다. CPU/GPU 카드는 컴팩트한 높이로 제한하고, RAM 게이지를 더 뚜렷하게 표시합니다. 시계와 PC 모니터 사이 간격은 짧게 유지합니다. 브라우저 버전의 레트로 프레임은 유지합니다.
- 메뉴 → 화면 설정 → **날씨 설정 → 현재 위치 자동**을 선택하고 대략적인 위치 권한을 한 번 허용하면, 앱이 화면에 있는 동안 위치와 날씨를 약 30분마다 자동 갱신합니다. 기본 OFF이며 beta.8에서 도시 날씨를 켜 둔 사용자는 자동 위치 모드로 전환됩니다(새 위치 권한은 직접 허용해야 함). GPS/정확한 위치 및 백그라운드 권한은 불필요합니다. 날씨 서비스에 IP 및 0.1도 단위로 줄인 대략적인 좌표만 전달합니다. 위치 제공 기능이 없거나 권한을 거부하면 기존 도시 직접 선택이 가능합니다. 위치 미확인/인터넷 오류 시 이전 정보 또는 안내를 표시합니다.
- Weather data by [Open-Meteo](https://open-meteo.com/) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)); temperature rounded and weather codes translated to Korean. 무료 API는 개인·비상업용 베타에서만 사용하세요. 유료 판매/상업적 운영 전 상업용 API 이용 계약 및 백엔드 구성을 검토해야 합니다.

## 간헐적 연결 끊김 진단 · beta.14

- LIVE 데이터가 5초 이상 지연되거나 요청에 실패하면 RETRY로 표시하고 이전 수치를 잠시 유지합니다. 새 측정값이 15초간 오지 않으면 OFFLINE으로 표시합니다. JS 요청 제한 6.5초, APK 자체 HTTP 제한 5초이며 실패 후 0.75~4초 간격으로 재시도합니다.
- 메뉴의 PC 모니터 → 실시간 PC에서 최근 오류 및 성공 응답 시간(ms)을 확인할 수 있습니다. PC 응답 시간 초과, 접속 거부, 주소 확인 실패, 인증 실패, 측정 데이터 갱신 지연을 구분합니다. 최근 오류는 앱 실행 중에만 보존되고 네트워크로 전송되지 않습니다.

## 반복 연결 오류 · beta.15

- APK의 PC 측정 GET은 매번 연결을 닫고 빠르게 실패한 소켓/EOF/HTTP 프로토콜/I/O 요청을 최대 한 번 다시 시도합니다. 총 제한 5초, 페어링 POST는 재전송하지 않습니다.
- 단발 오류는 새 측정값이 5초 미만이면 LIVE를 유지합니다. 15초 안에 반복 실패하면 RETRY 상태를 유지하고 오류 없이 10초가 지나면 안정 상태로 복귀합니다. 15초 이상 새 측정값이 없으면 OFFLINE입니다. 메뉴에 실패/자동복구 횟수와 오류 종류가 표시됩니다. ADB 로그: `adb logcat -s DeskPetNet:W` (주소와 토큰을 기록하지 않습니다).

## 내장 CPU 온도 센서 · beta.16

- Windows EXE에 LibreHardwareMonitorLib 0.9.6 기반 CPU 전용 .NET 8 self-contained helper를 포함합니다. 별도 LibreHardwareMonitor UI 또는 .NET 설치 없이 동작하며, 원래 LAN/Tailscale 서버는 일반 권한으로 계속 동작합니다. 센서가 없거나 권한이 부족하면 기존 LHM HTTP → psutil → WMI로 대체합니다. WMI는 CPU Package가 아닌 열 영역일 수 있습니다.
- 내장 센서가 드라이버 없음을 보고하고 기존 LHM 센서도 사용할 수 없을 때만 최초 한 번 트레이 설치 안내를 표시합니다. 사용자가 승인하면 공식 PawnIO 2.2.0 설치 파일을 직접 내려받아 고정 길이·SHA-256·Authenticode 검증 후 설치 프로그램에만 관리자 승인을 요청합니다. 설치 실패/거부 시에도 모니터는 계속 실행되며, 트레이 **CPU 온도 드라이버 설정**에서 수동 재시도할 수 있습니다. 보안 기능을 끄지 마세요. 하드웨어/드라이버/권한 제약이 있으면 온도가 표시되지 않을 수 있습니다.
- LibreHardwareMonitor 라이선스 및 포함 모듈 고지는 [sensor/licenses](sensor/licenses)에 있습니다. 원본 [v0.9.6 소스](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/tree/v0.9.6), 공식 [PawnIO 설치 파일](https://github.com/namazso/PawnIO.Setup/releases/tag/2.2.0). PawnIO 설치기는 EXE에 재배포하지 않습니다.
- 화면 · 절전 → 시간 표시에서 24시간제 또는 AM/PM 12시간제를 선택할 수 있으며, 선택은 기기별 저장됩니다. 야간 시간 조건은 그대로 유지합니다.

## CPU 센서 호환성 및 진단 · beta.17

- 공식 LibreHardwareMonitor 일반 ZIP과 같은 .NET Framework 4.7.2 대상 센서 모듈을 우선 사용합니다(Windows 10/11 내장 호환 런타임). 읽기 실패/실행 실패 시 기존 내장 .NET 8 모듈로 자동 대체합니다. 실제 센서가 없으면 기존 WMI 등으로 대체하고 온도를 임의로 만들지 않습니다. Distance to TjMax는 온도값으로 사용하지 않습니다.
- 드라이버 서비스 등록도 확인해 이미 PawnIO가 등록된 PC에서 중복 설치하지 않습니다. 기존 드라이버를 삭제하거나 보안 기능을 변경하지 않습니다.
- `DeskPetAgent.exe --sensor-self-test`는 두 모듈의 런타임, PawnIO 버전, CPU 모델/센서 이름과 값, CPU 구조, 초기화/읽기 실패 단계와 예외 종류를 출력합니다. 주소/페어링 토큰은 출력하지 않습니다.


## beta.18 CPU 온도 권한 / 부하 개선

- PawnIO가 설치됐지만 일반 권한에서 센서 읽기가 불가능하면 트레이 **CPU 온도 권한 설정**에서 최초 1회 관리자 승인을 요청합니다. 현재 로그인한 관리자 계정으로 승인해야 합니다. 관리자 권한은 CPU 전용 작업에만 적용됩니다. 네트워크 서버는 일반 권한입니다.
- 센서 모듈 파일은 빌드 때 고정한 SHA-256을 확인하여 관리자 전용 쓰기 ACL을 가진 Program Files 폴더에 복사합니다. 로그인 작업으로 실행하며, Agent가 없으면 센서 읽기를 멈춥니다. 온도는 보호된 로컬 JSON 파일에서만 읽습니다. 트레이 **CPU 온도 자동 수집 해제**로 작업을 제거할 수 있습니다(보호 폴더와 PawnIO 드라이버는 유지).
- GPU 조회 4초, 실패 시 15초, LHM HTTP 실패 시 15초 간격으로 완화했습니다. 자동 업데이트 다운로드 평균 1 MiB/s 제한. 진단은 기존 Agent를 종료한 뒤 `DeskPetAgent.exe --console --no-gpu --no-cpu-temp`로 센서 폴링을 제외하여 비교할 수 있습니다.


## beta.19 Windows 관리 화면

- `DeskPetAgent.exe`를 더블클릭하면 CMD 없이 네이티브 Windows 관리 창이 표시됩니다. CPU/GPU/RAM 사용률, 온도, PC 주소, 등록된 기기 수, QR, 센서 권한, 업데이트 및 자동 실행을 관리할 수 있습니다.
- X 또는 **트레이로 숨기기**는 창만 숨기며 PC 모니터 연결은 계속 유지됩니다. 트레이 아이콘 기본 동작이나 EXE 재실행으로 기존 창을 다시 엽니다. 실제 종료는 **종료** 메뉴입니다.
- Windows 로그인 자동 실행은 `--hidden` 옵션으로 트레이에만 시작합니다. 기존 페어링 및 센서 권한과 자동 업데이트 설정은 유지합니다.
- **진단 로그**에서 실행 중 최근 로그를 확인할 수 있습니다. CLI가 필요한 경우 `--console`을 사용합니다. PowerShell에서 별도 파일로 센서 진단을 저장하려면 `Start-Process .\DeskPetAgent.exe -ArgumentList '--sensor-self-test --diagnostic-output sensor-test.txt' -Wait`를 사용하세요. 일반 시작/QR 로그에는 페어링 코드를 저장하지 않습니다. 명시적으로 진단 파일을 지정한 서버 실행 로그에는 접속용 코드가 포함될 수 있으므로 공유하지 마세요.
