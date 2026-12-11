from PyQt6.QtWidgets import (
    QWidget, QHBoxLayout, QPushButton, QSlider, QLabel, QSizePolicy
)
from PyQt6.QtCore import Qt, pyqtSignal


class TransportBar(QWidget):
    """下の時刻の欄。再生のボタンは buttons() で取り出し、上のツールバーに並べる。"""
    play_pause_toggled = pyqtSignal()
    stop_requested = pyqtSignal()
    seek_requested = pyqtSignal(float)   # fraction 0.0–1.0

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('timeBar')
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self._duration: float = 0.0
        self._is_playing: bool = False
        self._seeking: bool = False

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 6, 12, 6)
        layout.setSpacing(12)

        self._start_btn = QPushButton('⏮')
        self._start_btn.setToolTip('先頭へ')
        self._start_btn.clicked.connect(lambda: self.seek_requested.emit(0.0))
        self._play_btn = QPushButton('▶')
        self._play_btn.setToolTip('再生 / 一時停止（スペース）')
        self._play_btn.clicked.connect(self._on_play_clicked)
        self._stop_btn = QPushButton('■')
        self._stop_btn.setToolTip('停止')
        self._stop_btn.clicked.connect(self.stop_requested)
        self._end_btn = QPushButton('⏭')
        self._end_btn.setToolTip('末尾へ')
        self._end_btn.clicked.connect(lambda: self.seek_requested.emit(1.0))
        for b in self.buttons():
            b.setObjectName('transportBtn')
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._play_btn.setObjectName('playBtn')

        self._time_label = QLabel('0:00.00')
        self._time_label.setObjectName('timeReadout')
        self._time_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._time_label.setMinimumWidth(130)
        self._duration_label = QLabel('/ 0:00.0')
        self._duration_label.setStyleSheet('color:#555; font-family:"Menlo","Monaco"; font-size:12px;')

        self._slider = QSlider(Qt.Orientation.Horizontal)
        self._slider.setRange(0, 10000)
        self._slider.setValue(0)
        self._slider.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._slider.sliderPressed.connect(self._on_slider_pressed)
        self._slider.sliderReleased.connect(self._on_slider_released)
        self._slider.sliderMoved.connect(self._on_slider_moved)

        caption = QLabel('再生位置')
        caption.setStyleSheet('color:#6a6a6a; font-size:11px;')
        layout.addWidget(caption)
        layout.addWidget(self._time_label)
        layout.addWidget(self._duration_label)
        layout.addWidget(self._slider)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def buttons(self) -> list[QPushButton]:
        return [self._start_btn, self._play_btn, self._stop_btn, self._end_btn]

    def set_duration(self, duration: float) -> None:
        self._duration = duration
        self._update_label(0.0)

    def update_position(self, time_sec: float) -> None:
        if self._seeking:
            return
        self._update_label(time_sec)
        if self._duration > 0:
            val = int(time_sec / self._duration * 10000)
            self._slider.blockSignals(True)
            self._slider.setValue(val)
            self._slider.blockSignals(False)

    def set_playing(self, playing: bool) -> None:
        self._is_playing = playing
        self._play_btn.setText('⏸' if playing else '▶')

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _on_play_clicked(self):
        self.play_pause_toggled.emit()

    def _on_slider_pressed(self):
        self._seeking = True

    def _on_slider_released(self):
        self._seeking = False
        frac = self._slider.value() / 10000.0
        self.seek_requested.emit(frac)

    def _on_slider_moved(self, value: int):
        frac = value / 10000.0
        t = frac * self._duration
        self._update_label(t)

    def _update_label(self, time_sec: float) -> None:
        def fmt(s):
            cs = int(round(s * 100))  # 1/100 秒
            m, cs = divmod(cs, 6000)
            return f'{m}:{cs / 100:05.2f}'
        self._time_label.setText(fmt(time_sec))
        self._duration_label.setText(f'/ {fmt(self._duration)}')
