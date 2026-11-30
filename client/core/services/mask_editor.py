"""Local, non-destructive mask edits, always starting from the server's base mask."""
from dataclasses import dataclass, field
from pathlib import Path
import threading
from PIL import Image, ImageFilter, ImageOps
from PyQt5.QtCore import QObject, QRunnable, pyqtSignal
from PyQt5.QtGui import QImage


def default_settings():
    return {"mask_blur": 0, "mask_offset": 0, "invert_output": False}


def edit_mask(base_image, settings):
    image = base_image.convert("RGBA")
    mask = image.getchannel("A")
    blur = int(settings.get("mask_blur", 0))
    offset = int(settings.get("mask_offset", 0))
    if not 0 <= blur <= 10 or not -10 <= offset <= 10:
        raise ValueError("마스크 조정값이 허용 범위를 벗어났습니다.")
    if blur:
        mask = mask.filter(ImageFilter.GaussianBlur(blur))
    if offset:
        operation = ImageFilter.MaxFilter(3) if offset > 0 else ImageFilter.MinFilter(3)
        for _ in range(abs(offset)):
            mask = mask.filter(operation)
    if settings.get("invert_output", False):
        mask = ImageOps.invert(mask)
    image.putalpha(mask)
    return image


def to_qimage(image):
    rgba = image.convert("RGBA")
    return QImage(rgba.tobytes(), rgba.width, rgba.height, rgba.width * 4,
                  QImage.Format_RGBA8888).copy()


@dataclass
class ResultDocument:
    source_path: str
    base_path: Path
    settings: dict = field(default_factory=default_settings)


class RenderSignals(QObject):
    ready = pyqtSignal(int, str, object, object, object)
    error = pyqtSignal(int, str)
    cancelled = pyqtSignal(int)


class RenderTask(QRunnable):
    def __init__(self, revision, document):
        super().__init__()
        self.revision = revision
        self.path = document.source_path
        self.base_path = document.base_path
        self.settings = document.settings.copy()
        self.signals = RenderSignals()
        self._cancelled = threading.Event()

    def cancel(self):
        self._cancelled.set()

    def run(self):
        if self._cancelled.is_set():
            self.signals.cancelled.emit(self.revision)
            return
        try:
            with Image.open(self.base_path) as base:
                original = to_qimage(base.convert("RGB"))
                result = edit_mask(base, self.settings)
            self.signals.ready.emit(self.revision, self.path, original,
                                    to_qimage(result), to_qimage(result.getchannel("A")))
        except Exception as exc:
            self.signals.error.emit(self.revision, str(exc))


class ExportSignals(QObject):
    progress = pyqtSignal(int)
    finished = pyqtSignal(object, str)


class ExportTask(QRunnable):
    def __init__(self, jobs):
        super().__init__()
        self.jobs = [(doc.base_path, doc.settings.copy(), Path(target)) for doc, target in jobs]
        self.signals = ExportSignals()

    def run(self):
        saved = []
        error = ""
        try:
            for index, (base_path, settings, target) in enumerate(self.jobs):
                with Image.open(base_path) as base:
                    result = edit_mask(base, settings)
                result.save(target, format="PNG")
                saved.append(str(target))
                self.signals.progress.emit(round((index + 1) * 100 / len(self.jobs)))
        except Exception as exc:
            error = str(exc)
        self.signals.finished.emit(saved, error)
