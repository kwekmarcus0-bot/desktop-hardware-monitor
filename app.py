import json
import sys
import time
from pathlib import Path
from statistics import mean

import psutil
from PySide6.QtCore import QLockFile, QRect, QStandardPaths, QTimer, Qt
from PySide6.QtGui import QAction, QActionGroup, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGraphicsDropShadowEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QSizePolicy,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

BASE = Path(__file__).resolve().parent
DATA_DIR = BASE / "data"
SENSORS_FILE = DATA_DIR / "sensors.json"
CONFIG_FILE = BASE / "config.json"

AUTOSTART_FLAG = DATA_DIR / "autostart.off"


def autostart_enabled():
    return not AUTOSTART_FLAG.exists()

BG = "rgba(18, 20, 24, 238)"
BORDER = "rgba(255, 255, 255, 28)"
TEXT = "#E8EAED"
MUTED = "#8B93A1"
GREEN = "#3DF08C"
BLUE = "#4DA3FF"
AMBER = "#FFC107"
RED = "#FF3B30"

LIGHT_TEXT = "#1F2937"
LIGHT_MUTED = "#5B6572"
DARK_GREEN = "#15803D"
WARN_LIGHT = "#B45309"
CRIT_LIGHT = "#B91C1C"

# 每种颜色提供深色背景/浅色背景两套值，保证都能看清
COLOR_VARIANTS = {
    "text": ("#E8EAED", "#1F2937"),
    "cyan": ("#22D3EE", "#0E7490"),
    "orange": ("#FF9F43", "#C2410C"),
    "green": ("#3DF08C", "#15803D"),
    "lime": ("#B6F04A", "#4D7C0F"),
    "pink": ("#FF7AB6", "#BE185D"),
    "blue": ("#4DA3FF", "#1D4ED8"),
    "indigo": ("#8B9DFF", "#4338CA"),
    "violet": ("#C08CFF", "#7E22CE"),
    "rose": ("#FF6E8A", "#BE123C"),
    "teal": ("#2EE6C8", "#0F766E"),
}

# “彩色”主题下各指标的颜色
METRIC_COLORS = {
    "p_freq": "cyan",
    "e_freq": "cyan",
    "p_vid": "orange",
    "e_vid": "orange",
    "vcore": "green",
    "cpu_load": "lime",
    "cpu_power": "pink",
    "gpu_clock": "blue",
    "gpu_mem_clock": "indigo",
    "gpu_load": "violet",
    "gpu_power": "rose",
    "gpu_temp": "orange",
    "vram": "teal",
    "memory": "green",
    "cpu_temp": "orange",
}

# 单色主题
SOLID_THEMES = {
    "green": "green",
    "blue": "blue",
    "purple": "violet",
    "orange": "orange",
    "pink": "pink",
}

BACKGROUNDS = {
    "default": {
        "light": False,
        "transparent": False,
        "css": f"background:{BG}; border:1px solid {BORDER}; border-radius:14px;",
    },
    "transparent": {
        "light": False,
        "transparent": True,
        "css": "background:transparent; border:none;",
    },
    "yellow": {
        "light": True,
        "transparent": False,
        "css": "background:rgba(255, 247, 214, 242); "
        "border:1px solid rgba(0, 0, 0, 38); border-radius:14px;",
    },
    "green": {
        "light": True,
        "transparent": False,
        "css": "background:rgba(226, 246, 230, 242); "
        "border:1px solid rgba(0, 0, 0, 38); border-radius:14px;",
    },
    "purple": {
        "light": True,
        "transparent": False,
        "css": "background:rgba(242, 232, 255, 242); "
        "border:1px solid rgba(0, 0, 0, 38); border-radius:14px;",
    },
}

