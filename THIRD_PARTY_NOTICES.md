# 외부 구성 요소

프로그램 소스는 GPL-3.0으로 배포합니다. 원래의 Image Segment Tool 클라이언트 및
RMBG REST API 소스를 바탕으로 RMBG 3.0 엔진과 마스크 스튜디오 UI를 추가한 배포입니다.
기존 파일의 고지는 유지합니다.

Windows 배포 파일에는 다음 외부 구성 요소가 포함됩니다. 각 구성 요소의 저작권과
라이선스는 해당 권리자에게 있으며, 해당 전문은 `licenses/`에 함께 제공합니다.

| 구성 요소 | 라이선스 | 원본 |
|---|---|---|
| Python | PSF License | https://www.python.org/ |
| PyQt5 | GPL v3 | https://www.riverbankcomputing.com/software/pyqt/ |
| Qt 5 | LGPL v3 및 포함 구성 요소별 조건 | https://www.qt.io/licensing/ |
| PyQt5-sip | SIP 라이선스 | https://github.com/Python-SIP/sip |
| Pillow | MIT-CMU 및 포함 구성 요소별 조건 | https://python-pillow.github.io/ |
| Requests | Apache 2.0 | https://requests.readthedocs.io/ |
| urllib3 | MIT | https://urllib3.readthedocs.io/ |
| certifi | MPL 2.0 | https://github.com/certifi/python-certifi |
| charset-normalizer | MIT | https://github.com/jawah/charset_normalizer |
| idna | BSD 3-Clause | https://github.com/kjd/idna |
| PyInstaller 부트로더 | GPL v2 + 배포 예외 | https://pyinstaller.org/ |

Qt는 PyQt5 wheel의 동적 링크 라이브러리로 포함됩니다. Qt의 LGPL 권리에는 수정본의 교체와
해당 목적의 리버스 엔지니어링에 관한 권리가 포함됩니다.
이 저장소의 빌드 절차와 해당 버전의 공개 소스로 다시 빌드할 수 있습니다.
Qt 5.15.2 소스: https://download.qt.io/archive/qt/5.15/5.15.2/single/

서버의 Python 의존성은 `server/requirements.txt` 및 각 패키지의 라이선스를 따릅니다.
서버 모델 가중치, 학습 데이터, Hugging Face 인증 토큰은 배포하지 않습니다.
BRIA 모델은 앱 코드의 GPL 라이선스와 별개이며 아래 모델의 이용 조건을 따릅니다.

- https://huggingface.co/briaai/RMBG-3.0
- https://huggingface.co/briaai/Fibo-2.0-edit-turbo
