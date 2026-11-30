
import sys

from PyQt5.QtWidgets import QApplication

from core.dialog.main_dialog import MainUI

if __name__ == '__main__':
    app = QApplication(sys.argv)
    # ui = TestDesign()
    ui = MainUI()
    if '--smoke-test' in sys.argv:
        from utils.server_config import DEFAULT_API_URL
        if ui.image_processor.api_url != DEFAULT_API_URL:
            sys.exit(2)
        ui.close()
        sys.exit(0)
    ui.show()
    app.exec()
