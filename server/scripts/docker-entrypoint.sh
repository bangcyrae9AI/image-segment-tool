#!/usr/bin/env bash
set -e
cd /workspace
python3 manage.py migrate --noinput
python3 - <<'PY'
import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'AnalysisEngine.settings')
import django
django.setup()
from django.contrib.auth import get_user_model
User = get_user_model()
name = os.environ['DJANGO_SUPERUSER_USERNAME']
if not User.objects.filter(username=name).exists():
    User.objects.create_superuser(name, os.environ['DJANGO_SUPERUSER_EMAIL'],
                                  os.environ['DJANGO_SUPERUSER_PASSWORD'])
PY
celery -A AnalysisEngine worker --concurrency=1 --prefetch-multiplier=1 --queues=WebAnalyzer --loglevel=info &
worker_pid=$!
python3 manage.py runserver --noreload --insecure 0.0.0.0:8000 &
web_pid=$!
trap 'kill "$worker_pid" "$web_pid" 2>/dev/null || true; wait || true' EXIT TERM INT
wait -n "$worker_pid" "$web_pid"
