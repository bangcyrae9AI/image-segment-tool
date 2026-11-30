# 소스 실행, 테스트와 Windows 빌드

Windows x64, Python 3.13을 기준으로 합니다.

```powershell
git clone https://github.com/bangcyrae9AI/image-segment-tool.git
cd image-segment-tool
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r client/requirements-build.txt
python client/main.py
```

테스트는 가짜 이미지와 모의 HTTP 응답을 사용합니다. GPU나 모델 접근 토큰이 필요하지 않습니다.

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'
python -m unittest discover -s client/tests -v
```

Windows 설치 파일은 [Inno Setup 6](https://jrsoftware.org/isinfo.php)이 추가로 필요합니다.

```powershell
.\scripts\build-windows.ps1 -Version 3.1.0
```

`release/`에 사용자 계정 설치 프로그램, 무설치 ZIP과 SHA256 체크섬이 생성됩니다.
라이선스 고지와 해당 태그의 소스 코드를 함께 배포하세요.
PyInstaller와 Inno Setup의 입력은 저장소에 포함되어 있습니다.

GitHub Actions는 Windows에서 테스트, 실행 파일 빌드, 설치·실행·제거 검증을 수행합니다.
서버는 별도 Linux 작업에서 빈 데이터베이스 마이그레이션, API와 PNG 응답, Compose 설정을 검증합니다.
`v*` 태그를 push하면 같은 작업이 끝난 뒤 GitHub Release를 생성합니다.
새 버전 번호를 사용할 때는 빌드 스크립트 기본값, Inno Setup, 워크플로와 문서를 함께 갱신합니다.

설정 초기화가 필요한 경우 앱을 종료하고 `%APPDATA%\ImageSegmentTool3Public\config.json`을 백업한 뒤 이름을 바꾸세요.
기존 2.0과 사내용 3.0의 설정에는 영향을 주지 않습니다.
