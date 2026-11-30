# RMBG 3.0 서버 설치

클라이언트 설치 파일에는 모델이 포함되지 않습니다. 이미 사용 가능한 `/image/` 서버가 있다면
프로그램의 **서버 설정**에 그 주소만 입력하면 됩니다.

## 준비

- Linux 또는 NVIDIA GPU를 사용할 수 있는 WSL2 환경
- Docker Engine, Docker Compose v2, NVIDIA Container Toolkit
- CUDA 12.8을 지원하는 NVIDIA 드라이버
- 검증 환경: RTX 4090 24 GB × 2, RAM 188 GiB, Ubuntu 22.04
- 최초 가중치 다운로드와 이미지 빌드를 위한 인터넷 및 충분한 디스크 공간

본인 Hugging Face 계정으로 아래 **두 모델**의 접근 조건을 확인하고 승인받습니다.

- https://huggingface.co/briaai/RMBG-3.0
- https://huggingface.co/briaai/Fibo-2.0-edit-turbo

두 저장소에 대한 읽기 권한이 있는 토큰을 본인 서버에 로그인해 저장합니다.
`hf auth login`을 사용할 수 있습니다. 토큰이나 `.env`를 GitHub에 올리지 마세요.
BRIA 모델의 상업적 이용에는 별도 계약이 필요합니다.

## 시작

```bash
git clone https://github.com/bangcyrae9AI/image-segment-tool.git
cd image-segment-tool/server
# 실제 토큰 파일 위치로 지정합니다. 파일 내용은 출력하지 않습니다.
python3 scripts/configure.py --token-file "$HOME/.cache/huggingface/token"
docker compose -p image-segment-tool3 config --quiet
docker compose -p image-segment-tool3 up -d --build
docker compose -p image-segment-tool3 logs -f main
```

설정 스크립트는 서로 다른 무작위 비밀번호와 Django 비밀키를 `.env`에 생성합니다.
기존 `.env`가 있으면 덮어쓰지 않습니다. 관리자 사용자 이름은 `admin`이고 비밀번호는 생성한
`.env`의 `RMBG3_ADMIN_PASSWORD`입니다. 모델 캐시, 데이터베이스와 이미지는 이름 있는 Docker 볼륨에 저장됩니다.
Hugging Face 토큰 파일만 읽기 전용으로 마운트합니다.

기본 API 주소는 `http://127.0.0.1:58889/image/`입니다.
다른 프로젝트와 구별되는 Compose 프로젝트 이름을 사용하므로 기존 2.0 서버를 교체할 필요가 없습니다.
이미 58889 포트를 사용 중이면 `.env`의 `RMBG_PORT`를 바꾸고 클라이언트 주소에도 반영하세요.
첫 요청은 모델 다운로드와 로딩 때문에 오래 걸릴 수 있습니다.

## 다른 PC에서 연결

기본 구성은 서버의 로컬 PC에서만 접근하도록 바인딩합니다. 사설망에서 사용할 경우 `.env`의
`RMBG_BIND_ADDRESS`를 서버의 사설망 IP로, `DJANGO_ALLOWED_HOSTS`를 실제 IP 또는 호스트명으로 설정한 뒤
`docker compose -p image-segment-tool3 up -d`를 실행합니다.
클라이언트에는 `http://서버주소:포트/image/`를 입력합니다.

이 구성은 로컬·신뢰할 수 있는 사설망을 위한 기본 배포이며 업로드 API에는 사용자 인증이 없습니다.
인터넷에 공개하려면 인증·TLS·접근 제한과 미디어 보관 정책을 별도로 구성해야 합니다.
다운로드한 클라이언트에 운영 토큰이나 개인 토큰을 배포하지 마세요.

## GPU 설정

기본 `.env`는 `NVIDIA_VISIBLE_DEVICES=0,1`, `RMBG_PLACEMENT=balanced`로 두 GPU에 분산합니다.
단일 GPU와 시스템 RAM으로 CPU 오프로딩을 시도하려면 다음처럼 바꿉니다.

```dotenv
NVIDIA_VISIBLE_DEVICES=0
RMBG_PLACEMENT=model
```

단일 GPU 구성의 성능·최소 RAM은 별도 실기 검증하지 않았습니다. CPU만으로 실행하는 모드는 지원하지 않습니다.

## 운영

```bash
docker compose -p image-segment-tool3 ps
docker compose -p image-segment-tool3 logs --tail=100 main
docker compose -p image-segment-tool3 stop
docker compose -p image-segment-tool3 start
```

저장한 이미지와 데이터베이스는 자동 삭제를 예약하지 않습니다. 운영자가 보관·정리 기준을 정하세요.
볼륨 삭제는 저장한 데이터와 모델 캐시를 제거하므로 일반 중지 과정에서는 볼륨을 삭제하지 않습니다.
