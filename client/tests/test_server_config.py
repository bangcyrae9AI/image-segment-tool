import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PyQt5.QtWidgets import QApplication
from core.dialog.server_settings_dialog import ServerSettingsDialog
from utils.server_config import DEFAULT_API_URL, load_api_url, normalize_api_url, save_api_url


class ServerConfigTests(unittest.TestCase):
    def test_addresses_and_invalid_inputs(self):
        self.assertEqual(normalize_api_url("https://example.com"), "https://example.com/image/")
        self.assertEqual(normalize_api_url("http://localhost:58889/image/"), DEFAULT_API_URL.replace("127.0.0.1", "localhost"))
        self.assertEqual(normalize_api_url("https://example.com/rmbg/image"), "https://example.com/rmbg/image/")
        for bad in ("example.com", "file:///tmp/a", "http://user:pass@example.com", "https://example.com?a=b",
                    "https://example.com/#fragment", "http://bad host", "http://localhost:99999", None, 123):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                normalize_api_url(bad)

    def test_persistence_preserves_other_preferences_and_env_override(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            path.write_text(json.dumps({"load_dir": "Downloads"}), encoding="utf-8")
            with patch("utils.server_config.PathManager.get_config_path", return_value=str(path)), patch.dict(os.environ, {"RMBG_API_URL": ""}):
                self.assertEqual(load_api_url(), DEFAULT_API_URL)
                save_api_url("https://example.com")
                self.assertEqual(json.loads(path.read_text())["load_dir"], "Downloads")
                self.assertEqual(load_api_url(), "https://example.com/image/")
                with patch.dict(os.environ, {"RMBG_API_URL": "http://localhost:9000"}):
                    self.assertEqual(load_api_url(), "http://localhost:9000/image/")
                path.write_text('{"api_url": 7}', encoding="utf-8")
                self.assertEqual(load_api_url(), DEFAULT_API_URL)

    def test_dialog_validates_before_accepting(self):
        app = QApplication.instance() or QApplication([])
        dialog = ServerSettingsDialog(DEFAULT_API_URL)
        dialog.address.setText("not a URL")
        dialog._validate()
        self.assertEqual(dialog.result(), 0)
        self.assertTrue(dialog.error.text())
        dialog.address.setText("https://example.com")
        dialog._validate()
        self.assertEqual(dialog.result(), dialog.Accepted)
        self.assertEqual(dialog.api_url, "https://example.com/image/")
