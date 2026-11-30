import io
import os
import tempfile
import uuid
from pathlib import Path

from PIL import Image
from PyQt5.QtCore import Qt, QEvent, QTimer, QThreadPool
from PyQt5.QtGui import QImage, QImageReader, QKeySequence
from PyQt5.QtWidgets import (
    QAction, QButtonGroup, QCheckBox, QComboBox, QFileDialog, QFrame, QHBoxLayout,
    QLabel, QMainWindow, QMessageBox, QProgressBar, QPushButton, QScrollArea,
    QSlider, QSpinBox, QSplitter, QVBoxLayout, QWidget,
)

from core.services.file_operations import FileOperations
from core.dialog.server_settings_dialog import ServerSettingsDialog
from utils.server_config import save_api_url
from core.services.image_processor import ImageProcessor
from core.services.mask_editor import ResultDocument, RenderTask, ExportTask, default_settings
from core.theme import STYLESHEET
from core.widget.file_list_widget import FileListWidget
from core.widget.preview_canvas import PreviewCanvas, comparison_image


def key(path):
    return os.path.normcase(os.path.abspath(path))


def label(text, role=None, wrap=False):
    widget = QLabel(text)
    if role:
        widget.setObjectName(role)
    widget.setWordWrap(wrap)
    return widget


