FROM python:3.11-slim-bookworm

ENV TZ=Asia/Seoul \
    LC_ALL=C.UTF-8 \
    LANG=C.UTF-8 \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/models/huggingface

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       build-essential pkg-config default-libmysqlclient-dev default-mysql-client \
       openssh-server ffmpeg libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace
COPY requirements.txt ./
# CUDA libraries ship with the wheels; the host provides the NVIDIA driver.
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir torch==2.10.0 torchvision==0.25.0 \
       --index-url https://download.pytorch.org/whl/cu128 \
    && pip install --no-cache-dir -r requirements.txt \
    && pip check \
    && python -c "from diffusers import AutoModel, BriaFibo2Pipeline; from transformers import Qwen3VLForConditionalGeneration, Qwen3VLProcessor"

COPY . .
COPY scripts/docker-entrypoint.sh /docker-entrypoint.sh
RUN chmod +x /docker-entrypoint.sh
ENTRYPOINT ["/docker-entrypoint.sh"]

EXPOSE 8000
