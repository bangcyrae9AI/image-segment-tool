"""Exercise real Qt events, background renders, and exported PNG pixels."""
import io
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
WORKSPACE = Path(__file__).resolve().parents[2]
TEMP = WORKSPACE / ".validation" / "editor-tests"
TEMP.mkdir(parents=True, exist_ok=True)
tempfile.tempdir = str(TEMP)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PIL import Image, ImageDraw
from PyQt5.QtCore import QMimeData, QPoint, QPointF, Qt, QUrl
from PyQt5.QtGui import QDragEnterEvent, QDropEvent, QFontDatabase, QImage
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication
from core.dialog.main_dialog import MainUI
from core.services.mask_editor import edit_mask
from utils.worker_thread import WorkerThread


def image_bytes(image):
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def qt_pixels(image):
    rgba = image.convertToFormat(QImage.Format_RGBA8888)
    return rgba.bits().asstring(rgba.byteCount())


class EditorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        font = Path("C:/Windows/Fonts/malgun.ttf")
        if font.exists():
            QFontDatabase.addApplicationFont(str(font))

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.env = patch.dict(os.environ, {"APPDATA": str(self.root / "settings")})
        self.env.start()
        self.ui = MainUI()
        self.ui.show()
        self.paths, self.bases = [], []
        for name, color in (("한글-a", (13, 41, 107)), ("b", (180, 71, 20))):
            image = Image.new("RGBA", (61, 45), color + (0,))
            mask = Image.new("L", image.size, 0)
            ImageDraw.Draw(mask).rectangle((20, 12, 40, 32), fill=255)
            image.putalpha(mask)
            source = self.root / (name + ".png")
            image.convert("RGB").save(source)
            self.paths.append(str(source))
            self.bases.append(image)

    def wait(self, predicate, seconds=8):
        deadline = time.monotonic() + seconds
        while not predicate() and time.monotonic() < deadline:
            QTest.qWait(10)
        self.assertTrue(predicate(), "Qt background work did not finish")
        self.app.processEvents()

    def load_results(self):
        self.ui.file_list_widget.add_file_to_list(self.paths)
        self.wait(lambda: self.ui.file_list_widget.rowCount() == 2
                  and not self.ui.file_list_widget.thread_pool.activeThreadCount())
        for path, base in zip(self.paths, self.bases):
            self.ui.handle_processed_image(path, {"png_bytes": image_bytes(base)})
        self.wait(lambda: not self.ui._render_pending and not self.ui._render_tasks)

    def tearDown(self):
        self.ui.render_timer.stop()
        self.ui.render_pool.waitForDone()
        self.ui.file_list_widget.thread_pool.waitForDone()
        self.app.processEvents()
        self.ui.close()
        self.app.processEvents()
        self.env.stop()
        self.temp.cleanup()

    def test_local_mask_does_not_accumulate_or_modify_base(self):
        base = self.bases[0]
        original = base.tobytes()
        expanded = edit_mask(base, {"mask_offset": 2})
        self.assertEqual(expanded.getpixel((18, 10))[3], 255)
        self.assertEqual(expanded.getpixel((17, 10))[3], 0)
        eroded = edit_mask(base, {"mask_offset": -2})
        self.assertEqual(eroded.getpixel((20, 12))[3], 0)
        self.assertEqual(eroded.getpixel((22, 14))[3], 255)
        softened = edit_mask(base, {"mask_blur": 2})
        self.assertTrue(0 < softened.getpixel((20, 12))[3] < 255)
        self.assertEqual(edit_mask(base, {}).tobytes(), original)
        self.assertEqual(base.tobytes(), original)

    def test_views_settings_and_export_are_local_and_match_preview(self):
        self.load_results()
        with patch("requests.sessions.Session.request", side_effect=AssertionError("Unexpected network call")):
            self.ui.blur_input.setValue(0)
            self.ui.offset_input.setValue(2)
            self.ui.invert_input.setChecked(True)
            self.wait(lambda: not self.ui._render_pending and not self.ui._render_tasks)
            expected = qt_pixels(self.ui.result_image)
            for mode in ("original", "mask", "compare", "result"):
                self.ui.view_buttons[mode].click()
                self.ui.compare_slider.setValue(65)
                for index in range(4):
                    self.ui.background_combo.setCurrentIndex(index)
                    self.assertEqual(qt_pixels(self.ui.result_image), expected)
            target = self.root / "export.png"
            with patch("core.dialog.main_dialog.QFileDialog.getSaveFileName", return_value=(str(target), "")):
                self.ui.download_current_image()
            self.wait(lambda: not self.ui._exporting)
            with Image.open(target) as output:
                self.assertEqual((output.mode, output.size), ("RGBA", (61, 45)))
                self.assertEqual(output.tobytes(), expected)
                self.assertEqual(output.getpixel((18, 10)), (13, 41, 107, 0))
                self.assertEqual(output.getpixel((0, 0)), (13, 41, 107, 255))
            self.ui.show_document(self.paths[1])
            self.wait(lambda: not self.ui._render_pending and not self.ui._render_tasks)
            self.assertEqual(self.ui.offset_input.value(), 0)
            self.ui.show_document(self.paths[0])
            self.wait(lambda: not self.ui._render_pending and not self.ui._render_tasks)
            self.assertEqual(self.ui.offset_input.value(), 2)
            self.assertTrue(self.ui.invert_input.isChecked())
            self.ui._reset_settings()
            self.wait(lambda: not self.ui._render_pending and not self.ui._render_tasks)
            self.assertEqual(qt_pixels(self.ui.result_image), self.bases[0].tobytes())

    def test_stale_render_cannot_replace_other_image(self):
        self.load_results()
        for value in range(1, 10):
            self.ui.offset_input.setValue(value)
            self.ui._start_render()
        self.ui.show_document(self.paths[1])
        self.wait(lambda: not self.ui._render_pending and not self.ui._render_tasks)
        self.assertEqual(self.ui.result_image.pixelColor(30, 20).getRgb(), (180, 71, 20, 255))
        self.assertEqual(self.ui.offset_input.value(), 0)

    def test_batch_exports_keep_existing_files_and_per_image_colors(self):
        self.load_results()
        self.ui.offset_input.setValue(1)
        self.ui._apply_all_settings()
        self.wait(lambda: not self.ui._render_pending and not self.ui._render_tasks)
        existing = self.root / "한글-a_result.png"
        existing.write_bytes(b"existing file")
        with patch("requests.sessions.Session.request", side_effect=AssertionError("Unexpected network call")), patch(
                "core.dialog.main_dialog.QFileDialog.getExistingDirectory", return_value=str(self.root)):
            self.ui.download_all_images()
            self.wait(lambda: not self.ui._exporting)
        self.assertEqual(existing.read_bytes(), b"existing file")
        for name, rgb in (("한글-a_result_2.png", (13, 41, 107)), ("b_result.png", (180, 71, 20))):
            with Image.open(self.root / name) as image:
                self.assertEqual(image.getpixel((19, 11)), rgb + (255,))

    def test_drops_work_on_all_surfaces_and_ignore_duplicates(self):
        unsupported = self.root / "not-image.txt"
        unsupported.write_text("ignored")
        folder = self.root / "folder.png"
        folder.mkdir()
        for target in (self.ui, self.ui.load_btn, self.ui.file_list_widget.viewport(), self.ui.canvas.viewport()):
            mime = QMimeData()
            mime.setUrls([QUrl.fromLocalFile(p) for p in self.paths + self.paths + [str(unsupported), str(folder)]]
                         + [QUrl("https://example.com/image.png")])
            enter = QDragEnterEvent(QPoint(5, 5), Qt.CopyAction | Qt.MoveAction, mime, Qt.LeftButton, Qt.NoModifier)
            QApplication.sendEvent(target, enter)
            self.assertTrue(enter.isAccepted())
            drop = QDropEvent(QPointF(5, 5), Qt.CopyAction | Qt.MoveAction, mime, Qt.LeftButton, Qt.NoModifier)
            QApplication.sendEvent(target, drop)
            self.assertTrue(drop.isAccepted())
            self.assertEqual(drop.dropAction(), Qt.CopyAction)
        self.wait(lambda: self.ui.file_list_widget.rowCount() == 2
                  and not self.ui.file_list_widget.thread_pool.activeThreadCount())
        self.assertTrue(all(Path(p).exists() for p in self.paths))

    def test_server_receives_only_unedited_base_parameters(self):
        session = Mock()
        session.__enter__ = Mock(return_value=session)
        session.__exit__ = Mock(return_value=False)
        uploaded, detail, downloaded = Mock(), Mock(), Mock()
        uploaded.json.return_value = {"image_token": 42}
        detail.json.return_value = {"result_images": ["http://example.com/result.png"]}
        downloaded.content = image_bytes(self.bases[0])
        session.post.return_value = uploaded
        session.get.side_effect = [detail, downloaded]
        worker = WorkerThread(self.paths[:1], "http://example.com/image/", {"mask_blur": 9, "invert_output": True})
        received = []
        worker.result.connect(received.append)
        with patch("utils.worker_thread.requests.Session", return_value=session):
            worker.run()
        self.assertEqual(session.post.call_args.kwargs["data"], {
            "mask_blur": "0", "mask_offset": "0", "invert_output": "false"})
        self.assertEqual(received[0][1]["png_bytes"], downloaded.content)
        self.assertNotIn("png_bytes", worker.results[0][1])


if __name__ == "__main__":
    unittest.main()
