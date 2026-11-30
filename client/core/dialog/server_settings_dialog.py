from PyQt5.QtWidgets import QDialog, QDialogButtonBox, QLabel, QLineEdit, QVBoxLayout
from utils.server_config import normalize_api_url


class ServerSettingsDialog(QDialog):
    def __init__(self, api_url, parent=None):
        super().__init__(parent)
        self.setWindowTitle("배경 제거 서버 설정")
        self.setMinimumWidth(540)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)
        title = QLabel("연결할 RMBG 3.0 서버 주소")
        self.address = QLineEdit(api_url)
        self.address.setAccessibleName("RMBG 3.0 서버 주소")
        self.address.setPlaceholderText("http://127.0.0.1:58889/image/")
        title.setBuddy(self.address)
        layout.addWidget(title)
        layout.addWidget(self.address)
        description = QLabel("배경 제거를 실행하면 선택한 이미지가 이 서버로 전송됩니다.\n"
                             "직접 설치한 서버 또는 관리자가 안내한 서버를 입력하세요.\n"
                             "모델과 무료 공개 서버는 설치 파일에 포함되지 않습니다.")
        description.setWordWrap(True)
        layout.addWidget(description)
        self.error = QLabel()
        self.error.setWordWrap(True)
        self.error.setStyleSheet("color: #a12622;")
        layout.addWidget(self.error)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("저장")
        buttons.button(QDialogButtonBox.Cancel).setText("취소")
        buttons.accepted.connect(self._validate)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _validate(self):
        try:
            self.api_url = normalize_api_url(self.address.text())
        except ValueError as exc:
            self.error.setText(str(exc))
            return
        self.accept()
