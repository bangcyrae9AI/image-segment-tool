"""Verify migrations, /image/, and non-debug media serving without GPU or MySQL."""
import importlib
import io
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.update(MYSQL_HOST_ADDR="unused", MYSQL_PASSWORD="test-only",
                  DJANGO_SECRET_KEY="test-only", RMBG_BROKER_URL="memory://",
                  RMBG_RESULT_BACKEND="cache+memory://")


def main():
    from PIL import Image
    from django.conf import settings
    module = importlib.import_module("AnalysisEngine.settings")
    config = {name: getattr(module, name) for name in dir(module) if name.isupper()}
    config.update(DATABASES={"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}},
                  ALLOWED_HOSTS=["testserver"], STATICFILES_DIRS=[])
    with tempfile.TemporaryDirectory() as folder:
        config["MEDIA_ROOT"] = folder
        settings.configure(**config)
        import django
        django.setup()
        from django.core.management import call_command
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.test import Client
        call_command("makemigrations", check=True, dry_run=True, verbosity=0)
        call_command("migrate", interactive=False, verbosity=0)
        client = Client()
        assert settings.DEBUG is False
        assert client.get("/image/").json()["count"] == 0
        image = Image.new("RGBA", (32, 24), (15, 50, 100, 128))
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        task = Mock()
        task.get.return_value = [image]
        with patch("WebAnalyzer.models.app.send_task", return_value=task):
            response = client.post("/image/", {
                "image": SimpleUploadedFile("sample.png", buffer.getvalue(), content_type="image/png"),
                "mask_blur": "0", "mask_offset": "0", "invert_output": "false"})
        assert response.status_code == 201, response.content
        token = response.json()["image_token"]
        details = client.get(f"/image/?token={token}").json()
        url = details["results"][0]["result_images"][0]["image"]
        from urllib.parse import urlsplit
        png = client.get(urlsplit(url).path)
        assert png.status_code == 200
        content = b"".join(png.streaming_content)
        png.close()
        with Image.open(io.BytesIO(content)) as output:
            assert output.mode == "RGBA" and output.size == (32, 24)
        print("Migration consistency, fresh database, POST 201, GET and RGBA media: passed")


if __name__ == "__main__":
    main()
