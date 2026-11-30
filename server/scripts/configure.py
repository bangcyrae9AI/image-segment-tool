"""Generate local deployment secrets without embedding credentials in source."""
import argparse
import os
from pathlib import Path
import secrets


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--token-file", type=Path, required=True)
    args = parser.parse_args()
    token = args.token_file.expanduser().resolve()
    if not token.is_file():
        parser.error("The Hugging Face token file must already exist.")
    target = Path(__file__).resolve().parents[1] / ".env"
    values = {name: secrets.token_hex(24) for name in (
        "RMBG3_DATABASE_PASSWORD", "RMBG3_ROOT_PASSWORD", "RMBG3_BROKER_PASSWORD",
        "RMBG3_ADMIN_PASSWORD", "DJANGO_SECRET_KEY")}
    if any(c in str(token) for c in "'\n\r"):
        parser.error("Choose a token path without single quotes or newlines.")
    values.update({"HF_TOKEN_FILE": "'" + token.as_posix() + "'",
                   "DJANGO_ALLOWED_HOSTS": "localhost,127.0.0.1",
                   "RMBG_BIND_ADDRESS": "127.0.0.1", "RMBG_PORT": "58889",
                   "NVIDIA_VISIBLE_DEVICES": "0,1", "RMBG_PLACEMENT": "balanced"})
    try:
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        parser.error(".env already exists; it was left unchanged.")
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as output:
        output.write("\n".join(f"{key}={value}" for key, value in values.items()) + "\n")
    print("Created .env with unique local secrets. No secrets were printed.")


if __name__ == "__main__":
    main()
