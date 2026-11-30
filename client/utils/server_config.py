"""User-selected server endpoint; no organization-specific defaults."""
import json
import os
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from utils.path_manager import PathManager

DEFAULT_API_URL = "http://127.0.0.1:58889/image/"


def normalize_api_url(value):
    if not isinstance(value, str):
        raise ValueError("서버 주소를 문자열로 입력하세요.")
    parts = urlsplit(value.strip())
    try:
        parts.port
    except ValueError as exc:
        raise ValueError("서버 포트 번호를 확인하세요.") from exc
    if (parts.scheme not in {"http", "https"} or not parts.hostname
            or parts.username is not None or parts.password is not None
            or parts.query or parts.fragment or any(c.isspace() for c in value)):
        raise ValueError("http:// 또는 https://로 시작하는 서버 주소를 입력하세요.\n계정 정보, 쿼리, 공백은 포함할 수 없습니다.")
    path = parts.path.rstrip("/")
    if not path.endswith("/image"):
        path += "/image"
    return urlunsplit((parts.scheme, parts.netloc, path + "/", "", ""))


def load_api_url():
    value = os.getenv("RMBG_API_URL")
    if not value:
        try:
            value = json.loads(Path(PathManager.get_config_path()).read_text(encoding="utf-8")).get("api_url")
        except (OSError, ValueError, AttributeError):
            pass
    try:
        return normalize_api_url(value or DEFAULT_API_URL)
    except ValueError:
        return DEFAULT_API_URL


def save_api_url(value):
    value = normalize_api_url(value)
    path = Path(PathManager.get_config_path())
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            data = {}
    except (OSError, ValueError):
        data = {}
    data["api_url"] = value
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)
    return value