class MainUI(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Image Segment Tool 3.0 — 마스크 스튜디오")
        self.resize(1400, 880)
        self.setMinimumSize(1120, 720)
        self.setAcceptDrops(True)
        self.setStyleSheet(STYLESHEET)
        self.documents = {}
        self.current_path = None
        self.original_image = QImage()
        self.result_image = QImage()
        self.mask_image = QImage()
        self._cache = tempfile.TemporaryDirectory(prefix="ImageSegmentTool3-")
        self._render_revision = 0
        self._render_tasks = {}
        self._render_pending = False
        self._loading_controls = False
        self._exporting = False
        self._pending_close = False
        self.render_pool = QThreadPool(self)
        self.render_pool.setMaxThreadCount(2)
        self.render_timer = QTimer(self)
        self.render_timer.setSingleShot(True)
        self.render_timer.setInterval(120)
        self.render_timer.timeout.connect(self._start_render)

        workspace = QWidget()
        workspace.setObjectName("workspace")
        self.setCentralWidget(workspace)
        layout = QVBoxLayout(workspace)
        layout.setContentsMargins(24, 20, 24, 16)
        layout.setSpacing(16)
        header = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(4)
        titles.addWidget(label("배경 제거 스튜디오", "title"))
        titles.addWidget(label("불러오기부터 마스크 조정, 투명 PNG 저장까지", "muted"))
        header.addLayout(titles)
        header.addStretch()
        self.server_button = QPushButton("서버 설정")
        self.server_button.clicked.connect(self._configure_server)
        header.addWidget(self.server_button)
        header.addWidget(label("RMBG 3.0", "badge"))
        layout.addLayout(header)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(12)
        splitter.setChildrenCollapsible(False)
        splitter.addWidget(self._build_inputs())
        splitter.addWidget(self._build_preview())
        splitter.addWidget(self._build_editor())
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([260, 760, 300])
        layout.addWidget(splitter, 1)
        self.error_label = label("", "error", True)
        self.error_label.setTextFormat(Qt.PlainText)
        self.error_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.error_label.hide()
        layout.addWidget(self.error_label)
        footer = QHBoxLayout()
        self.status_label = label("이미지를 불러오거나 창에 끌어 놓으세요.", "muted")
        self.status_label.setTextFormat(Qt.PlainText)
        footer.addWidget(self.status_label, 1)
        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedWidth(160)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.hide()
        footer.addWidget(self.progress_bar)
        layout.addLayout(footer)

        self.file_ops = FileOperations(self, None)
        self.file_ops.widget_file_list = self.file_list_widget
        self.image_processor = ImageProcessor(self)
        self.server_button.setToolTip(self.image_processor.api_url)
        self.load_btn.clicked.connect(self.file_ops.load_files)
        self.clear_btn.clicked.connect(self._clear_inputs)
        self.process_btn.clicked.connect(self.process_selected_images)
        self.cancel_btn.clicked.connect(self._cancel)
        self.file_list_widget.image_added.connect(self._image_added)
        self.file_list_widget.list_changed.connect(self._inputs_changed)
        self.file_list_widget.file_clicked.connect(lambda path, mode: self.show_document(path))
        self.file_list_widget.files_selected.connect(self._selection_changed)
        self.image_processor.image_processed.connect(self.handle_processed_image)
        self.image_processor.error_occurred.connect(self.handle_error)
        self.image_processor.progress_updated.connect(self._processing_progress)
        self.image_processor.busy_changed.connect(self._busy_changed)
        self.image_processor.process_finished.connect(self._processing_finished)

        for shortcut, callback in (("Ctrl+O", self.file_ops.load_files),
                                   ("Ctrl+S", self.download_current_image)):
            action = QAction(self)
            action.setShortcut(QKeySequence(shortcut))
            action.triggered.connect(callback)
            self.addAction(action)
        self._drop_targets = (workspace, self.load_btn, self.file_list_widget.viewport(), self.canvas.viewport())
        for target in self._drop_targets:
            target.setAcceptDrops(True)
            target.installEventFilter(self)
        self._update_actions()

    def _panel(self):
        panel = QFrame()
        panel.setObjectName("panel")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(16, 20, 16, 20)
        layout.setSpacing(12)
        return panel, layout

    def _build_inputs(self):
        panel, layout = self._panel()
        panel.setMinimumWidth(224)
        panel.setMaximumWidth(360)
        heading = QHBoxLayout()
        heading.addWidget(label("입력 이미지", "section"))
        heading.addStretch()
        self.count_label = label("0개", "muted")
        heading.addWidget(self.count_label)
        layout.addLayout(heading)
        self.load_btn = QPushButton("＋  파일 불러오기")
        self.load_btn.setToolTip("이미지를 선택하거나 창에 끌어 놓으세요. Ctrl+O")
        layout.addWidget(self.load_btn)
        layout.addWidget(label("여러 이미지를 끌어 놓으세요.\nJPG · JPEG · PNG · BMP", "muted", True))
        self.file_list_widget = FileListWidget()
        self.file_list_widget.setAccessibleName("입력 이미지 목록. 체크한 이미지를 처리합니다.")
        self.file_list_widget.setStyleSheet("""
            QTableWidget { background: white; border: none; selection-background-color: #e9efff; }
            QHeaderView::section { background: #f3f5fa; border: none; padding: 8px; color: #56647a; }
            QTableWidget::item { border-bottom: 1px solid #e2e7f0; }
        """)
        self.file_list_widget.verticalHeader().setDefaultSectionSize(80)
        layout.addWidget(self.file_list_widget.get_container(), 1)
        self.process_btn = QPushButton("선택 이미지 배경 제거")
        self.process_btn.setObjectName("primary")
        layout.addWidget(self.process_btn)
        self.cancel_btn = QPushButton("처리 취소")
        self.cancel_btn.hide()
        layout.addWidget(self.cancel_btn)
        self.clear_btn = QPushButton("목록 비우기")
        layout.addWidget(self.clear_btn)
        return panel

    def _build_preview(self):
        panel, layout = self._panel()
        panel.setMinimumWidth(420)
        self.file_label = label("미리보기", "section")
        self.file_label.setTextFormat(Qt.PlainText)
        layout.addWidget(self.file_label)
        tools = QHBoxLayout()
        tools.setSpacing(4)
        self.view_group = QButtonGroup(self)
        self.view_buttons = {}
        for mode, text in (("original", "원본"), ("result", "결과"), ("mask", "마스크"), ("compare", "비교")):
            button = QPushButton(text)
            button.setCheckable(True)
            self.view_group.addButton(button)
            self.view_buttons[mode] = button
            button.clicked.connect(self._refresh_view)
            tools.addWidget(button)
        self.view_buttons["original"].setChecked(True)
        tools.addStretch()
        layout.addLayout(tools)
        self.canvas = PreviewCanvas()
        layout.addWidget(self.canvas, 1)
        comparison = QHBoxLayout()
        comparison.addWidget(label("원본 ←", "muted"))
        self.compare_slider = QSlider(Qt.Horizontal)
        self.compare_slider.setRange(1, 99)
        self.compare_slider.setValue(50)
        self.compare_slider.setAccessibleName("원본과 결과의 비교 경계 위치")
        self.compare_slider.valueChanged.connect(self._refresh_view)
        comparison.addWidget(self.compare_slider, 1)
        comparison.addWidget(label("→ 결과", "muted"))
        self.compare_row = QWidget()
        self.compare_row.setLayout(comparison)
        self.compare_row.hide()
        layout.addWidget(self.compare_row)
        controls = QHBoxLayout()
        self.background_combo = QComboBox()
        for text, value in (("투명 격자", "checker"), ("흰색 배경", "white"),
                            ("검은색 배경", "black"), ("회색 배경", "gray")):
            self.background_combo.addItem(text, value)
        self.background_combo.setAccessibleName("미리보기 배경")
        self.background_combo.setToolTip("확인용 배경입니다. 저장하는 PNG에는 포함되지 않습니다.")
        self.background_combo.currentIndexChanged.connect(
            lambda: self.canvas.set_background(self.background_combo.currentData()))
        controls.addWidget(self.background_combo)
        controls.addStretch()
        fit = QPushButton("화면 맞춤")
        fit.clicked.connect(self.canvas.fit_image)
        controls.addWidget(fit)
        actual = QPushButton("100%")
        actual.clicked.connect(self.canvas.actual_size)
        controls.addWidget(actual)
        self.zoom_label = label("—", "muted")
        self.zoom_label.setMinimumWidth(44)
        self.canvas.zoom_changed.connect(lambda value: self.zoom_label.setText(f"{value}%"))
        controls.addWidget(self.zoom_label)
        layout.addLayout(controls)
        navigation = QHBoxLayout()
        self.prev_btn = QPushButton("이전")
        self.next_btn = QPushButton("다음")
        self.prev_btn.clicked.connect(lambda: self._navigate(-1))
        self.next_btn.clicked.connect(lambda: self._navigate(1))
        self.page_label = label("0 / 0", "muted")
        navigation.addWidget(self.prev_btn)
        navigation.addStretch()
        navigation.addWidget(self.page_label)
        navigation.addStretch()
        navigation.addWidget(self.next_btn)
        layout.addLayout(navigation)
        return panel

    def _build_editor(self):
        panel, layout = self._panel()
        panel.setMinimumWidth(264)
        panel.setMaximumWidth(340)
        layout.addWidget(label("마스크 조정", "section"))
        layout.addWidget(label("결과를 보며 경계를 다듬으세요.\n조정할 때 다시 전송하지 않습니다.", "muted", True))
        self.adjust_panel = QWidget()
        fields = QVBoxLayout(self.adjust_panel)
        fields.setContentsMargins(0, 12, 0, 0)
        fields.setSpacing(16)
        self.blur_slider, self.blur_input = self._mask_field(fields, "경계 부드럽게", 0, 10,
            "값을 높이면 경계가 부드러워집니다.")
        self.offset_slider, self.offset_input = self._mask_field(fields, "영역 확대 · 축소", -10, 10,
            "＋는 영역 확대, −는 영역 축소입니다.")
        self.invert_input = QCheckBox("마스크 반전")
        self.invert_input.setToolTip("남길 부분과 지울 부분을 서로 바꿉니다.")
        self.invert_input.toggled.connect(self._settings_changed)
        fields.addWidget(self.invert_input)
        self.reset_btn = QPushButton("기본 마스크로 초기화")
        self.reset_btn.clicked.connect(self._reset_settings)
        fields.addWidget(self.reset_btn)
        self.apply_all_btn = QPushButton("현재 설정을 전체 결과에 적용")
        self.apply_all_btn.clicked.connect(self._apply_all_settings)
        fields.addWidget(self.apply_all_btn)
        layout.addWidget(self.adjust_panel)
        self.render_label = label("배경 제거 후 조정할 수 있습니다.", "muted", True)
        layout.addWidget(self.render_label)
        layout.addStretch()
        self.dimensions_label = label("원본 해상도로 저장", "muted")
        layout.addWidget(self.dimensions_label)
        self.download_current_btn = QPushButton("현재 결과 PNG 저장")
        self.download_current_btn.setObjectName("primary")
        self.download_current_btn.clicked.connect(self.download_current_image)
        self.download_all_btn = QPushButton("전체 결과 PNG 저장")
        self.download_all_btn.clicked.connect(self.download_all_images)
        layout.addWidget(self.download_current_btn)
        layout.addWidget(self.download_all_btn)
        layout.addWidget(label("배경색은 확인용입니다.\nPNG는 투명 배경으로 저장됩니다.", "muted", True))
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(panel)
        scroll.setMinimumWidth(280)
        scroll.setMaximumWidth(356)
        return scroll

    def _mask_field(self, parent_layout, text, minimum, maximum, hint):
        group = QVBoxLayout()
        group.setSpacing(8)
        row = QHBoxLayout()
        title = label(text)
        spin = QSpinBox()
        spin.setRange(minimum, maximum)
        spin.setSuffix(" px")
        spin.setFixedWidth(84)
        spin.setAccessibleName(text)
        title.setBuddy(spin)
        row.addWidget(title)
        row.addStretch()
        row.addWidget(spin)
        group.addLayout(row)
        slider = QSlider(Qt.Horizontal)
        slider.setRange(minimum, maximum)
        slider.setAccessibleName(text + " 슬라이더")
        slider.valueChanged.connect(spin.setValue)
        spin.valueChanged.connect(slider.setValue)
        spin.valueChanged.connect(self._settings_changed)
        group.addWidget(slider)
        group.addWidget(label(hint, "muted", True))
        parent_layout.addLayout(group)
        return slider, spin

    def _paths(self):
        return [self.file_list_widget.cellWidget(row, 0).property("file_path")
                for row in range(self.file_list_widget.rowCount())
                if self.file_list_widget.cellWidget(row, 0)]

    def _document(self):
        return self.documents.get(key(self.current_path)) if self.current_path else None

    def _image_added(self, path):
        if self.current_path is None:
            self.show_document(path)
        self._inputs_changed()

    def _inputs_changed(self):
        paths = self._paths()
        live = {key(path) for path in paths}
        self.documents = {name: doc for name, doc in self.documents.items() if name in live}
        if self.current_path and key(self.current_path) not in live:
            self.current_path = None
            if paths:
                self.show_document(paths[0])
            else:
                self.render_timer.stop()
                self._render_revision += 1
                self.original_image = self.result_image = self.mask_image = QImage()
                self.canvas.clear_image()
                self.file_label.setText("미리보기")
                self.view_buttons["original"].setChecked(True)
                self.compare_row.hide()
                self._load_settings(default_settings())
                self._render_pending = False
                self.render_label.setText("배경 제거 후 조정할 수 있습니다.")
                self.dimensions_label.setText("원본 해상도로 저장")
        self.count_label.setText(f"{len(paths)}개")
        self._update_actions()

    def _selection_changed(self, paths):
        if paths and (not self.current_path or key(self.current_path) not in {key(p) for p in paths}):
            self.show_document(paths[-1])
        self._update_actions()

    def show_document(self, path):
        if self._exporting:
            return
        self.current_path = path
        self._render_revision += 1
        self.render_timer.stop()
        self._render_pending = False
        self.file_label.setText(self.fontMetrics().elidedText(os.path.basename(path), Qt.ElideMiddle, 500))
        self.file_label.setToolTip(path)
        self.result_image = self.mask_image = QImage()
        reader = QImageReader(path)
        reader.setAutoTransform(True)
        self.original_image = reader.read()
        self._load_settings(self._document().settings if self._document() else default_settings())
        self.view_buttons["result" if self._document() else "original"].setChecked(True)
        self.canvas.fit_mode = True
        self._refresh_view()
        if self._document():
            self._schedule_render()
        else:
            self.render_label.setText("처리할 이미지를 체크하고 배경 제거를 실행하세요.")
            self.dimensions_label.setText("원본 해상도로 저장")
        self._update_actions()

    def _navigate(self, direction):
        paths = self._paths()
        if self.current_path in paths:
            position = paths.index(self.current_path) + direction
            if 0 <= position < len(paths):
                self.show_document(paths[position])

    def process_selected_images(self):
        files = self.file_ops.get_selected_files()
        if not files or self.image_processor.is_busy() or self._exporting:
            return
        self.error_label.hide()
        self.image_processor.send_selected_images(files)

    def _configure_server(self):
        if self.image_processor.is_busy():
            return
        dialog = ServerSettingsDialog(self.image_processor.api_url, self)
        if dialog.exec_() == dialog.Accepted:
            try:
                self.image_processor.api_url = save_api_url(dialog.api_url)
                self.server_button.setToolTip(self.image_processor.api_url)
                self.status_label.setText("서버 주소를 저장했습니다. 배경 제거 시 이 서버로 전송합니다.")
            except OSError as exc:
                self.handle_error(f"서버 주소를 저장하지 못했습니다: {exc}")

    def handle_processed_image(self, path, data):
        try:
            content = data["png_bytes"]
            with Image.open(io.BytesIO(content)) as image:
                if image.mode != "RGBA":
                    raise ValueError("투명 마스크가 포함된 PNG 결과가 아닙니다.")
                image.load()
            target = Path(self._cache.name) / (uuid.uuid4().hex + ".png")
            target.write_bytes(content)
            self.documents[key(path)] = ResultDocument(path, target)
            self.file_list_widget.set_result_status(path, "완료")
            if self.current_path is None or key(path) == key(self.current_path) or len(self.documents) == 1:
                self.show_document(path)
            self._update_actions()
        except Exception as exc:
            self.handle_error(f"결과 이미지를 읽지 못했습니다: {exc}")

    def _busy_changed(self, busy):
        self.server_button.setEnabled(not busy)
        self.cancel_btn.setVisible(busy)
        self.cancel_btn.setEnabled(busy)
        self.progress_bar.setVisible(busy or self._exporting)
        if busy:
            self.progress_bar.setRange(0, 0)
            self.status_label.setText("배경 제거 중입니다. 첫 이미지는 준비 시간이 더 걸릴 수 있습니다.")
        self._update_actions()

    def _processing_progress(self, value):
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(value)
        self.status_label.setText(f"배경 제거 {value}% · 완료된 결과를 선택해 조정할 수 있습니다.")

    def _processing_finished(self):
        self.status_label.setText(f"결과 {len(self.documents)}개 준비됨 · 마스크를 조정하고 PNG로 저장하세요.")
        self._update_actions()
        self._maybe_close()

    def _cancel(self):
        self.image_processor.cancel_processing()
        self.cancel_btn.setEnabled(False)
        self.status_label.setText("취소 요청됨 · 현재 서버 요청이 끝나면 다음 이미지부터 중단합니다.")

    def handle_error(self, message):
        self.error_label.setText("확인이 필요합니다  ·  " + message)
        self.error_label.show()

    def _settings(self):
        return {"mask_blur": self.blur_input.value(), "mask_offset": self.offset_input.value(),
                "invert_output": self.invert_input.isChecked()}

    def _load_settings(self, settings):
        self._loading_controls = True
        self.blur_input.setValue(settings["mask_blur"])
        self.offset_input.setValue(settings["mask_offset"])
        self.invert_input.setChecked(settings["invert_output"])
        self._loading_controls = False

    def _settings_changed(self, *args):
        if self._loading_controls or not self._document():
            return
        self._document().settings = self._settings()
        self._schedule_render()

    def _reset_settings(self):
        self._load_settings(default_settings())
        self._settings_changed()

    def _apply_all_settings(self):
        for document in self.documents.values():
            document.settings = self._settings().copy()
        self._schedule_render()
        self.status_label.setText(f"결과 {len(self.documents)}개에 현재 마스크 설정을 적용했습니다.")

    def _schedule_render(self):
        for task in self._render_tasks.values():
            task.cancel()
        self._render_revision += 1
        self._render_pending = True
        self.render_label.setText("마스크 미리보기 갱신 중…")
        self.render_timer.start()
        self._update_actions()

    def _start_render(self):
        document = self._document()
        if not document:
            return
        task = RenderTask(self._render_revision, document)
        self._render_tasks[self._render_revision] = task
        task.signals.ready.connect(self._render_ready)
        task.signals.error.connect(self._render_error)
        task.signals.cancelled.connect(self._render_cancelled)
        self.render_pool.start(task)

    def _render_ready(self, revision, path, original, result, mask):
        self._render_tasks.pop(revision, None)
        if revision == self._render_revision and self.current_path and key(path) == key(self.current_path):
            self.original_image, self.result_image, self.mask_image = original, result, mask
            self._render_pending = False
            self.render_label.setText("현재 이미지에 적용됨 · 모델 재실행 없음")
            self.dimensions_label.setText(f"{result.width():,} × {result.height():,} px · 투명 PNG")
            self._refresh_view()
            self._update_actions()
        self._maybe_close()

    def _render_error(self, revision, message):
        self._render_tasks.pop(revision, None)
        if revision == self._render_revision:
            self._render_pending = False
            self.handle_error(message)
            self._update_actions()
        self._maybe_close()

    def _render_cancelled(self, revision):
        self._render_tasks.pop(revision, None)
        self._maybe_close()

    def _refresh_view(self, *args):
        mode = next(name for name, button in self.view_buttons.items() if button.isChecked())
        self.compare_row.setVisible(mode == "compare" and not self.result_image.isNull())
        if mode == "compare" and not self.result_image.isNull():
            image = comparison_image(self.original_image, self.result_image, self.compare_slider.value())
        else:
            image = {"original": self.original_image, "result": self.result_image,
                     "mask": self.mask_image, "compare": self.original_image}[mode]
        if image.isNull() and not self.original_image.isNull():
            image = self.original_image
        if image.isNull():
            self.canvas.clear_image()
        else:
            self.canvas.set_image(image)

    def _update_actions(self):
        if not hasattr(self, 'image_processor'):
            return
        paths = self._paths()
        selected = len(self.file_ops.get_selected_files())
        busy = self.image_processor.is_busy()
        self.process_btn.setText(f"선택 {selected}개 배경 제거" if selected else "선택 이미지 배경 제거")
        self.process_btn.setEnabled(selected > 0 and not busy and not self._exporting)
        self.clear_btn.setEnabled(bool(paths) and not busy and not self._exporting
                                  and not self.file_list_widget.thread_pool.activeThreadCount())
        self.adjust_panel.setEnabled(self._document() is not None and not self._exporting)
        self.download_current_btn.setEnabled(self._document() is not None and not self._render_pending and not self.result_image.isNull() and not self._exporting)
        self.download_all_btn.setEnabled(bool(self.documents) and not busy and not self._exporting)
        for name, button in self.view_buttons.items():
            button.setEnabled(name == "original" or self._document() is not None)
        index = paths.index(self.current_path) if self.current_path in paths else -1
        self.page_label.setText(f"{index + 1} / {len(paths)}")
        self.prev_btn.setEnabled(index > 0 and not self._exporting)
        self.next_btn.setEnabled(0 <= index < len(paths) - 1 and not self._exporting)

    def download_current_image(self):
        document = self._document()
        if not document or self._render_pending or self._exporting:
            return
        suggested = str(Path.home() / "Downloads" / (Path(document.source_path).stem + "_result.png"))
        filename, _ = QFileDialog.getSaveFileName(self, "현재 결과 PNG 저장", suggested, "투명 PNG (*.png)")
        if not filename:
            return
        target = Path(filename if filename.lower().endswith(".png") else filename + ".png")
        if key(str(target)) in {key(path) for path in self._paths()}:
            self.handle_error("원본 이미지를 덮어쓸 수 없습니다. 다른 파일명으로 저장하세요.")
            return
        if str(target) != filename and target.exists():
            if QMessageBox.question(self, "파일 덮어쓰기", f"{target.name} 파일을 덮어쓸까요?") != QMessageBox.Yes:
                return
        self._export([(document, target)])

    def download_all_images(self):
        if not self.documents or self._exporting or self.image_processor.is_busy():
            return
        directory = QFileDialog.getExistingDirectory(self, "전체 결과를 저장할 폴더 선택", str(Path.home() / "Downloads"))
        if not directory:
            return
        jobs, used = [], set()
        for document in self.documents.values():
            stem = Path(document.source_path).stem + "_result"
            target = Path(directory) / (stem + ".png")
            suffix = 2
            while target.exists() or key(str(target)) in used:
                target = Path(directory) / f"{stem}_{suffix}.png"
                suffix += 1
            used.add(key(str(target)))
            jobs.append((document, target))
        self._export(jobs)

    def _export(self, jobs):
        self._exporting = True
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.show()
        self.status_label.setText("현재 마스크 설정으로 PNG를 저장하고 있습니다…")
        self._export_task = ExportTask(jobs)
        self._export_task.signals.progress.connect(self.progress_bar.setValue)
        self._export_task.signals.finished.connect(self._export_finished)
        self.render_pool.start(self._export_task)
        self._update_actions()

    def _export_finished(self, paths, error):
        self._exporting = False
        self.progress_bar.setVisible(self.image_processor.is_busy())
        self.status_label.setText(f"투명 PNG {len(paths)}개 저장 완료")
        if error:
            self.handle_error(f"일부 이미지를 저장하지 못했습니다: {error}")
        self._update_actions()
        self._maybe_close()

    def _clear_inputs(self):
        if QMessageBox.question(self, "목록 비우기", "입력 목록과 저장하지 않은 조정 결과를 비울까요?\n원본 파일은 유지됩니다.") != QMessageBox.Yes:
            return
        self.file_list_widget.clear()
        self._inputs_changed()

    def dropped_image_paths(self, mime_data):
        paths, seen = [], set()
        for url in mime_data.urls() if mime_data.hasUrls() else []:
            if url.isLocalFile():
                path = url.toLocalFile()
                if key(path) not in seen and os.path.isfile(path) and self.file_list_widget.is_allowed_format(path):
                    paths.append(path)
                    seen.add(key(path))
        return paths

    def eventFilter(self, watched, event):
        if watched in getattr(self, '_drop_targets', ()):
            if event.type() in (QEvent.DragEnter, QEvent.DragMove):
                self.dragEnterEvent(event)
                return True
            if event.type() == QEvent.Drop:
                self.dropEvent(event)
                return True
        return super().eventFilter(watched, event)

    def dragEnterEvent(self, event):
        if self.dropped_image_paths(event.mimeData()):
            event.setDropAction(Qt.CopyAction)
            event.accept()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        self.dragEnterEvent(event)

    def dropEvent(self, event):
        paths = self.dropped_image_paths(event.mimeData())
        if paths:
            self.file_ops.load_dropped_files(paths)
            event.setDropAction(Qt.CopyAction)
            event.accept()
        else:
            event.ignore()

    def _maybe_close(self):
        if self._pending_close:
            QTimer.singleShot(0, self.close)

    def closeEvent(self, event):
        self.render_timer.stop()
        if self.image_processor.is_busy() or self._exporting or self._render_tasks or self.file_list_widget.thread_pool.activeThreadCount():
            self._pending_close = True
            if self.image_processor.is_busy():
                self._cancel()
            self.status_label.setText("현재 작업을 마친 뒤 창을 닫습니다…")
            QTimer.singleShot(200, self._maybe_close)
            event.ignore()
            return
        self._cache.cleanup()
        event.accept()
