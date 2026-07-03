import sys
import json
import os
import ctypes
from PyQt5.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, 
                             QLabel, QSlider, QPushButton, QColorDialog, 
                             QRadioButton, QButtonGroup, QCheckBox, QComboBox, QLineEdit)
from PyQt5.QtCore import Qt, pyqtSignal, QObject
from PyQt5.QtGui import QPainter, QColor, QPen, QBrush
from pynput import keyboard

# 설정 파일 경로
CONFIG_FILE = "overlay_config.json"

# 기본 설정값
DEFAULT_CONFIG = {
    "mode": "crosshair",
    "thickness": 2,
    "spacing": 50,
    "opacity": 80,
    "color": "#ffffff",
    "is_visible": True,
    "monitor_index": 0,
    "hotkeys": ["shift", "="]
}

class HotkeySignals(QObject):
    toggle_overlay = pyqtSignal()

class OverlayWindow(QWidget):
    def __init__(self, config):
        super().__init__()
        self.config = config
        self.initUI()
        self.set_clickthrough()

    def initUI(self):
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.update_monitor(self.config["monitor_index"])

    def update_monitor(self, monitor_index):
        screens = QApplication.screens()
        if monitor_index < len(screens):
            screen = screens[monitor_index]
            self.setGeometry(screen.geometry())
            if self.config["is_visible"]:
                self.show()
            else:
                self.hide()
        else:
            self.showFullScreen()

    def set_clickthrough(self):
        hwnd = int(self.winId())
        user32 = ctypes.windll.user32
        GWL_EXSTYLE = -20
        WS_EX_LAYERED = 0x00080000
        WS_EX_TRANSPARENT = 0x00000020
        style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style | WS_EX_LAYERED | WS_EX_TRANSPARENT)

    def update_settings(self, new_config):
        self.config = new_config
        self.update_monitor(self.config["monitor_index"])
        self.update()

    def paintEvent(self, event):
        if not self.config["is_visible"]:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        color = QColor(self.config["color"])
        color.setAlphaF(self.config["opacity"] / 100.0)
        thickness = self.config["thickness"]

        if self.config["mode"] == "crosshair":
            pen = QPen(color, thickness)
            painter.setPen(pen)
            w, h = self.width(), self.height()
            cx, cy = w // 2, h // 2
            line_length = 20
            painter.drawLine(cx - line_length, cy, cx + line_length, cy)
            painter.drawLine(cx, cy - line_length, cx, cy + line_length)

        elif self.config["mode"] == "grid":
            painter.setPen(Qt.NoPen)
            painter.setBrush(QBrush(color))
            spacing = self.config["spacing"]
            w, h = self.width(), self.height()
            for x in range(0, w, spacing):
                for y in range(0, h, spacing):
                    painter.drawEllipse(x - thickness//2, y - thickness//2, thickness, thickness)
        painter.end()


class ControlPanel(QWidget):
    settings_changed = pyqtSignal(dict)

    def __init__(self):
        super().__init__()
        self.config = self.load_config()
        self.hotkey_signals = HotkeySignals()
        self.pressed_keys = set()
        self.listener = None
        
        self.initUI()
        self.start_hotkey_listener()

    def load_config(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                pass
        return DEFAULT_CONFIG.copy()

    def save_config(self):
        try:
            with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=4)
        except:
            pass

    def initUI(self):
        self.setWindowTitle("멀미 방지 오버레이 설정")
        self.setFixedSize(380, 520)
        self.setWindowFlags(Qt.WindowStaysOnTopHint)

        layout = QVBoxLayout()

        layout.addWidget(QLabel("<b>디스플레이 모니터 선택</b>"))
        self.combo_monitor = QComboBox()
        screens = QApplication.screens()
        for i, screen in enumerate(screens):
            self.combo_monitor.addItem(f"모니터 {i+1} ({screen.size().width()}x{screen.size().height()})")
        
        if self.config["monitor_index"] < len(screens):
            self.combo_monitor.setCurrentIndex(self.config["monitor_index"])
        else:
            self.config["monitor_index"] = 0
            self.combo_monitor.setCurrentIndex(0)
            
        self.combo_monitor.currentIndexChanged.connect(self.on_change)
        layout.addWidget(self.combo_monitor)

        mode_layout = QHBoxLayout()
        self.mode_group = QButtonGroup(self)
        self.radio_crosshair = QRadioButton("중앙 조준선")
        self.radio_grid = QRadioButton("격자무늬 점")
        self.mode_group.addButton(self.radio_crosshair)
        self.mode_group.addButton(self.radio_grid)
        
        if self.config["mode"] == "crosshair":
            self.radio_crosshair.setChecked(True)
        else:
            self.radio_grid.setChecked(True)

        self.radio_crosshair.toggled.connect(self.on_change)
        self.radio_grid.toggled.connect(self.on_change)
        mode_layout.addWidget(self.radio_crosshair)
        mode_layout.addWidget(self.radio_grid)
        layout.addWidget(QLabel("<b>표시 모드</b>"))
        layout.addLayout(mode_layout)

        layout.addWidget(QLabel("<b>굵기</b>"))
        self.slider_thickness = QSlider(Qt.Horizontal)
        self.slider_thickness.setRange(1, 10)
        self.slider_thickness.setValue(self.config["thickness"])
        self.slider_thickness.valueChanged.connect(self.on_change)
        layout.addWidget(self.slider_thickness)

        layout.addWidget(QLabel("<b>격자 간격 (격자 모드용)</b>"))
        self.slider_spacing = QSlider(Qt.Horizontal)
        self.slider_spacing.setRange(20, 200)
        self.slider_spacing.setValue(self.config["spacing"])
        self.slider_spacing.valueChanged.connect(self.on_change)
        layout.addWidget(self.slider_spacing)

        layout.addWidget(QLabel("<b>불투명도 (%)</b>"))
        self.slider_opacity = QSlider(Qt.Horizontal)
        self.slider_opacity.setRange(0, 100)
        self.slider_opacity.setValue(self.config["opacity"])
        self.slider_opacity.valueChanged.connect(self.on_change)
        layout.addWidget(self.slider_opacity)

        layout.addWidget(QLabel("<b>색상</b>"))
        self.btn_color = QPushButton("색상 변경")
        self.btn_color.setStyleSheet(f"background-color: {self.config['color']};")
        self.btn_color.clicked.connect(self.pick_color)
        layout.addWidget(self.btn_color)

        layout.addWidget(QLabel("<b>전역 단축키 지정 (최대 2개 조합 가능)</b>"))
        hotkey_layout = QHBoxLayout()
        self.txt_hotkey = QLineEdit()
        self.txt_hotkey.setReadOnly(True)
        self.txt_hotkey.setText(" + ".join(self.config["hotkeys"]).upper())
        
        self.btn_record_hotkey = QPushButton("단축키 변경")
        self.btn_record_hotkey.setCheckable(True)
        self.btn_record_hotkey.clicked.connect(self.toggle_record_mode)
        
        hotkey_layout.addWidget(self.txt_hotkey)
        hotkey_layout.addWidget(self.btn_record_hotkey)
        layout.addLayout(hotkey_layout)

        self.chk_visible = QCheckBox("오버레이 표시 활성화")
        self.chk_visible.setChecked(self.config["is_visible"])
        self.chk_visible.stateChanged.connect(self.on_change)
        layout.addWidget(self.chk_visible)

        self.setLayout(layout)

    def pick_color(self):
        color = QColorDialog.getColor(QColor(self.config["color"]), self, "색상 선택")
        if color.isValid():
            self.config["color"] = color.name()
            text_color = "black" if color.lightness() > 128 else "white"
            self.btn_color.setStyleSheet(f"background-color: {color.name()}; color: {text_color};")
            self.on_change()

    def toggle_record_mode(self):
        if self.btn_record_hotkey.isChecked():
            self.btn_record_hotkey.setText("누르는 중...")
            self.txt_hotkey.setText("원하는 키를 입력하세요")
            if self.listener:
                self.listener.stop()
            self.temp_keys = []
            self.record_listener = keyboard.Listener(on_press=self.on_record_press)
            self.record_listener.start()
        else:
            self.finish_recording()

    def on_record_press(self, key):
        try:
            key_name = key.char if hasattr(key, 'char') and key.char else key.name
        except:
            return
        if key_name not in self.temp_keys:
            self.temp_keys.append(key_name.lower())
        if len(self.temp_keys) >= 2:
            self.finish_recording()

    def finish_recording(self):
        if hasattr(self, 'record_listener') and self.record_listener.running:
            self.record_listener.stop()
        if self.temp_keys:
            self.config["hotkeys"] = self.temp_keys
            self.txt_hotkey.setText(" + ".join(self.config["hotkeys"]).upper())
        self.btn_record_hotkey.setChecked(False)
        self.btn_record_hotkey.setText("단축키 변경")
        self.save_config()
        self.start_hotkey_listener()

    def on_change(self):
        self.config["monitor_index"] = self.combo_monitor.currentIndex()
        self.config["mode"] = "crosshair" if self.radio_crosshair.isChecked() else "grid"
        self.config["thickness"] = self.slider_thickness.value()
        self.config["spacing"] = self.slider_spacing.value()
        self.config["opacity"] = self.slider_opacity.value()
        self.config["is_visible"] = self.chk_visible.isChecked()
        self.save_config()
        self.settings_changed.emit(self.config)

    def start_hotkey_listener(self):
        if self.listener:
            self.listener.stop()
        self.hotkey_signals.toggle_overlay.connect(self.toggle_visibility)
        self.listener = keyboard.Listener(on_press=self.on_global_press, on_release=self.on_global_release)
        self.listener.start()

    def on_global_press(self, key):
        try:
            key_name = key.char if hasattr(key, 'char') and key.char else key.name
        except:
            return
        if key_name:
            self.pressed_keys.add(key_name.lower())
            target_keys = set(self.config["hotkeys"])
            if target_keys.issubset(self.pressed_keys):
                self.hotkey_signals.toggle_overlay.emit()

    def on_global_release(self, key):
        try:
            key_name = key.char if hasattr(key, 'char') and key.char else key.name
        except:
            return
        if key_name and key_name.lower() in self.pressed_keys:
            self.pressed_keys.remove(key_name.lower())

    def toggle_visibility(self):
        self.pressed_keys.clear()
        self.chk_visible.setChecked(not self.chk_visible.isChecked())


if __name__ == '__main__':
    app = QApplication(sys.argv)
    control_panel = ControlPanel()
    overlay = OverlayWindow(control_panel.config)
    control_panel.settings_changed.connect(overlay.update_settings)
    control_panel.show()
    sys.exit(app.exec_())