# 阈值参考：14600KF TjMax 100°C、常规满载 70~85°C；
# 13/14 代长期电压建议不超过约 1.45V；RTX 4060 Ti 官方最高 90°C、默认温度目标 83°C。
DEFAULT_CONFIG = {
    "x": None,
    "y": None,
    "interval_ms": 1000,
    "opacity": 0.96,
    "always_on_top": True,
    "bg_color": "default",
    "number_color": "color",
    "thresholds": {
        "cpu_temp": {"warn": 85.0, "crit": 95.0},
        "cpu_load": {"warn": 85.0, "crit": 98.0},
        "cpu_power": {"warn": 150.0, "crit": 180.0},
        "cpu_vid": {"warn": 1.40, "crit": 1.50},
        "vcore": {"warn": 1.35, "crit": 1.45},
        "gpu_temp": {"warn": 78.0, "crit": 85.0},
        "gpu_load": {"warn": 90.0, "crit": 98.0},
        "gpu_power": {"warn": 140.0, "crit": 160.0},
        "vram": {"warn": 85.0, "crit": 95.0},
        "memory": {"warn": 85.0, "crit": 95.0},
    },
}


def load_config():
    config = dict(DEFAULT_CONFIG)
    config["thresholds"] = {
        key: dict(value) for key, value in DEFAULT_CONFIG["thresholds"].items()
    }
    try:
        saved = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        if isinstance(saved, dict):
            saved_thresholds = saved.pop("thresholds", None)
            legacy_transparent = saved.pop("transparent_bg", None)
            config.update(saved)
            if "bg_color" not in saved and legacy_transparent:
                config["bg_color"] = "transparent"
            if isinstance(saved_thresholds, dict):
                for key, value in saved_thresholds.items():
                    if key in config["thresholds"] and isinstance(value, dict):
                        config["thresholds"][key].update(value)
    except (OSError, ValueError):
        pass
    return config


