STYLESHEET = """
QMainWindow, QWidget#workspace { background: #f3f5fa; color: #182334; }
QWidget { font-family: 'Malgun Gothic', 'Segoe UI'; font-size: 10pt; color: #182334; }
QFrame#panel { background: white; border: 1px solid #dce2eb; border-radius: 12px; }
QLabel { background: transparent; }
QLabel#title { font-size: 20pt; font-weight: 700; }
QLabel#section { font-size: 12pt; font-weight: 700; }
QLabel#muted { color: #56647a; }
QLabel#badge { background: #e9efff; color: #254ab8; padding: 8px 12px; border-radius: 8px; font-weight: 700; }
QLabel#error { background: #fff0f0; color: #a82028; padding: 12px; border-radius: 8px; }
QPushButton, QToolButton { background: white; border: 1px solid #8491a5; border-radius: 6px; padding: 8px 12px; min-height: 20px; }
QPushButton:hover, QToolButton:hover { background: #edf2fc; border-color: #2f5bea; }
QPushButton:pressed, QToolButton:pressed { background: #dce6ff; }
QPushButton:checked { background: #e9efff; border-color: #2f5bea; color: #254ab8; font-weight: 700; }
QPushButton#primary { background: #2f5bea; border-color: #2f5bea; color: white; font-weight: 700; }
QPushButton#primary:hover { background: #254ab8; }
QPushButton:disabled, QToolButton:disabled, QPushButton#primary:disabled { background: #edf0f5; color: #68758a; border-color: #c6ceda; }
QPushButton:focus, QToolButton:focus, QComboBox:focus, QSpinBox:focus, QSlider:focus { border: 2px solid #2f5bea; }
QComboBox, QSpinBox { background: white; border: 1px solid #8491a5; border-radius: 6px; padding: 6px 8px; min-height: 24px; }
QComboBox:disabled, QSpinBox:disabled { background: #edf0f5; color: #68758a; }
QSlider { min-height: 24px; }
QSlider::groove:horizontal { height: 4px; background: #ccd4e2; border-radius: 2px; }
QSlider::sub-page:horizontal { background: #2f5bea; border-radius: 2px; }
QSlider::handle:horizontal { width: 16px; height: 16px; margin: -6px 0; border-radius: 8px; background: #2f5bea; }
QCheckBox { spacing: 8px; min-height: 28px; }
QCheckBox::indicator { width: 18px; height: 18px; }
QProgressBar { border: none; background: #e0e6f0; border-radius: 4px; text-align: center; min-height: 8px; }
QProgressBar::chunk { background: #2f5bea; border-radius: 4px; }
QSplitter::handle { background: transparent; width: 12px; }
QScrollArea { border: none; background: transparent; }
QToolTip { background: #182334; color: white; border: none; padding: 8px; }
"""
