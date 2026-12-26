# DeskPet PC Monitor

**서랍 속 안드로이드 공기기를 PC 상태에 반응하는 픽셀 펫 데스크 모니터로.**

Windows PC의 CPU·GPU·RAM 사용률과 온도를 스마트폰에서 실시간으로 확인하세요. PC가 바쁘거나 뜨거워지면 픽셀 펫의 모습과 테두리 효과가 달라집니다.

[![Open Beta](https://img.shields.io/badge/Open_Beta-v0.5.0--beta.19-278c7b)](https://github.com/mojjong/deskpet-pc-monitor/releases/tag/v0.5.0-beta.19)
[![Windows](https://img.shields.io/badge/Windows-10%20%2F%2011%20x64-0078D4)](https://github.com/mojjong/deskpet-pc-monitor/releases)
[![Android](https://img.shields.io/badge/Android-8.0%2B-3DDC84)](https://github.com/mojjong/deskpet-pc-monitor/releases)

## 다운로드

현재 공개 베타: **v0.5.0-beta.19**

| 플랫폼 | 다운로드 | 요구 사항 |
| --- | --- | --- |
| Windows | [DeskPetAgent.exe](https://github.com/mojjong/deskpet-pc-monitor/releases/download/v0.5.0-beta.19/DeskPetAgent.exe) | Windows 10/11 x64 · 별도 Python 설치 불필요 |
| Android | [DeskPet.apk](https://github.com/mojjong/deskpet-pc-monitor/releases/download/v0.5.0-beta.19/DeskPet.apk) | Android 8.0(API 26) 이상 |
| 브라우저 | PC 관리 화면에서 브라우저 연결 QR 선택 | 설치 없이 사용 가능 |

[전체 릴리스 및 SHA-256 체크섬](https://github.com/mojjong/deskpet-pc-monitor/releases) · [버그 신고 및 기능 제안](https://github.com/mojjong/deskpet-pc-monitor/issues)

> 현재 무료 공개 베타이며, PRO 테스트 기능은 기본 활성화되어 있습니다. 결제 기능은 포함하지 않습니다.

## 주요 기능

- **PC 상태:** CPU·GPU 사용률 및 온도, RAM 사용률, 실시간 연결 상태.
- **반응형 픽셀 펫:** NORMAL / BUSY / HOT 상태별 기본 GIF 3종, SLEEP / OFFLINE 연출, 사용자 GIF 3슬롯 및 테두리 FX 설정.
- **탁상시계:** 날짜·날씨 아이콘, 현재 위치 기반 날씨(선택), AM/PM 또는 24시간제, 야간 저휘도, 픽셀 시프트.
- **Windows 관리 화면:** 실시간 지표, PC 연결 QR, 센서 설정, 자동 실행/업데이트, 진단 로그.
- **간편 연결:** 5분 유효 일회용 QR, 재시작 후 자동 재연결, 일반 LAN 또는 Tailscale 지원.
- **오프라인 사용:** PC가 꺼져도 APK 내장 시계와 픽셀 펫은 계속 표시되며 OFFLINE 상태로 전환.

## 1. 설치 및 연결

### Windows PC

1. 공식 릴리스에서 `DeskPetAgent.exe`를 다운로드하고 이동하지 않을 폴더에 저장합니다. 자동 업데이트를 위해 현재 사용자가 쓸 수 있는 폴더를 사용하세요.
2. EXE를 더블클릭하면 **CMD 없이 Windows 관리 화면**이 열립니다.
3. 관리 화면에서 **QR 연결 / 주소 복사**를 선택합니다.
4. 일반 Wi-Fi 사용자는 LAN 주소, Tailscale 사용자는 PC와 휴대폰을 같은 신뢰된 tailnet에 연결한 후 Tailscale 주소를 선택합니다.

### Android 공기기

1. 같은 공식 릴리스의 `DeskPet.apk`를 다운로드합니다.
2. APK를 여는 브라우저 또는 파일 관리자에 **출처를 알 수 없는 앱 설치**를 일시적으로 허용합니다. 설치를 마친 뒤 해당 허용을 다시 끄세요.
3. DeskPet 앱을 실행하고 우측 상단 메뉴 → **PC 연결 설정 → QR 스캔**을 선택합니다. 최초 카메라 사용 권한을 허용합니다.
4. PC 관리 화면의 QR을 스캔합니다. **LIVE** 표시가 나타나면 연결 완료입니다.

QR은 5분 동안 한 번만 사용할 수 있습니다. 만료되었거나 이미 사용했다면 PC에서 **새 페어링 코드**를 발급하세요. 앱 내 스캔을 권장하며, 외부 QR 스캐너의 앱 실행 지원 여부는 기기에 따라 다릅니다. QR 스캔이 어려우면 앱 PC 연결 설정에서 주소를 직접 입력하세요.

브라우저 방식은 PC QR 창에서 **브라우저 연결**을 선택합니다. APK와 브라우저는 각각 페어링하며, 연결 정보는 재시작 후에도 유지됩니다. 필요 시 연결 해제 후 재등록할 수 있습니다.

PC와 휴대폰이 서로 통신할 수 있는 신뢰된 네트워크여야 합니다. 인터넷 포트포워딩은 필요하지 않으며 사용하지 마세요.

## 2. CPU 온도가 표시되지 않을 때

별도 LibreHardwareMonitor 프로그램 설치 없이 내장 센서 라이브러리를 사용합니다. 다만 CPU와 Windows 보안 환경에 따라 공식 PawnIO 드라이버 및 최초 1회 관리자 권한 설정이 필요할 수 있습니다.

| 상태 | 조치 |
| --- | --- |
| 드라이버 설치 필요 | PC 관리 화면 또는 트레이의 **CPU 온도 드라이버 설정**(GUI에서는 **드라이버**) → 승인 후 공식 PawnIO 설치 |
| 최초 1회 권한 설정 필요 | **CPU 온도 권한 설정**(GUI에서는 **권한 설정**) → 현재 로그인한 관리자 계정으로 승인 |
| 온도 표시 정상 | 추가 설치나 관리자 승인은 필요하지 않음 |
| 여전히 표시되지 않음 | 관리 화면의 센서 상태 및 진단 로그 확인 → [Issues](https://github.com/mojjong/deskpet-pc-monitor/issues) |

센서 권한 설정은 **CPU 수집 프로세스에만** 적용됩니다. 일반 DeskPetAgent 네트워크 서버는 관리자 권한으로 실행되지 않습니다. 승인 후 작업 스케줄러를 이용해 로그인 시 자동 실행하며, Agent를 종료하면 센서 측정을 멈춥니다. 기존 PawnIO가 설치된 PC는 중복 설치하지 않습니다.

관리자 권한의 CPU 온도 자동 수집을 중지하려면 **CPU 온도 자동 수집 해제**를 이용하세요(예약 작업 제거, 보호된 센서 파일과 PawnIO는 유지하며 일반 권한의 대체 센서는 사용될 수 있음). GPU 지표는 현재 NVIDIA의 `nvidia-smi`를 기반으로 하며 미지원 기기와 온도 센서는 `—`로 표시됩니다. WMI 대체 온도는 CPU Package 온도와 다를 수 있습니다.

## 3. Windows 관리 화면과 트레이

| 동작 | 결과 |
| --- | --- |
| EXE 직접 실행 | 관리 화면 열기 |
| 우측 상단 X / 트레이로 숨기기 | 작업표시줄에서 숨김 · LIVE 연결 유지 |
| 트레이 아이콘 기본 동작 / EXE 재실행 | 기존 관리 화면 다시 열기 |
| Windows 로그인 | 자동 실행이 ON이면 트레이에서 시작 |
| 종료 | Agent와 PC 지표 전송 완전히 종료 |

관리 화면에서 CPU·GPU·RAM, PC 주소, 등록된 기기 수, 센서 상태를 확인할 수 있습니다. **자동 업데이트**, **Windows 자동 실행**을 각각 ON/OFF 할 수 있습니다. 로그인 자동 실행은 첫 일반 배포 EXE 실행 시 등록되며, OFF로 변경하면 임의로 다시 활성화하지 않습니다.

트레이에 아이콘이 보이지 않으면 Windows 알림 영역의 숨겨진 아이콘을 확인하세요.

## 4. 화면·꾸미기와 업데이트

### Android 화면 설정

- 가로 전체화면, 앱 실행 중 화면 자동 꺼짐 방지(사용자가 잠그거나 OS가 종료하는 경우 등은 예외).
- 우측 상단 메뉴에서 사용자 GIF, BUSY/HOT 테두리 FX, 야간 모드, 시간 표시 방식 설정.
- GIF는 기기에 저장되며, 허용 크기·프레임·재생 간격 검사를 거칩니다.
- **화면·절전 → 날씨 설정**에서 도시 직접 선택 또는 현재 위치 자동을 선택할 수 있습니다. 자동 위치는 대략적인 위치 권한이 필요하고 기본적으로 꺼져 있습니다. 날씨는 약 30분마다 갱신되며 인터넷 연결이 필요합니다.

### 새 버전 설치

| 플랫폼 | 업데이트 방법 |
| --- | --- |
| Windows | 관리 화면의 **업데이트 확인** 또는 자동 업데이트 사용. 검증된 EXE 교체 후 자동 재실행 |
| Android | 앱 메뉴의 **앱 업데이트** → 다운로드 → Android 설치 확인 |

Windows 자동 업데이트는 시작 약 15초 후 및 24시간 간격으로 확인합니다. 버전·공개 인증서 지문·서명된 메타데이터·파일 크기·SHA-256을 검증하고, 새 버전 시작에 실패하면 이전 EXE로 복구합니다. 백그라운드 다운로드는 평균 약 1 MiB/s로 제한합니다.

공개 서명된 APK(beta.5 이상)는 동일 앱을 삭제하지 않고 업데이트할 수 있습니다. 최초 임시 디버그 서명 APK(beta.4 이하)나 다른 서명 키로 설치한 APK는 호환되지 않을 수 있으며, 삭제 후 설치하면 기존 설정과 GIF가 지워집니다.

beta.5 이하 Windows EXE는 자동 업데이트 기능이 없으므로 한 번 직접 교체해야 합니다. 업데이트 중 잠시 LIVE 연결이 끊겼다가 다시 연결될 수 있습니다.

## 자주 묻는 질문

| 현상 | 확인할 사항 |
| --- | --- |
| LIVE가 안 뜨거나 OFFLINE | PC Agent 실행 여부, IP 주소, TCP 8765 방화벽, Wi-Fi/LAN 또는 Tailscale 연결 확인 |
| LIVE와 RETRY가 반복 | 앱 메뉴의 PC 모니터 → 실시간 PC에서 최근 오류 및 응답 시간, 자동 복구 횟수 확인 |
| CPU 온도만 비어 있음 | 위 CPU 온도 권한 설정 절차 확인 |
| GPU가 비어 있음 | NVIDIA GPU 및 드라이버/`nvidia-smi` 지원 여부 확인 |
| APK 업데이트가 실패 | 기존 설치 앱과 배포 APK 서명, 버전 비교, 설치 출처 허용 확인 |
| 창이 사라짐 | 트레이 아이콘을 열거나 EXE를 다시 실행 |
| 전체화면/GIF가 깨짐 | Android System WebView 업데이트 및 기기 호환성 확인 |

단발성 네트워크 오류에는 이전 수치를 잠시 유지하고, 반복 실패 시 RETRY, 15초 이상 새 측정값이 없으면 OFFLINE으로 전환합니다. PC 연결이 복귀하면 자동 재시도합니다.

## 보안 및 개인정보

- **SmartScreen:** EXE의 Authenticode 코드 서명은 아직 없습니다. 공식 GitHub 릴리스와 SHA-256 체크섬을 확인하고 출처나 경고가 의심스러우면 실행하지 마세요. 업데이트 메타데이터는 별도로 서명됩니다.
- **방화벽:** TCP 8765 인바운드는 신뢰하는 개인 LAN의 로컬 서브넷 또는 필요한 Tailscale 기기/인터페이스에만 허용하세요. 방화벽 전체 해제, 공용 Wi-Fi 및 인터넷 포트 노출은 피하세요.
- **인증:** 일회용 QR, PC에는 토큰의 SHA-256 해시만 저장합니다. 로컬 HTTP는 암호화되지 않으므로 신뢰하는 네트워크에서만 사용하세요. Tailscale은 필요한 기기만 접근하도록 설정하세요.
- **데이터:** PC 지표와 GIF는 자체 클라우드 서버로 전송하지 않습니다. PC 페어링 정보는 `%APPDATA%\DeskPetAgent\devices.json`에, 앱 주소·토큰 및 GIF 설정은 앱 내부 저장소에 보관됩니다.
- **날씨:** 선택 기능으로, 외부 날씨 서비스에 IP 및 0.1도 단위로 줄인 대략적인 좌표를 전달합니다.
- **피드백:** [GitHub Issues](https://github.com/mojjong/deskpet-pc-monitor/issues)에 OS, 앱/EXE 버전, 증상과 관련 진단 정보를 알려 주세요. 페어링 QR, 접속 토큰, 개인 IP 주소, `devices.json`은 공유하지 마세요.

## 개발자 문서

<details>
<summary>구조 및 소스 실행</summary>

- `deskpet_agent.py`: HTTP 서버, 일회용 페어링, 지표 수집.
- `deskpet_window.py`, `deskpet_tray.py`: Windows 관리 화면, 트레이.
- `deskpet_desktop.py`: 창 활성화 및 진단 출력.
- `deskpet_sensors.py`, `deskpet_sensor_bridge.py`, `sensor/`: CPU 센서 및 보호된 권한 설정.
- `deskpet_update.py`, `deskpet_startup.py`: 서명된 업데이트 및 로그인 자동 실행.
- `index.html`: 브라우저/APK 공용 UI. `android/`: Kotlin WebView 컨테이너.
- `tests/`, `.github/workflows/`: 기능 테스트 및 빌드.

로컬 통신은 TCP 8765의 HTTP JSON 폴링이며 POST `/api/v1/pair`와 인증 GET `/api/v1/metrics`를 사용합니다. CPU/RAM 기본 샘플링 1초, GPU 조회 4초(실패 시 15초). 네트워크 서버는 일반 권한으로 유지합니다.

Python 3.12에서 소스 서버 실행(콘솔):

```powershell
py -3.12 -m pip install psutil==7.2.2 qrcode==8.2
py -3.12 deskpet_agent.py
```

테스트:

```powershell
py -3.12 deskpet_agent.py --bind 127.0.0.1 --no-gpu --no-cpu-temp
py -3.12 deskpet_agent.py --list-devices
py -3.12 tests/smoke_test.py
```

`--qr-ip`는 실제 PC 주소를 지정합니다. `--no-auth` 및 `--legacy-token`은 개발·호환성 테스트 전용이며 일반 사용자에게 권장하지 않습니다. 브라우저 `?pro=0`으로 무료 모드를 테스트할 수 있습니다.

</details>

<details>
<summary>Windows / Android 빌드 및 배포</summary>

**Windows:** Python 3.12 x64, .NET 8 SDK 및 .NET Framework 4.7.2 빌드 대상이 필요합니다. 현재 정식 베타 빌드는 [build-windows.yml](.github/workflows/build-windows.yml)을 기준으로 하며, .NET Framework 및 .NET 8 센서 helper 빌드, 라이선스 수집, 파일 해시 고정, GUI용 PyInstaller `--onefile --windowed` 패키징과 테스트를 수행합니다. Windows만 빌드하려면 GitHub Actions에서 **Build Windows**를 수동 실행하세요. 결과물은 `dist/DeskPetAgent.exe`입니다.

**Android:** JDK 17, Android SDK 35, Gradle 8.9. Android Studio에서 `android/`를 열거나 아래 명령을 실행하세요. 루트 HTML은 빌드 시 자동 복사됩니다.

```bash
cd android
gradle :app:testDebugUnitTest :app:assembleDebug
```

APK: `android/app/build/outputs/apk/debug/app-debug.apk`.

**릴리스:** [Build Android & Windows](.github/workflows/build-android.yml)가 main 및 버전 태그에서 두 플랫폼과 레이아웃/재연결 테스트를 검증한 뒤 Pre-release에 EXE, APK, 체크섬 및 서명된 업데이트 메타데이터를 게시합니다. 기존 버전 릴리스는 덮어쓰지 않습니다.

**관리자 서명 설정:** `scripts/setup-android-signing.ps1`으로 소유자 키를 생성/재사용하고 Actions Secrets 및 공개 인증서 지문을 설정하세요. 키와 암호는 Git에 저장하지 말고 안전하게 별도 백업하세요. 서명 정보가 없거나 지문이 다르면 공개 배포가 중단되며, 로컬 debug APK는 배포 APK와 서명이 다릅니다. 새 공개 버전마다 Android versionCode를 증가시킵니다. Play Store 출시 시 자체 APK 업데이트 및 설치 권한을 제거하고 Play 업데이트 정책에 맞춰야 합니다.

</details>

<details>
<summary>고급 진단 및 저장소 초기화</summary>

Windows 관리 화면의 **진단 로그**에서 최근 기록을 확인할 수 있습니다. CMD 대신 GUI로 빌드되므로 PowerShell에서 파일로 센서 진단을 받으려면 다음 명령을 실행합니다.

```powershell
Start-Process .\DeskPetAgent.exe -ArgumentList '--sensor-self-test --diagnostic-output sensor-test.txt' -Wait
Get-Content .\sensor-test.txt
```

센서 진단은 두 런타임, PawnIO 버전, CPU 모델과 실제 센서값을 출력합니다. 필요한 경우 동일 관리자 계정의 관리자 PowerShell에서도 비교해 보세요. 일반 권한의 직접 자가 진단 결과가 unavailable이더라도 별도 권한 수집 작업이 정상이라면 앱 온도는 표시될 수 있습니다.

GPU 및 CPU 온도 조회를 제외한 네트워크 비교 테스트는 기존 Agent를 종료한 뒤 실행합니다.

```powershell
.\DeskPetAgent.exe --console --no-gpu --no-cpu-temp
```

모든 등록 기기를 해제하려면 Agent를 종료하고 실행합니다.

```powershell
Start-Process .\DeskPetAgent.exe -ArgumentList '--revoke-devices' -Wait
```

일반 GUI 로그에는 페어링 코드를 기록하지 않습니다. 명시적으로 진단 파일을 지정한 서버 실행 로그에는 접속 코드가 포함될 수 있으므로 외부에 공유하지 마세요.

</details>

## 오픈소스 및 라이선스

- CPU 센서: [LibreHardwareMonitorLib v0.9.6](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/tree/v0.9.6), [공식 PawnIO 2.2.0](https://github.com/namazso/PawnIO.Setup/releases/tag/2.2.0). 포함 라이선스는 [sensor/licenses](sensor/licenses) 및 트레이의 센서 오픈소스 라이선스에서 확인할 수 있습니다. PawnIO 설치기는 내장 재배포하지 않으며 공식 파일을 크기·SHA-256·Authenticode 검사 후 설치합니다.
- Weather data by [Open-Meteo](https://open-meteo.com/) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). 현재 무료 API 사용은 개인·비상업용 베타 범위이며, 상업적 운영 전에 별도 이용 조건을 검토해야 합니다.
- DeskPet 프로젝트 자체의 소스 재배포 및 라이선스 정책은 아직 별도로 정해지지 않았습니다.
