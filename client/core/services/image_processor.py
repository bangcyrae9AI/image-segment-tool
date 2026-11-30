from PyQt5.QtCore import QObject, pyqtSignal
from utils.worker_thread import WorkerThread
from utils.server_config import load_api_url


class ImageProcessor(QObject):
    progress_updated = pyqtSignal(int)
    process_finished = pyqtSignal()
    error_occurred = pyqtSignal(str)
    image_processed = pyqtSignal(str, dict)
    busy_changed = pyqtSignal(bool)

    def __init__(self, main_ui):
        super().__init__(main_ui)
        self.api_url = load_api_url()
        self.worker = None

    def is_busy(self):
        return self.worker is not None

    def send_selected_images(self, files):
        if not files or self.is_busy():
            return
        self.worker = WorkerThread(files, self.api_url)
        self.worker.progress.connect(self.progress_updated)
        self.worker.result.connect(self._result)
        self.worker.error.connect(self.error_occurred)
        self.worker.finished.connect(self._finished)
        self.busy_changed.emit(True)
        self.worker.start()

    def _result(self, result):
        self.image_processed.emit(*result)

    def _finished(self):
        worker = self.worker
        self.worker = None
        if worker:
            worker.deleteLater()
        self.busy_changed.emit(False)
        self.process_finished.emit()

    def cancel_processing(self):
        if self.worker:
            self.worker.stop()