def save_config(config):
    try:
        CONFIG_FILE.write_text(
            json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except OSError:
        pass


def log(message):
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with (DATA_DIR / "app.log").open("a", encoding="utf-8") as handle:
            handle.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {message}\n")
    except OSError:
        pass


def short_cpu_name(name):
    for prefix in ("Intel(R) Core(TM) ", "Intel Core ", "Intel(R) "):
        if name.startswith(prefix):
            return name[len(prefix):]
    return name


def short_gpu_name(name):
    for prefix in ("NVIDIA GeForce ", "NVIDIA ", "AMD Radeon "):
        if name.startswith(prefix):
            return name[len(prefix):]
    return name


def read_sensors():
    try:
        raw = json.loads(SENSORS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None

    timestamp = raw.get("ts")
    if not isinstance(timestamp, (int, float)):
        return None
    if time.time() * 1000 - timestamp > 3500:
        return None

    sensors = raw.get("sensors")
    return sensors if isinstance(sensors, list) else None


def number(value):
    return value if isinstance(value, (int, float)) else None


def aggregate(sensors):
    data = {
        "cpu_name": None,
        "p_freq": None,
        "e_freq": None,
        "p_vid": None,
        "e_vid": None,
        "vcore": None,
        "cpu_load": None,
        "cpu_power": None,
        "cpu_temp": None,
        "gpu_name": None,
        "gpu_clock": None,
        "gpu_mem_clock": None,
        "gpu_load": None,
        "gpu_power": None,
        "gpu_temp": None,
        "vram_used": None,
        "vram_total": None,
    }

    p_clocks, e_clocks = [], []
    p_vids, e_vids = [], []

    for sensor in sensors:
        hw = sensor.get("hw")
        kind = sensor.get("type")
        name = sensor.get("name") or ""
        value = number(sensor.get("value"))

        if hw == "Cpu":
            if not data["cpu_name"]:
                data["cpu_name"] = sensor.get("hwName")
            if kind == "Clock":
                if name.startswith("P-Core"):
                    p_clocks.append(value)
                elif name.startswith("E-Core"):
                    e_clocks.append(value)
            elif kind == "Voltage":
                if name.startswith("P-Core"):
                    p_vids.append(value)
                elif name.startswith("E-Core"):
                    e_vids.append(value)
            elif kind == "Load" and name == "CPU Total":
                data["cpu_load"] = value
            elif kind == "Power" and name == "CPU Package":
                data["cpu_power"] = value
            elif kind == "Temperature" and name == "CPU Package":
                data["cpu_temp"] = value
        elif hw and hw.startswith("Gpu"):
            if not data["gpu_name"]:
                data["gpu_name"] = sensor.get("hwName")
            if kind == "Clock" and name == "GPU Core":
                data["gpu_clock"] = value
            elif kind == "Clock" and name == "GPU Memory":
                data["gpu_mem_clock"] = value
            elif kind == "Load" and name == "GPU Core":
                data["gpu_load"] = value
            elif kind == "Power" and name == "GPU Package":
                data["gpu_power"] = value
            elif kind == "Temperature" and name == "GPU Core":
                data["gpu_temp"] = value
            elif kind == "SmallData" and name == "GPU Memory Used":
                data["vram_used"] = value
            elif kind == "SmallData" and name == "GPU Memory Total":
                data["vram_total"] = value
        elif kind == "Voltage" and name == "Vcore":
            data["vcore"] = value

    p_clocks = [v for v in p_clocks if v is not None]
    e_clocks = [v for v in e_clocks if v is not None]
    p_vids = [v for v in p_vids if v is not None]
    e_vids = [v for v in e_vids if v is not None]

    data["p_freq"] = mean(p_clocks) if p_clocks else None
    data["e_freq"] = mean(e_clocks) if e_clocks else None
    data["p_vid"] = mean(p_vids) if p_vids else None
    data["e_vid"] = mean(e_vids) if e_vids else None
    return data


class ValueLabel(QLabel):
    def __init__(self, color=TEXT):
        super().__init__()
        self.muted = MUTED
        self.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.setTextFormat(Qt.TextFormat.RichText)
        self.setStyleSheet(
            f"color:{color}; font-family:'Cascadia Mono','Consolas','Microsoft YaHei UI'; "
            "font-size:13px; font-weight:600;"
        )
        self.show_value(None)

    def show_value(self, value, prefix="", unit="", digits=0, color=None, text=None):
        if text is None:
            if value is None:
                self.setText(f'<span style="color:{self.muted}">--</span>')
                return
            text = f"{value:.{digits}f}"

        parts = []
        if prefix:
            parts.append(
                f'<span style="color:{self.muted};font-size:11px;font-weight:400">{prefix}</span>'
            )
        parts.append(f'<span style="color:{color or TEXT}">{text}</span>')
        if unit:
            parts.append(
                f'<span style="color:{self.muted};font-size:11px;font-weight:400">{unit}</span>'
            )
        self.setText(" ".join(parts))


class DraggableCard(QFrame):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        self.setObjectName("card")
        self.setStyleSheet(
            f"QFrame#card {{ background:{BG}; border:1px solid {BORDER}; border-radius:14px; }}"
        )

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.owner.begin_drag(event.globalPosition().toPoint())
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.owner.dragging:
            self.owner.drag_to(event.globalPosition().toPoint())
            event.accept()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.owner.dragging:
            self.owner.end_drag()
            event.accept()

    def contextMenuEvent(self, event):
        self.owner.show_context_menu(event.globalPos())


class MonitorWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.config = load_config()
        self.dragging = False
        self._drag_delta = None
        self._has_data = False
        self._really_quit = False
        self._base_opacity = float(self.config.get("opacity", 0.96))

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        if not self.config.get("always_on_top", True):
            self.setWindowFlags(
                self.windowFlags() & ~Qt.WindowType.WindowStaysOnTopHint
            )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setFixedWidth(304)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(int(self.config.get("interval_ms", 1000)))

        self._build_ui()
        self._make_widgets_transparent(self.card)
        self._apply_theme()
        self.adjustSize()
        self._restore_position()
        self.setWindowOpacity(self._base_opacity)
        self._create_tray()
        self.refresh()

    # ---------- UI ----------

    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.card = DraggableCard(self)
        outer.addWidget(self.card)

        self._cpu_name_label = QLabel()
        self._gpu_name_label = QLabel()
        self._row_labels = []

        layout = QVBoxLayout(self.card)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(8)

        header = QHBoxLayout()
        header.setSpacing(8)

        self.dot = QLabel()
        self.dot.setFixedSize(7, 7)
        self.dot.setStyleSheet(f"background:{GREEN}; border-radius:3px;")

        self.title_label = QLabel("实时监控")
        self.title_label.setStyleSheet(
            f"color:{TEXT}; font:600 14px 'Microsoft YaHei UI';"
        )

        self.close_button = QPushButton("×")
        self.close_button.setFixedSize(20, 20)
        self.close_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_button.setStyleSheet(
            f"QPushButton {{ color:{MUTED}; border:none; background:transparent; "
            "font-size:16px; padding:0; } "
            f"QPushButton:hover {{ color:{RED}; }}"
        )
        self.close_button.clicked.connect(self.hide_to_tray)

        header.addWidget(self.dot)
        header.addWidget(self.title_label)
        header.addStretch(1)
        header.addWidget(self.close_button)
        layout.addLayout(header)

        layout.addLayout(self._section_header("CPU", self._cpu_name_label, GREEN))
        layout.addLayout(self._cpu_grid())
        first_divider = self._divider()
        layout.addWidget(first_divider)
        layout.addLayout(self._section_header("GPU", self._gpu_name_label, BLUE))
        layout.addLayout(self._gpu_grid())
        second_divider = self._divider()
        layout.addWidget(second_divider)
        layout.addLayout(self._footer())
        self._dividers = [first_divider, second_divider]

    def _section_header(self, tag, name_label, color):
        row = QHBoxLayout()
        row.setSpacing(8)

        pill = QLabel(tag)
        pill.setStyleSheet(
            f"color:#07120C; background:{color}; border-radius:9px; "
            "padding:1px 7px; font:600 11px 'Microsoft YaHei UI';"
        )

        name_label.setText("--")
        name_label.setStyleSheet(
            f"color:{MUTED}; font:12px 'Microsoft YaHei UI';"
        )
        name_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

        row.addWidget(pill)
        row.addWidget(name_label)
        row.addStretch(1)
        return row

    def _cpu_grid(self):
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(5)
        grid.setColumnMinimumWidth(0, 44)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(2, 1)

        self.p_freq = ValueLabel()
        self.e_freq = ValueLabel()
        self.p_vid = ValueLabel()
        self.e_vid = ValueLabel()
        self.vcore = ValueLabel()
        self.cpu_load = ValueLabel()
        self.cpu_power = ValueLabel()

        self._row(grid, 0, "频率", self.p_freq, self.e_freq)
        self._row(grid, 1, "电压", self.p_vid, self.e_vid)
        self.vcore_label = self._row_label("Vcore", GREEN)
        grid.addWidget(self.vcore_label, 2, 0)
        grid.addWidget(self.vcore, 2, 1, 1, 2)
        self._row(grid, 3, "占用", self.cpu_load, self.cpu_power)
        return grid

    def _gpu_grid(self):
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(5)
        grid.setColumnMinimumWidth(0, 44)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(2, 1)

        self.gpu_clock = ValueLabel()
        self.gpu_mem_clock = ValueLabel()
        self.gpu_load = ValueLabel()
        self.gpu_power = ValueLabel()
        self.gpu_temp = ValueLabel()
        self.vram = ValueLabel()

        self._row(grid, 0, "频率", self.gpu_clock, self.gpu_mem_clock)
        self._row(grid, 1, "占用", self.gpu_load, self.gpu_power)
        self._row(grid, 2, "温度", self.gpu_temp, self.vram)
        return grid

    def _row(self, grid, index, label, left, right):
        grid.addWidget(self._row_label(label), index, 0)
        grid.addWidget(left, index, 1)
        grid.addWidget(right, index, 2)

    def _row_label(self, text, color=None):
        label = QLabel(text)
        label.setStyleSheet(
            f"color:{color or MUTED}; font:12px 'Microsoft YaHei UI';"
        )
        self._row_labels.append(label)
        return label

    def _divider(self):
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet(f"background:{BORDER}; border:none;")
        return line

    def _footer(self):
        row = QHBoxLayout()
        row.setSpacing(10)

        self.footer_memory = QLabel("内存 --")
        self.footer_temp = QLabel("CPU --")
        self.status = QLabel()

        style = f"color:{MUTED}; font:11px 'Microsoft YaHei UI';"
        self.footer_memory.setStyleSheet(style)
        self.footer_temp.setStyleSheet(style)
        self.status.setStyleSheet(style)

        row.addWidget(self.footer_memory)
        row.addWidget(self.footer_temp)
        row.addStretch(1)
        row.addWidget(self.status)
        return row

    def _make_widgets_transparent(self, widget):
        for child in widget.findChildren(QWidget):
            if isinstance(child, QPushButton):
                continue
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def _apply_theme(self):
        key = self.config.get("bg_color", "default")
        spec = BACKGROUNDS.get(key, BACKGROUNDS["default"])
        self._is_light = bool(spec["light"])
        self._text = LIGHT_TEXT if self._is_light else TEXT
        self._muted = LIGHT_MUTED if self._is_light else MUTED
        self._green = DARK_GREEN if self._is_light else GREEN
        self._red = CRIT_LIGHT if self._is_light else RED

        self.card.setStyleSheet(f"QFrame#card {{ {spec['css']} }}")
        if spec["transparent"]:
            # 透明模式下给文字加一圈深色投影，浅色壁纸上也能看清
            shadow = QGraphicsDropShadowEffect(self.card)
            shadow.setBlurRadius(6)
            shadow.setOffset(1, 1)
            shadow.setColor(QColor(0, 0, 0, 245))
            self.card.setGraphicsEffect(shadow)
        else:
            self.card.setGraphicsEffect(None)

        divider_color = "rgba(0, 0, 0, 40)" if self._is_light else BORDER
        for divider in self._dividers:
            divider.setStyleSheet(f"background:{divider_color}; border:none;")
            divider.setVisible(not spec["transparent"])

        self.title_label.setStyleSheet(
            f"color:{self._text}; font:600 14px 'Microsoft YaHei UI';"
        )
        self.dot.setStyleSheet(f"background:{self._green}; border-radius:3px;")
        for name_label in (self._cpu_name_label, self._gpu_name_label):
            name_label.setStyleSheet(
                f"color:{self._muted}; font:12px 'Microsoft YaHei UI';"
            )
        for row_label in self._row_labels:
            row_label.setStyleSheet(
                f"color:{self._muted}; font:12px 'Microsoft YaHei UI';"
            )
        self.vcore_label.setStyleSheet(
            f"color:{self._resolve('green')}; font:12px 'Microsoft YaHei UI';"
        )
        for value_label in self.findChildren(ValueLabel):
            value_label.muted = self._muted
            value_label.setStyleSheet(
                f"color:{self._text}; "
                "font-family:'Cascadia Mono','Consolas','Microsoft YaHei UI'; "
                "font-size:13px; font-weight:600;"
            )
        for footer_label in (self.footer_memory, self.footer_temp, self.status):
            footer_label.setStyleSheet(
                f"color:{self._muted}; font:11px 'Microsoft YaHei UI';"
            )
        self.close_button.setStyleSheet(
            f"QPushButton {{ color:{self._muted}; border:none; background:transparent; "
            "font-size:16px; padding:0; } "
            f"QPushButton:hover {{ color:{self._red}; }}"
        )

    def _resolve(self, name):
        dark, light = COLOR_VARIANTS.get(name, COLOR_VARIANTS["text"])
        return light if self._is_light else dark

    def _theme_color(self, metric):
        theme = self.config.get("number_color", "color")
        if theme == "color":
            name = METRIC_COLORS.get(metric, "text")
        elif theme == "default":
            name = "green" if metric == "vcore" else "text"
        else:
            name = SOLID_THEMES.get(theme, "text")
        return self._resolve(name)

    def _level_color(self, metric, value, threshold):
        if value is not None:
            if value >= threshold["crit"]:
                return CRIT_LIGHT if self._is_light else RED
            if value >= threshold["warn"]:
                return WARN_LIGHT if self._is_light else AMBER
        return self._theme_color(metric)

    def set_bg_color(self, value):
        self.config["bg_color"] = value
        self._apply_theme()
        save_config(self.config)
        self.refresh()

    def set_number_color(self, value):
        self.config["number_color"] = value
        save_config(self.config)
        self.refresh()

    # ---------- data ----------

    def refresh(self):
        sensors = read_sensors()
        if sensors is None:
            self._set_status(False)
            if self._has_data:
                self.setWindowOpacity(min(self._base_opacity, 0.7))
            return

        self._set_status(True)
        self.setWindowOpacity(self._base_opacity)
        self._has_data = True

        data = aggregate(sensors)

        if data["cpu_name"]:
            self._cpu_name_label.setText(short_cpu_name(data["cpu_name"]))
            self._cpu_name_label.setToolTip(data["cpu_name"])
        if data["gpu_name"]:
            self._gpu_name_label.setText(short_gpu_name(data["gpu_name"]))
            self._gpu_name_label.setToolTip(data["gpu_name"])

        th = self.config["thresholds"]

        self.p_freq.show_value(
            data["p_freq"],
            prefix="P",
            unit="MHz",
            color=self._theme_color("p_freq"),
        )
        self.e_freq.show_value(
            data["e_freq"],
            prefix="E",
            unit="MHz",
            color=self._theme_color("e_freq"),
        )
        self.p_vid.show_value(
            data["p_vid"],
            prefix="P",
            unit="V",
            digits=3,
            color=self._level_color("p_vid", data["p_vid"], th["cpu_vid"]),
        )
        self.e_vid.show_value(
            data["e_vid"],
            prefix="E",
            unit="V",
            digits=3,
            color=self._level_color("e_vid", data["e_vid"], th["cpu_vid"]),
        )
        self.vcore.show_value(
            data["vcore"],
            prefix="实际",
            unit="V",
            digits=3,
            color=self._level_color("vcore", data["vcore"], th["vcore"]),
        )
        self.cpu_load.show_value(
            data["cpu_load"],
            unit="%",
            color=self._level_color("cpu_load", data["cpu_load"], th["cpu_load"]),
        )
        self.cpu_power.show_value(
            data["cpu_power"],
            prefix="功耗",
            unit="W",
            color=self._level_color("cpu_power", data["cpu_power"], th["cpu_power"]),
        )

        self.gpu_clock.show_value(
            data["gpu_clock"], unit="MHz", color=self._theme_color("gpu_clock")
        )
        self.gpu_mem_clock.show_value(
            data["gpu_mem_clock"],
            prefix="显存",
            unit="MHz",
            color=self._theme_color("gpu_mem_clock"),
        )
        self.gpu_load.show_value(
            data["gpu_load"],
            unit="%",
            color=self._level_color("gpu_load", data["gpu_load"], th["gpu_load"]),
        )
        self.gpu_power.show_value(
            data["gpu_power"],
            prefix="功耗",
            unit="W",
            color=self._level_color("gpu_power", data["gpu_power"], th["gpu_power"]),
        )
        self.gpu_temp.show_value(
            data["gpu_temp"],
            unit="°C",
            color=self._level_color("gpu_temp", data["gpu_temp"], th["gpu_temp"]),
        )

        if data["vram_used"] is not None and data["vram_total"]:
            vram_percent = data["vram_used"] / data["vram_total"] * 100
            self.vram.show_value(
                None,
                text=(
                    f'{data["vram_used"] / 1024:.1f}/'
                    f'{data["vram_total"] / 1024:.0f}'
                ),
                unit="GB",
                color=self._level_color("vram", vram_percent, th["vram"]),
            )
        else:
            self.vram.show_value(None)

        memory_percent = psutil.virtual_memory().percent
        self.footer_memory.setText(
            f'<span style="color:{self._level_color("memory", memory_percent, th["memory"])}">'
            f"内存 {memory_percent:.0f}%</span>"
        )
        if data["cpu_temp"] is not None:
            self.footer_temp.setText(
                f'<span style="color:{self._level_color("cpu_temp", data["cpu_temp"], th["cpu_temp"])}">'
                f'CPU {data["cpu_temp"]:.0f}°C</span>'
            )
        else:
            self.footer_temp.setText("CPU --")

    def _set_status(self, connected):
        if connected:
            self.status.setText(f'<span style="color:{self._green}">●</span> LHM')
        else:
            self.status.setText(f'<span style="color:{self._red}">●</span> 未连接')

    # ---------- window behavior ----------

    def begin_drag(self, global_pos):
        self.dragging = True
        self._drag_delta = global_pos - self.pos()

    def drag_to(self, global_pos):
        if self._drag_delta is not None:
            self.move(global_pos - self._drag_delta)

    def end_drag(self):
        self.dragging = False
        self._drag_delta = None
        self.config["x"], self.config["y"] = self.x(), self.y()
        save_config(self.config)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.begin_drag(event.globalPosition().toPoint())
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.dragging:
            self.drag_to(event.globalPosition().toPoint())
            event.accept()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.dragging:
            self.end_drag()
            event.accept()

    def contextMenuEvent(self, event):
        self.show_context_menu(event.globalPos())

    def _restore_position(self):
        screen = QApplication.primaryScreen().availableGeometry()
        width, height = self.width(), self.height()
        x, y = self.config.get("x"), self.config.get("y")

        if x is None or y is None:
            valid = False
        else:
            valid = screen.contains(QRect(int(x), int(y), width, height))

        if not valid:
            x = screen.right() - width - 8
            y = screen.top() + 8

        self.move(int(x), int(y))
        log(
            f"restore: screen={screen.width()}x{screen.height()} "
            f"size={width}x{height} pos=({int(x)},{int(y)})"
        )

    # ---------- tray / menu ----------

    def _create_tray(self):
        self.tray = QSystemTrayIcon(self._tray_icon(), self)
        self.tray.setToolTip("桌面监控")
        self.tray.activated.connect(self._on_tray_activated)

        menu = QMenu()
        menu.addAction("显示 / 隐藏", self.toggle_visible)

        top_action = menu.addAction("窗口置顶")
        top_action.setCheckable(True)
        top_action.setChecked(self.config.get("always_on_top", True))
        top_action.toggled.connect(self.set_topmost)

        self._autostart_action = menu.addAction("开机自启")
        self._autostart_action.setCheckable(True)
        self._autostart_action.setChecked(self._autostart_enabled())
        self._autostart_action.toggled.connect(self.set_autostart)

        bg_menu = menu.addMenu("背景颜色")
        bg_group = QActionGroup(self)
        bg_group.setExclusive(True)
        current_bg = self.config.get("bg_color", "default")
        for key, label in (
            ("default", "默认颜色"),
            ("transparent", "透明色"),
            ("yellow", "淡黄色"),
            ("green", "淡绿色"),
            ("purple", "淡紫色"),
        ):
            action = QAction(label, self)
            action.setCheckable(True)
            action.setChecked(current_bg == key)
            action.triggered.connect(
                lambda checked=False, value=key: self.set_bg_color(value)
            )
            bg_group.addAction(action)
            bg_menu.addAction(action)

        color_menu = menu.addMenu("数字颜色")
        color_group = QActionGroup(self)
        color_group.setExclusive(True)
        current_color = self.config.get("number_color", "color")
        for key, label in (
            ("default", "默认配色"),
            ("color", "彩色"),
            ("green", "绿色"),
            ("blue", "蓝色"),
            ("purple", "紫色"),
            ("orange", "橙色"),
            ("pink", "粉色"),
        ):
            action = QAction(label, self)
            action.setCheckable(True)
            action.setChecked(current_color == key)
            action.triggered.connect(
                lambda checked=False, value=key: self.set_number_color(value)
            )
            color_group.addAction(action)
            color_menu.addAction(action)

        menu.addSeparator()
        menu.addAction("退出", self.quit_app)

        self.tray_menu = menu
        self.tray_menu.aboutToShow.connect(self._sync_autostart)
        self.tray.setContextMenu(menu)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()

    def _tray_icon(self):
        pixmap = QPixmap(32, 32)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(GREEN))
        painter.drawEllipse(3, 3, 26, 26)
        painter.setBrush(QColor("#0B0D10"))
        painter.drawEllipse(11, 11, 10, 10)
        painter.end()
        return QIcon(pixmap)

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.toggle_visible()

    def toggle_visible(self):
        if self.isVisible():
            self.hide()
        else:
            self.show()
            self.raise_()

    def hide_to_tray(self):
        if self.tray.isVisible():
            self.hide()
        else:
            self.quit_app()

    def show_context_menu(self, position):
        self.tray_menu.exec(position)

    def set_topmost(self, enabled):
        self.config["always_on_top"] = bool(enabled)
        flags = self.windowFlags()
        if enabled:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        else:
            flags &= ~Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.show()
        save_config(self.config)

    def _autostart_enabled(self):
        return autostart_enabled()

    def _sync_autostart(self):
        if not hasattr(self, "_autostart_action"):
            return
        self._autostart_action.blockSignals(True)
        self._autostart_action.setChecked(self._autostart_enabled())
        self._autostart_action.blockSignals(False)

    def set_autostart(self, enabled):
        try:
            if enabled:
                AUTOSTART_FLAG.unlink(missing_ok=True)
            else:
                DATA_DIR.mkdir(parents=True, exist_ok=True)
                AUTOSTART_FLAG.write_text("off\n", encoding="utf-8")
            log(f"autostart={enabled}")
        except OSError as error:
            log(f"autostart error: {error}")

    def quit_app(self):
        self._really_quit = True
        self.config["x"], self.config["y"] = self.x(), self.y()
        save_config(self.config)
        self.tray.hide()
        QApplication.quit()

    def closeEvent(self, event):
        if self._really_quit:
            event.accept()
        else:
            event.ignore()
            self.hide_to_tray()


def main():
    log("app starting")
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    screenshot_mode = "--screenshot" in sys.argv
    lock_name = (
        "desktop_monitor_widget_screenshot.lock"
        if screenshot_mode
        else "desktop_monitor_widget.lock"
    )
    lock_path = Path(
        QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.TempLocation
        )
    ) / lock_name
    lock = QLockFile(str(lock_path))
    if not lock.tryLock(100):
        log("another instance is running")
        return 0
    log("lock acquired")

    widget = MonitorWidget()
    log("widget created")
    widget.show()
    widget.raise_()
    log(
        f"shown: visible={widget.isVisible()} geometry={widget.geometry()} "
        f"screen={widget.screen().name()}"
    )

    if screenshot_mode:
        output = DATA_DIR / "preview.png"

        def capture():
            widget.grab().save(str(output))
            print(output)
            widget._really_quit = True
            app.quit()

        QTimer.singleShot(2500, capture)

    return app.exec()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        import traceback

        log(traceback.format_exc())
        raise
