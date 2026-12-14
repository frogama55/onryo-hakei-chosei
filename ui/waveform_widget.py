import numpy as np
from PyQt6.QtWidgets import QWidget, QSizePolicy
from PyQt6.QtCore import Qt, QEvent, QPointF, pyqtSignal, QRectF
from PyQt6.QtGui import (
    QPainter, QPen, QBrush, QColor,
    QPainterPath, QFont, QImage, QPixmap, QPolygonF,
)

from audio.envelope import Envelope, GAIN_MIN_DB, GAIN_MAX_DB
from ui.theme import WAVE

DB_MIN = -64.0
DB_MAX = 0.0
CTRL_POINT_RADIUS = 7
RULER_HEIGHT = 18
HIT_RADIUS = 10
FADE_MAX_SEC = 3.0   # フェードの長さの上限。これより長い斜めの区間は帯で示さない（ゆるやかな変化として扱う）
MIN_VIEW_SEC = 0.25  # 波形の解析は 50ms ごとなので、これ以上拡大しても細かくならない
GAIN_SNAP_DB = 0.5
GAIN_TICKS = [24, 12, 6, 0, -6, -12, -24, -40, -60]
TIME_STEPS = [0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900, 1800, 3600]

MODE_DRAG = 'drag'   # 波形そのものをつまんで上下に動かす
MODE_LINE = 'line'   # 音量の線に点を打って動かす
DRAG_START_PX = 3    # 縦にこれだけ動かすまではクリック（再生位置の移動）として扱う
ANCHOR_PX = 60       # ドラッグ編集で、つまんだ位置の左右に置く固定の点までの距離


def format_time(sec: float) -> str:
    m, s = divmod(int(sec), 60)
    h, m = divmod(m, 60)
    return f'{h}:{m:02d}:{s:02d}' if h else f'{m}:{s:02d}'


def format_ruler(sec: float, step: float) -> str:
    """目盛りの時刻。間隔が1秒より細かいときは小数も出す。"""
    digits = 2 if step < 0.1 else 1 if step < 1 else 0
    if not digits:
        return format_time(round(sec))
    m, s = divmod(sec + 1e-9, 60)
    h, m = divmod(int(m), 60)
    body = f'{s:0{3 + digits}.{digits}f}'
    return f'{h}:{m:02d}:{body}' if h else f'{m}:{body}'


def snap_gain(gain: float) -> float:
    if abs(gain) < GAIN_SNAP_DB:
        return 0.0
    return round(float(np.clip(gain, GAIN_MIN_DB, GAIN_MAX_DB)), 1)


