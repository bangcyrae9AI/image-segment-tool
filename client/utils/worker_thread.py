"""Upload unmodified images and download each base alpha matte once."""
import mimetypes
import os
import threading
import requests
from PyQt5.QtCore import QThread, pyqtSignal


class WorkerThread(QThread):
    progress = pyqtSignal(int)
    result = pyqtSignal(tuple)
    completed = pyqtSignal(list)
    error = pyqtSignal(str)

    def __init__(self, image_files, api_url, parameters=None):
        super().__init__()
        self.image_files = list(image_files)
        self.api_url = api_url.rstrip("/") + "/"
        self.parameters = {"mask_blur": 0, "mask_offset": 0, "invert_output": False}
        self.results = []
        self._stopped = threading.Event()

    def stop(self):
        self._stopped.set()
        self.requestInterruption()

    def wait_for_result(self, session, token):
        for _ in range(30):
            if self._stopped.is_set():
                return None
            response = session.get(f"{self.api_url}{token}/", timeout=(10, 30))
            response.raise_for_status()
            data = response.json()
            if data.get("result_images"):
                return data["result_images"][0]
            if self._stopped.wait(1):
                return None
        raise RuntimeError("서버에서 처리 결과를 받지 못했습니다.")

    def run(self):
        try:
            with requests.Session() as session:
                for index, path in enumerate(self.image_files):
                    if self._stopped.is_set():
                        break
                    try:
                        mime = mimetypes.guess_type(path)[0] or "application/octet-stream"
                        with open(path, "rb") as image:
                            response = session.post(
                                self.api_url, files={"image": (os.path.basename(path), image, mime)},
                                data={"mask_blur": "0", "mask_offset": "0", "invert_output": "false"},
                                timeout=(10, 300))
                        response.raise_for_status()
                        if self._stopped.is_set():
                            break
                        url = self.wait_for_result(session, response.json()["image_token"])
                        if not url:
                            break
                        download = session.get(url, timeout=(10, 60))
                        download.raise_for_status()
                        if self._stopped.is_set():
                            break
                        data = {"png_bytes": download.content,
                                "results": [{"result_images": [{"image": url}]}]}
                        # Keep batch history small; the UI caches PNG bytes on disk.
                        self.results.append((path, {"results": data["results"]}))
                        self.result.emit((path, data))
                    except Exception as exc:
                        self.error.emit(f"{os.path.basename(path)}: {exc}")
                    self.progress.emit(round((index + 1) * 100 / len(self.image_files)))
        except Exception as exc:
            self.error.emit(str(exc))
        finally:
            self.completed.emit(self.results)