class WaveformWidget(QWidget):
    envelope_committed = pyqtSignal(str)  # 1回の操作が確定したとき。履歴に出す内容を渡す
    seek_requested = pyqtSignal(float)  # time in seconds
    view_changed = pyqtSignal(float, float)  # 表示範囲（秒）

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumHeight(200)

        # Data
        self._times: np.ndarray | None = None       # waveform time axis
        self._rms_db: np.ndarray | None = None      # waveform dB values
        self._peak_db: np.ndarray | None = None
        self._duration: float = 0.0
        self._envelope: Envelope | None = None

        # Display
        self._upper_threshold: float = -6.0
        self._lower_threshold: float = -40.0
        self._playhead: float = 0.0     # seconds
        self._view_start: float = 0.0
        self._view_end: float = 0.0
        self._fade_preview: tuple[float, float] | None = None  # 押す前に見せる切り替えの区間

        # 再生中は毎秒20回描き直すので、重い部分は作り置く
        self._background: QPixmap | None = None
        self._wave_layer: QPixmap | None = None  # 調整後の波形とグリッド。音量を変えたら作り直す
        self._applied: tuple[np.ndarray, QPainterPath, list[float]] | None = None

        # Interaction state
        self._mode: str = MODE_LINE
        self._dragging_idx: int = -1
        self._hover_idx: int = -1
        self._on_ruler: bool = False  # マウスが下の時間の目盛りの上にあるか
        # ドラッグ編集の1回の操作
        self._press_pos: QPointF | None = None
        self._press_gain: float = 0.0
        self._before_press: list[tuple[float, float]] = []
        self._drag_moved: bool = False
        self._point_added: bool = False  # この操作で点を作ったか（履歴の表示に使う）

        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.CrossCursor)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def load_waveform(self, times: np.ndarray, rms_db: np.ndarray, peak_db: np.ndarray,
                      duration: float, envelope: Envelope) -> None:
        self._times = times
        self._rms_db = rms_db
        self._peak_db = peak_db
        self._duration = duration
        self._envelope = envelope
        self._playhead = 0.0
        self._end_press()
        self.show_all()

    def refresh_envelope(self) -> None:
        self._applied = None
        self.update()

    def set_playhead(self, time_sec: float, follow: bool = False) -> None:
        self._playhead = time_sec
        if follow and not self._view_start <= time_sec <= self._view_end:
            # 再生位置が表示範囲を出たら、次の範囲へ送る
            span = self._view_end - self._view_start
            self.set_view(time_sec - span * 0.05, span)
        self.update()

    def set_fade_preview(self, span: tuple[float, float] | None) -> None:
        if span != self._fade_preview:
            self._fade_preview = span
            self.update()

    def playhead(self) -> float:
        return self._playhead

    def set_thresholds(self, upper: float, lower: float) -> None:
        self._upper_threshold = upper
        self._lower_threshold = lower
        self._invalidate()

    def mode(self) -> str:
        return self._mode

    def set_mode(self, mode: str) -> None:
        self._mode = mode
        self._end_press()
        self._hover_idx = -1
        self._on_ruler = False
        self.setCursor(Qt.CursorShape.SizeVerCursor if mode == MODE_DRAG
                       else Qt.CursorShape.CrossCursor)
        self._invalidate()  # 波形の描き方がモードで変わる

    def set_view(self, start: float, span: float) -> None:
        span = float(np.clip(span, min(MIN_VIEW_SEC, self._duration), self._duration))
        self._view_start = float(np.clip(start, 0.0, self._duration - span))
        self._view_end = self._view_start + span
        self._invalidate()
        self.view_changed.emit(self._view_start, self._view_end)

    def show_all(self) -> None:
        self.set_view(0.0, self._duration)

    def zoom(self, factor: float, center: float | None = None) -> None:
        """factor > 1 で拡大。center の時刻が画面上で動かないようにする。"""
        if self._duration <= 0:
            return
        span = self._view_end - self._view_start
        if center is None:
            center = self._view_start + span / 2
        new_span = float(np.clip(span / factor, min(MIN_VIEW_SEC, self._duration), self._duration))
        self.set_view(center - (center - self._view_start) * new_span / span, new_span)

    # ------------------------------------------------------------------
    # Coordinate helpers
    # ------------------------------------------------------------------

    def _db_to_y(self, db):
        frac = (DB_MAX - db) / (DB_MAX - DB_MIN)
        return frac * self.height()

    def _gain_to_y(self, gain_db: float) -> float:
        frac = (GAIN_MAX_DB - gain_db) / (GAIN_MAX_DB - GAIN_MIN_DB)
        return frac * self.height()

    def _y_to_gain(self, y: float) -> float:
        frac = y / self.height()
        return snap_gain(GAIN_MAX_DB - frac * (GAIN_MAX_DB - GAIN_MIN_DB))

    def _time_to_x(self, t: float) -> float:
        span = self._view_end - self._view_start
        if span <= 0:
            return 0.0
        return (t - self._view_start) / span * self.width()

    def _x_to_time(self, x: float) -> float:
        span = self._view_end - self._view_start
        if span <= 0:
            return 0.0
        return float(np.clip(self._view_start + x / self.width() * span, 0.0, self._duration))

    def _columns(self, W: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """画面の横幅に合わせて間引く。何時間の音声でも描画の量は横幅で決まる。"""
        centers = self._view_start + (np.arange(W) + 0.5) / W * (self._view_end - self._view_start)
        edges = np.searchsorted(self._times, np.linspace(self._view_start, self._view_end, W + 1))
        edges = np.minimum(edges[:-1], len(self._times) - 1)
        if np.all(np.diff(edges) > 0):
            # 1ピクセルに複数フレーム: 山が消えないよう最大値を取る
            return (centers, np.maximum.reduceat(self._rms_db, edges),
                    np.maximum.reduceat(self._peak_db, edges))
        return (centers, np.interp(centers, self._times, self._rms_db),
                np.interp(centers, self._times, self._peak_db))

    def _invalidate(self) -> None:
        self._background = None
        self._applied = None
        self.update()

    def _adjusted(self) -> tuple[np.ndarray, QPolygonF, list[float]]:
        """調整後の音量（画面の列ごとの y）、その線、音割れする列を求める。"""
        if self._applied is None:
            W = self.width()
            centers, rms, peak = self._columns(W)
            gain = self._envelope.gain_db_array(centers)
            ys = self._db_to_y(np.clip(rms + gain, DB_MIN, DB_MAX))
            self._applied = (ys, self._polyline(ys),
                             [float(x) for x in np.nonzero(peak + gain > 0.0)[0]])
        return self._applied

    def _point_pos(self, t: float, gain: float) -> QPointF:
        """点を描く位置。ドラッグ編集では調整後の波形の上、ライン編集では音量の線の上。"""
        x = self._time_to_x(t)
        if self._mode == MODE_LINE:
            return QPointF(x, self._gain_to_y(gain))
        ys = self._adjusted()[0]
        return QPointF(x, float(ys[int(np.clip(x, 0, len(ys) - 1))]))

    # ------------------------------------------------------------------
    # Paint
    # ------------------------------------------------------------------

    def paintEvent(self, event):
        W, H = self.width(), self.height()
        size = self.size() * self.devicePixelRatio()
        if self._background is None or self._background.size() != size:
            self._background = self._build_background(W, H)
            self._wave_layer = None

        painter = QPainter(self)
        painter.drawPixmap(0, 0, self._background)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self._rms_db is not None and self._envelope is not None and self._view_end > self._view_start:
            if self._applied is None or self._wave_layer is None or self._wave_layer.size() != size:
                self._wave_layer = self._build_wave_layer(W, H)
            painter.drawPixmap(0, 0, self._wave_layer)
            if self._mode == MODE_LINE:
                self._draw_gain_scale(painter, W, H)
                self._draw_envelope_line(painter)
            self._draw_fades(painter, H)
            self._draw_threshold_lines(painter, W, H)  # 目安の線と目盛りは波形の上に重ねる
            self._draw_db_labels(painter, W)
            self._draw_ruler(painter, W, H)
            self._draw_points(painter, W)
        self._draw_playhead(painter, W, H)

    def _draw_fades(self, p: QPainter, H: int) -> None:
        """音量が切り替わっている区間（フェード）を薄いオレンジの帯で示す。

        FADE_MAX_SEC より長い斜めの区間（点を離して打ったときのゆるやかな変化）には付けない。
        付けると画面のほとんどが帯で覆われ、全体が黄ばんで見える。
        """
        bottom = H - RULER_HEIGHT
        p.setFont(QFont('Helvetica', 9))
        pts = self._envelope.get_points()
        for (t0, g0), (t1, g1) in zip(pts, pts[1:]):
            if (abs(g1 - g0) < 0.05 or t1 - t0 > FADE_MAX_SEC + 1e-6
                    or t1 < self._view_start or t0 > self._view_end):
                continue
            x0, x1 = self._time_to_x(t0), self._time_to_x(t1)
            if x1 - x0 < 1.0:
                x0, x1 = x0 - 0.5, x0 + 0.5
            p.fillRect(QRectF(x0, 0, x1 - x0, bottom), QColor(WAVE['fade']))
            if x1 - x0 >= 30:  # 帯が狭いときは文字を帯の外へはみ出させる
                self._label(p, QRectF(x0 + 3, bottom - 16, 120, 13),
                            f'フェード {t1 - t0:.2f}秒', WAVE['fade_label'])
        if self._fade_preview is not None:
            t0, t1 = self._fade_preview
            x0, x1 = self._time_to_x(t0), self._time_to_x(t1)
            if x1 - x0 < 2.0:
                x0, x1 = (x0 + x1) / 2 - 1, (x0 + x1) / 2 + 1
            p.fillRect(QRectF(x0, 0, x1 - x0, bottom), QColor(WAVE['fade_preview']))
            pen = QPen(QColor(WAVE['fade_edge']), 1, Qt.PenStyle.DashLine)
            p.setPen(pen)
            p.drawLine(QPointF(x0, 0), QPointF(x0, bottom))
            p.drawLine(QPointF(x1, 0), QPointF(x1, bottom))
            text = 'ここで切り替え' if t1 - t0 < 0.005 else f'ここで切り替え（フェード {t1 - t0:.2f}秒）'
            self._label(p, QRectF(x1 + 4, 22, 220, 14), text, WAVE['fade_label'])

    def _build_background(self, W: int, H: int) -> QPixmap:
        ratio = self.devicePixelRatio()
        pixmap = QPixmap(int(W * ratio), int(H * ratio))
        pixmap.setDevicePixelRatio(ratio)
        p = QPainter(pixmap)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._draw_background(p, W, H)
        self._draw_threshold_zones(p, W, H)
        if self._rms_db is None:
            p.setPen(QColor(WAVE['empty_text']))
            p.setFont(QFont('Helvetica', 13))
            p.drawText(QRectF(0, 0, W, H), Qt.AlignmentFlag.AlignCenter,
                       'ファイルを開くか、ここへドラッグしてください\n\n元のファイルは変更しません')
        if self._rms_db is not None and self._view_end > self._view_start:
            self._draw_original_fill(p, W, H)
        else:
            self._draw_grid(p, W, H)
        p.end()
        return pixmap

    def _build_wave_layer(self, W: int, H: int) -> QPixmap:
        """調整後の波形（青）、調整前の縁（点線）、グリッド、音割れの印。

        再生中は描き直さず、音量や表示範囲が変わったときだけ作り直す。
        """
        ratio = self.devicePixelRatio()
        pixmap = QPixmap(int(W * ratio), int(H * ratio))
        pixmap.setDevicePixelRatio(ratio)
        pixmap.fill(Qt.GlobalColor.transparent)
        p = QPainter(pixmap)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        _, outline, clipped = self._adjusted()
        self._fill_waveform(p, outline, W, H)
        if not self._envelope.is_flat():
            _, rms, _ = self._columns(W)
            self._draw_wave_line(p, self._polyline(self._db_to_y(rms)), WAVE['original'], dashed=True)
        self._draw_grid(p, W, H)
        self._draw_clipping(p, clipped)
        p.end()
        return pixmap

    def _draw_background(self, p: QPainter, W: int, H: int):
        p.fillRect(0, 0, W, H, QColor(WAVE['background']))

    def _draw_grid(self, p: QPainter, W: int, H: int):
        """縦（時間）と横（音量）のグリッド。目盛りの線の間に細かい線も引く。

        波形の上に半透明で重ねるので、青い部分の中でも見える。
        """
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        bottom = H - RULER_HEIGHT
        minor = QPen(WAVE['grid_minor'])
        minor.setCosmetic(True)
        major = QPen(WAVE['grid'])
        major.setCosmetic(True)
        for db in range(-3, int(DB_MIN), -3):
            p.setPen(major if db % 6 == 0 else minor)
            y = round(self._db_to_y(db))
            p.drawLine(0, y, W, y)
        if self._view_end > self._view_start:
            step, sub = self._time_steps()
            for t, is_major in self._time_ticks(step, sub):
                p.setPen(major if is_major else minor)
                x = round(self._time_to_x(t))
                p.drawLine(x, 0, x, bottom)
        p.restore()

    def _time_steps(self) -> tuple[float, float | None]:
        """目盛りの間隔と、その間の細かい線の間隔。"""
        span = self._view_end - self._view_start
        step = next((s for s in TIME_STEPS if s >= span / 8), TIME_STEPS[-1])
        subs = [s for s in TIME_STEPS
                if s <= step / 3 + 1e-9 and abs(step / s - round(step / s)) < 1e-6]
        return step, (max(subs) if subs else None)

    def _time_ticks(self, step: float, sub: float | None):
        """表示範囲の中の (時刻, 目盛りの線か)。"""
        unit = sub or step
        k = int(np.ceil(self._view_start / unit - 1e-9))
        while k * unit <= self._view_end + 1e-9:
            t = k * unit
            yield t, abs(t / step - round(t / step)) < 1e-6
            k += 1

    @staticmethod
    def _label(p: QPainter, rect: QRectF, text: str, color, align=Qt.AlignmentFlag.AlignLeft):
        """波形の上でも読めるよう、文字の後ろに白い下地を敷く。"""
        box = p.boundingRect(rect, align, text).adjusted(-2, 0, 2, 0)
        p.fillRect(box, QColor(WAVE['label_bg']))
        p.setPen(color if isinstance(color, QColor) else QColor(color))
        p.drawText(rect, align, text)

    def _draw_db_labels(self, p: QPainter, W: int):
        p.setFont(QFont('Helvetica', 9))
        for db in range(-6, int(DB_MIN), -6):
            y = int(self._db_to_y(db))
            self._label(p, QRectF(W - 44, y - 13, 40, 12), f'{db}', WAVE['grid_label'],
                        Qt.AlignmentFlag.AlignRight)

    def _draw_ruler(self, p: QPainter, W: int, H: int):
        """下端の時間の目盛り。波形の上に重ねて描き、目盛りが波形に埋もれないようにする。"""
        top = H - RULER_HEIGHT
        p.fillRect(QRectF(0, top, W, RULER_HEIGHT), QColor(WAVE['ruler']))
        p.setPen(QColor(WAVE['ruler_line']))
        p.drawLine(QPointF(0, top), QPointF(W, top))
        step, sub = self._time_steps()
        p.setFont(QFont('Helvetica', 9))
        for t, is_major in self._time_ticks(step, sub):
            x = self._time_to_x(t)
            p.setPen(QColor(WAVE['ruler_line']))
            p.drawLine(QPointF(x, top), QPointF(x, top + (5 if is_major else 3)))
            if is_major:
                p.setPen(QColor(WAVE['time_label']))
                p.drawText(QRectF(x + 3, top + 2, 80, 13), Qt.AlignmentFlag.AlignLeft,
                           format_ruler(t, step))

    def _draw_threshold_zones(self, p: QPainter, W: int, H: int):
        y_upper = self._db_to_y(self._upper_threshold)
        y_lower = self._db_to_y(self._lower_threshold)

        # Above upper: red
        p.fillRect(QRectF(0, 0, W, y_upper), WAVE['zone_upper'])
        # Between thresholds: green
        p.fillRect(QRectF(0, y_upper, W, y_lower - y_upper), WAVE['zone_middle'])
        # Below lower: blue
        p.fillRect(QRectF(0, y_lower, W, H - y_lower), WAVE['zone_lower'])

    @staticmethod
    def _polyline(ys) -> QPolygonF:
        """画面の列ごとの y を折れ線にする。

        描くときは _draw_wave_line を使う。
        """
        return QPolygonF([QPointF(float(x), float(y)) for x, y in enumerate(ys)])

    @staticmethod
    def _draw_wave_line(p: QPainter, line: QPolygonF, color, dashed: bool = False) -> None:
        """ギザギザの多い線を速く描く。

        Qt は 1 画素より太い線を、ギザギザが多いと 1 回数百 ms かけて描く（Retina で顕著）。
        1 画素の線（cosmetic）なら数 ms なので、Retina では半画素ずらして 2 本重ね、
        太さ 1 の見た目にする（2026-12-14 に測定、NOTES.md）。
        """
        pen = QPen(QColor(color))
        pen.setWidthF(1.0)
        pen.setCosmetic(True)
        if dashed:
            pen.setStyle(Qt.PenStyle.DashLine)
        p.setPen(pen)
        p.drawPolyline(line)
        if p.device().devicePixelRatioF() >= 1.5:
            p.translate(0.0, 0.5)
            p.drawPolyline(line)
            p.translate(0.0, -0.5)

    @staticmethod
    def _fill_waveform(p: QPainter, outline: QPolygonF, W: int, H: int,
                       fill=None, edge=WAVE['outline']):
        """波形の塗りと縁の線（edge が None なら縁は描かない）。

        塗りは numpy で画像にして貼る。ギザギザの多い多角形を QPainter で塗ると、
        1 回 100ms 以上かかる（2026-12-14 に測定、NOTES.md）。
        """
        ratio = p.device().devicePixelRatioF()
        w, h = max(int(W * ratio), 1), max(int(H * ratio), 1)
        ys = np.array([pt.y() for pt in outline], dtype=np.float32)
        col_y = np.interp(np.arange(w) / ratio, np.arange(len(ys)), ys) * ratio
        mask = np.arange(h, dtype=np.float32)[:, None] >= col_y[None, :]
        c = QColor(fill if fill is not None else WAVE['fill'])
        a = c.alpha()
        argb = (a << 24) | ((c.red() * a // 255) << 16) | ((c.green() * a // 255) << 8) | (c.blue() * a // 255)
        pixels = np.where(mask, np.uint32(argb), np.uint32(0))
        img = QImage(pixels.data, w, h, w * 4, QImage.Format.Format_ARGB32_Premultiplied)
        img.setDevicePixelRatio(ratio)
        p.drawImage(QRectF(0, 0, W, H), img)  # pixels は描き終わるまで生かしておく

        if edge is not None:
            WaveformWidget._draw_wave_line(p, outline, edge)

    def _draw_original_fill(self, p: QPainter, W: int, H: int):
        """調整前の波形を灰色で塗る。上に調整後の青を重ねるので、下げた分だけ灰色が見える。"""
        _, rms, _ = self._columns(W)
        self._fill_waveform(p, self._polyline(self._db_to_y(rms)), W, H,
                            fill=WAVE['original_fill'], edge=None)

    @staticmethod
    def _draw_clipping(p: QPainter, clipped: list[float]):
        # 音割れする位置は上端に赤で示す
        for x in clipped:
            p.fillRect(QRectF(x, 0, 1, 7), QColor(WAVE['clip']))

    def _draw_threshold_lines(self, p: QPainter, W: int, H: int):
        font = QFont('Helvetica', 9)
        p.setFont(font)

        for db, color_hex, label in [
            (self._upper_threshold, WAVE['upper'], f'上限 {self._upper_threshold:.0f} dB'),
            (self._lower_threshold, WAVE['lower'], f'下限 {self._lower_threshold:.0f} dB'),
        ]:
            y = self._db_to_y(db)
            pen = QPen(QColor(color_hex))
            pen.setWidthF(1.5)
            pen.setStyle(Qt.PenStyle.DashLine)
            p.setPen(pen)
            p.drawLine(QPointF(0, y), QPointF(W, y))

            self._label(p, QRectF(36, y - 16, 150, 14), label, color_hex)

    def _draw_gain_scale(self, p: QPainter, W: int, H: int):
        # 増減なし（0 dB）の基準線とゲインの目盛り
        p.setFont(QFont('Helvetica', 9))
        for gain in GAIN_TICKS:
            y = min(max(self._gain_to_y(gain), 7.0), H - 21.0)  # 上下の端で切れないように
            text = f'{gain:+d}' if gain else '±0'
            self._label(p, QRectF(4, y - 7, 30, 14), text, WAVE['gain_label'])
        pen = QPen(WAVE['gain_zero'])
        pen.setStyle(Qt.PenStyle.DotLine)
        p.setPen(pen)
        y0 = self._gain_to_y(0.0)
        p.drawLine(QPointF(0, y0), QPointF(W, y0))

    def _draw_envelope_line(self, p: QPainter):
        path = QPainterPath()
        for i, (t, gain) in enumerate(self._envelope.get_points()):
            pos = QPointF(self._time_to_x(t), self._gain_to_y(gain))
            if i == 0:
                path.moveTo(pos)
            else:
                path.lineTo(pos)
        pen = QPen(WAVE['envelope'])
        pen.setWidthF(2.0)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)

    def _draw_points(self, p: QPainter, W: int):
        p.setFont(QFont('Helvetica', 9))
        for i, (t, gain) in enumerate(self._envelope.get_points()):
            pos = self._point_pos(t, gain)
            x, y = pos.x(), pos.y()
            if x < -HIT_RADIUS or x > W + HIT_RADIUS:
                continue
            is_hover = (i == self._hover_idx)
            is_drag = (i == self._dragging_idx)

            r = CTRL_POINT_RADIUS + (2 if (is_hover or is_drag) else 0)
            p.setBrush(QBrush(QColor(WAVE['point_drag'] if is_drag else WAVE['point'])))
            p.setPen(QPen(QColor(WAVE['point_border']), 1.2))
            p.drawEllipse(pos, r, r)

            if is_hover or is_drag:
                p.setPen(QColor(WAVE['point_text']))
                p.drawText(QRectF(min(x + 12, W - 110), max(y - 22, 2), 110, 14),
                           Qt.AlignmentFlag.AlignLeft, f'{gain:+.1f} dB  {format_ruler(t, 0.01)}')

    def _draw_playhead(self, p: QPainter, W: int, H: int):
        x = self._time_to_x(self._playhead)
        pen = QPen(QColor(WAVE['playhead']))
        pen.setWidthF(1.2)
        p.setPen(pen)
        p.drawLine(QPointF(x, 0), QPointF(x, H))

        # Triangle handle at top
        p.setBrush(QBrush(QColor(WAVE['playhead'])))
        p.setPen(Qt.PenStyle.NoPen)
        tri = QPainterPath()
        tri.moveTo(x - 5, 0)
        tri.lineTo(x + 5, 0)
        tri.lineTo(x, 9)
        tri.closeSubpath()
        p.fillPath(tri, QColor(WAVE['playhead']))

    # ------------------------------------------------------------------
    # Mouse events
    # ------------------------------------------------------------------

    def mousePressEvent(self, event):
        if self._envelope is None:
            return
        pos = event.position()

        if event.button() == Qt.MouseButton.RightButton:
            self._try_remove_point(pos)
            return
        if event.button() != Qt.MouseButton.LeftButton:
            return

        if pos.y() >= self.height() - RULER_HEIGHT:
            # 下の時間の目盛りは、どちらのモードでもクリックで再生位置へ移動する
            self.seek_requested.emit(self._x_to_time(pos.x()))
            return

        if self._mode == MODE_DRAG:
            # 点はまだ作らない。縦に動かしたら作り、動かさずに離したら再生位置の移動にする
            self._press_pos = pos
            self._drag_moved = False
            self._before_press = self._envelope.get_points()
            self._dragging_idx = self._find_point_at(pos)
            if self._dragging_idx >= 0:
                self._press_gain = self._before_press[self._dragging_idx][1]
            self.update()
            return

        idx = self._find_point_at(pos)
        self._point_added = idx < 0
        if idx < 0:
            idx = self._envelope.add_point(self._x_to_time(pos.x()), self._y_to_gain(pos.y()))
            self._applied = None
        self._dragging_idx = idx
        self.update()

    def mouseMoveEvent(self, event):
        if self._envelope is None:
            return
        pos = event.position()

        if self._press_pos is not None:
            self._drag_waveform(pos)
        elif self._mode == MODE_LINE and self._dragging_idx >= 0:
            self._envelope.move_point(self._dragging_idx, self._x_to_time(pos.x()),
                                      self._y_to_gain(pos.y()))
            self.refresh_envelope()
        else:
            on_ruler = pos.y() >= self.height() - RULER_HEIGHT
            if on_ruler != self._on_ruler:
                self._on_ruler = on_ruler
                self.setCursor(Qt.CursorShape.PointingHandCursor if on_ruler else
                               Qt.CursorShape.SizeVerCursor if self._mode == MODE_DRAG else
                               Qt.CursorShape.CrossCursor)
            if on_ruler:
                return
            new_hover = self._find_point_at(pos)
            if new_hover != self._hover_idx:
                self._hover_idx = new_hover
                if self._mode == MODE_LINE:
                    self.setCursor(Qt.CursorShape.OpenHandCursor if new_hover >= 0
                                   else Qt.CursorShape.CrossCursor)
                self.update()

    def mouseReleaseEvent(self, event):
        if self._press_pos is not None:
            if not self._drag_moved:
                self.seek_requested.emit(self._x_to_time(self._press_pos.x()))
            elif self._envelope.get_points()[self._dragging_idx][1] == self._press_gain:
                # 動かして元の高さへ戻した: 作った点も残さない
                self._envelope.set_points(self._before_press)
                self.refresh_envelope()
            else:
                added = len(self._envelope.get_points()) > len(self._before_press)
                self.envelope_committed.emit(
                    self._describe('音量を変更' if added else '点を動かす', self._dragging_idx))
            self._end_press()
            self.update()
        elif self._dragging_idx >= 0:
            label = self._describe('点を追加' if self._point_added else '点を動かす', self._dragging_idx)
            self._dragging_idx = -1
            self.envelope_committed.emit(label)
            self.update()

    def _describe(self, action: str, idx: int) -> str:
        t, gain = self._envelope.get_points()[idx]
        return f'{action} {gain:+.1f} dB（{format_ruler(t, 0.01)}）'

    def _drag_waveform(self, pos: QPointF) -> None:
        """ドラッグ編集: つまんだ所の波形がマウスに付いてくるようにゲインを変える。"""
        dy = self._press_pos.y() - pos.y()
        if not self._drag_moved:
            if abs(dy) < DRAG_START_PX:
                return
            self._drag_moved = True
            if self._dragging_idx < 0:
                self._dragging_idx = self._add_grab_point(self._x_to_time(self._press_pos.x()))
        db_per_px = (DB_MAX - DB_MIN) / self.height()
        t = self._envelope.get_points()[self._dragging_idx][0]
        self._envelope.move_point(self._dragging_idx, t, snap_gain(self._press_gain + dy * db_per_px))
        self.refresh_envelope()

    def _add_grab_point(self, t: float) -> int:
        """つまんだ位置に点を置く。離れた所の音量が変わらないよう、左右にも点を置く。"""
        span = self._view_end - self._view_start
        w = ANCHOR_PX / self.width() * span
        times = [p[0] for p in self._envelope.get_points()]
        for anchor, lo, hi in [(t - w, t - w, t), (t + w, t, t + w)]:
            inside = any(lo < pt < hi for pt in times)
            if 0.0 < anchor < self._duration and not inside:
                self._envelope.add_point(anchor, self._envelope.gain_db_at(anchor))
        self._press_gain = self._envelope.gain_db_at(t)
        return self._envelope.add_point(t, self._press_gain)

    def _end_press(self) -> None:
        self._press_pos = None
        self._drag_moved = False
        self._dragging_idx = -1

    def wheelEvent(self, event):
        if self._duration <= 0:
            return
        delta = event.angleDelta()
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:  # macOS では ⌘
            self.zoom(1.002 ** delta.y(), self._x_to_time(event.position().x()))
        else:
            span = self._view_end - self._view_start
            amount = delta.x() if abs(delta.x()) > abs(delta.y()) else delta.y()
            self.set_view(self._view_start - amount / 1200 * span, span)

    def event(self, event):
        # トラックパッドのピンチで拡大縮小
        if (event.type() == QEvent.Type.NativeGesture
                and event.gestureType() == Qt.NativeGestureType.ZoomNativeGesture):
            self.zoom(max(0.1, 1.0 + event.value()), self._x_to_time(event.position().x()))
            return True
        return super().event(event)

    def _find_point_at(self, pos: QPointF) -> int:
        if self._envelope is None or self._view_end <= self._view_start:
            return -1
        best, best_dist = -1, HIT_RADIUS
        for i, (t, gain) in enumerate(self._envelope.get_points()):
            pt = self._point_pos(t, gain)
            dist = ((pos.x() - pt.x()) ** 2 + (pos.y() - pt.y()) ** 2) ** 0.5
            if dist <= best_dist:
                best, best_dist = i, dist
        return best

    def _try_remove_point(self, pos: QPointF) -> None:
        idx = self._find_point_at(pos)
        if idx >= 0:
            t = self._envelope.get_points()[idx][0]
            self._envelope.remove_point(idx)
            self._hover_idx = -1
            self.envelope_committed.emit(f'点を削除（{format_ruler(t, 0.01)}）')
            self.refresh_envelope()
