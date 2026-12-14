import html
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QPushButton, QButtonGroup, QLabel, QDoubleSpinBox, QCheckBox,
    QFileDialog, QFrame, QMenu, QMessageBox, QWidgetAction,
    QStatusBar, QProgressBar, QScrollBar, QListWidget, QListWidgetItem,
)
from PyQt6.QtCore import Qt, QEvent, QTimer, pyqtSlot
from PyQt6.QtGui import QAction, QColor, QKeySequence, QShortcut

from app_info import APP_NAME, COPYRIGHT_HOLDER, FFMPEG_NOTICE, SOURCE_URL, VERSION
from audio.analyzer import quiet_change_time
from audio.envelope import GAIN_MAX_DB, GAIN_MIN_DB, Envelope
from audio.loader import SUPPORTED_AUDIO, SUPPORTED_VIDEO
from audio.player import Player, PlayerError
from utils import edit_store
from utils.exporter import AUDIO_OUTPUTS
from utils.history import EditHistory
from ui.waveform_widget import FADE_MAX_SEC, MODE_DRAG, MODE_LINE, WaveformWidget, format_ruler
from ui.theme import build_style
from ui.transport import TransportBar
from ui.workers import ExportWorker, LoadedFile, LoadWorker


def licenses_dir() -> Path | None:
    """同梱のライセンス文書のフォルダ。開発時はビルドで集めたものを使う。"""
    if getattr(sys, 'frozen', False):
        path = Path(sys._MEIPASS) / 'licenses'
    else:
        path = Path(__file__).resolve().parent.parent / 'third_party' / 'licenses'
    return path if path.is_dir() else None


CLIP_WARN_SEC = 0.05
HISTORY_MAX = 100

_COMMON_HINTS = (
    '• 上端の赤 → 音割れの位置\n'
    '• ⌘+スクロール、ピンチ\n  → 拡大縮小\n'
    '• スペース → 再生/一時停止'
)
HINTS = {
    MODE_DRAG: (
        '• 波形を上下にドラッグ\n  → その部分の音量を変更\n'
        '• 点をドラッグ → 再調整\n'
        '• クリック → 再生位置へ\n'
        '• 右クリック → 点を削除\n'
        '• 灰色と点線 → 調整前の波形\n'
        + _COMMON_HINTS
    ),
    MODE_LINE: (
        '• クリック → 点を追加\n'
        '• 下の目盛りをクリック\n  → 再生位置へ\n'
        '• 点をドラッグ → 音量を調整\n'
        '• 右クリック → 点を削除\n'
        '• オレンジの線 → 音量の増減\n'
        '• 青 → 調整後の波形\n'
        '• 灰色と点線 → 調整前の波形\n'
        + _COMMON_HINTS
    ),
}


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.resize(1100, 720)

        self._file: LoadedFile | None = None
        self._duration: float = 0.0
        self._envelope: Envelope | None = None
        self._player = Player()
        self._worker: LoadWorker | ExportWorker | None = None
        self._history = EditHistory(HISTORY_MAX)
        # 最後に書き出した調整。None は、このファイルをまだ書き出していないこと
        self._exported_points: list[tuple[float, float]] | None = None
        self._exported_path: str | None = None
        self._autosaved_at: datetime | None = None
        self._autosave_failed = False

        self.setAcceptDrops(True)

        self._build_ui()
        self._connect_signals()

        # Timer to poll playback position
        self._pos_timer = QTimer(self)
        self._pos_timer.setInterval(50)
        self._pos_timer.timeout.connect(self._on_pos_timer)

    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------

    def _build_ui(self):
        self._build_menu()

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # 時刻の欄（再生のボタンは上のツールバーに並べる）
        self._transport = TransportBar()

        # Toolbar
        toolbar = self._build_toolbar()
        root.addWidget(toolbar)
        root.addWidget(self._build_level_bar())

        # 左にトラックの欄、右に波形
        main = QHBoxLayout()
        main.setContentsMargins(0, 0, 0, 0)
        main.setSpacing(0)

        self._waveform = WaveformWidget()
        self._scroll = QScrollBar(Qt.Orientation.Horizontal)
        self._scroll.hide()
        wave_area = QWidget()
        wave_layout = QVBoxLayout(wave_area)
        wave_layout.setContentsMargins(0, 0, 0, 0)
        wave_layout.setSpacing(0)
        wave_layout.addWidget(self._waveform, stretch=1)
        wave_layout.addWidget(self._scroll)

        main.addWidget(self._build_side_panel())
        main.addWidget(wave_area, stretch=1)
        root.addLayout(main, stretch=1)

        root.addWidget(self._transport)

        # Status bar
        self._status = QStatusBar()
        self.setStatusBar(self._status)
        self._progress = QProgressBar()
        self._progress.setFixedWidth(160)
        self._progress.setTextVisible(False)
        self._progress.hide()
        self._status.addPermanentWidget(self._progress)
        self._status.showMessage('ファイルを開くか、ここへドラッグしてください')

        self.setStyleSheet(build_style())

    def _build_menu(self):
        menu = self.menuBar()
        file_menu = menu.addMenu('ファイル')

        open_act = QAction('開く...', self)
        open_act.setShortcut(QKeySequence.StandardKey.Open)
        open_act.triggered.connect(self._open_file)
        file_menu.addAction(open_act)

        file_menu.addSeparator()

        save_act = QAction('編集内容を保存', self)
        save_act.setShortcut(QKeySequence.StandardKey.Save)
        save_act.triggered.connect(self._save_now)
        file_menu.addAction(save_act)

        export_act = QAction('新しいファイルに書き出す...', self)
        export_act.setShortcut(QKeySequence('Ctrl+E'))
        export_act.triggered.connect(self._export_file)
        file_menu.addAction(export_act)

        file_menu.addSeparator()

        quit_act = QAction('終了', self)
        quit_act.setShortcut(QKeySequence.StandardKey.Quit)
        quit_act.triggered.connect(self.close)
        file_menu.addAction(quit_act)

        edit_menu = menu.addMenu('編集')
        self._undo_act = QAction('取り消す', self)
        self._undo_act.setShortcut(QKeySequence.StandardKey.Undo)
        self._undo_act.triggered.connect(self._undo)
        edit_menu.addAction(self._undo_act)

        self._redo_act = QAction('やり直す', self)
        self._redo_act.setShortcut(QKeySequence.StandardKey.Redo)
        self._redo_act.triggered.connect(self._redo)
        edit_menu.addAction(self._redo_act)

        edit_menu.addSeparator()
        reset_act = QAction('編集内容をすべて消去', self)
        reset_act.triggered.connect(self._reset_envelope)
        edit_menu.addAction(reset_act)

        view_menu = menu.addMenu('表示')
        for label, key, slot in [
            ('拡大', 'Ctrl+=', lambda: self._zoom(2.0)),
            ('縮小', 'Ctrl+-', lambda: self._zoom(0.5)),
            ('全体を表示', 'Ctrl+0', self._waveform_show_all),
        ]:
            act = QAction(label, self)
            act.setShortcut(QKeySequence(key))
            act.triggered.connect(slot)
            view_menu.addAction(act)

        help_menu = menu.addMenu('ヘルプ')
        how_act = QAction('保存のしくみ', self)
        how_act.triggered.connect(self._show_save_help)
        help_menu.addAction(how_act)
        about_act = QAction(f'{APP_NAME}について', self)
        about_act.setMenuRole(QAction.MenuRole.AboutRole)
        about_act.triggered.connect(self._show_about)
        help_menu.addAction(about_act)

        space = QShortcut(QKeySequence(Qt.Key.Key_Space), self, self._toggle_play)
        space.setAutoRepeat(False)  # 押し続けても再生と停止を繰り返さない

    def _build_toolbar(self) -> QWidget:
        bar = QWidget()
        bar.setObjectName('toolbar')
        bar.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        bar.setFixedHeight(46)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(10, 4, 10, 4)
        layout.setSpacing(8)

        open_btn = QPushButton('ファイルを開く')
        open_btn.clicked.connect(self._open_file)

        export_btn = QPushButton('新しいファイルに書き出す')
        export_btn.setToolTip('調整した音声を、元とは別のファイルとして作ります（⌘E）。元のファイルは変更しません')
        export_btn.setObjectName('primaryBtn')
        export_btn.clicked.connect(self._export_file)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.VLine)
        sep.setStyleSheet('color:#c4c4c4;')

        self._drag_btn = QPushButton('ドラッグ編集')
        self._drag_btn.setToolTip('波形をつまんで上下に動かし、その部分の音量を変えます')
        self._line_btn = QPushButton('ライン編集')
        self._line_btn.setToolTip('音量の線に点を打ち、点を動かして音量を変えます')
        self._mode_group = QButtonGroup(self)
        # 2つで1組の切り替えに見えるよう、間を詰めて並べる
        modes = QHBoxLayout()
        modes.setSpacing(0)
        for btn, mode, name in [(self._drag_btn, MODE_DRAG, 'segLeft'),
                                (self._line_btn, MODE_LINE, 'segRight')]:
            btn.setObjectName(name)
            btn.setCheckable(True)
            modes.addWidget(btn)
            btn.clicked.connect(lambda _=False, m=mode: self._set_mode(m))
            self._mode_group.addButton(btn)
        self._line_btn.setChecked(True)  # 初めてでもわかりやすいライン編集から始める


        sep2 = QFrame()
        sep2.setFrameShape(QFrame.Shape.VLine)
        sep2.setStyleSheet('color:#c4c4c4;')

        threshold_tip = '波形の背景の色分けに使う目安です。音は変わりません'
        threshold_label_up = QLabel('上限')
        self._upper_spin = QDoubleSpinBox()
        self._upper_spin.setRange(-64.0, 0.0)
        self._upper_spin.setValue(-6.0)
        self._upper_spin.setSuffix(' dB')
        self._upper_spin.setDecimals(1)
        self._upper_spin.setFixedWidth(84)

        threshold_label_lo = QLabel('下限')
        self._lower_spin = QDoubleSpinBox()
        self._lower_spin.setRange(-64.0, 0.0)
        self._lower_spin.setValue(-40.0)
        self._lower_spin.setSuffix(' dB')
        self._lower_spin.setDecimals(1)
        self._lower_spin.setFixedWidth(84)
        for spin in [self._upper_spin, self._lower_spin]:
            spin.setToolTip(threshold_tip)
            spin.installEventFilter(self)  # 入力欄にカーソルがあってもスペースで再生する

        zoom_btns = []
        for label, tip, slot in [
            ('－', '縮小（⌘-）', lambda: self._zoom(0.5)),
            ('＋', '拡大（⌘=）', lambda: self._zoom(2.0)),
            ('全体', '全体を表示（⌘0）', self._waveform_show_all),
        ]:
            btn = QPushButton(label)
            btn.setToolTip(tip)
            btn.clicked.connect(slot)
            zoom_btns.append(btn)
        self._zoom_out_btn, self._zoom_in_btn, self._show_all_btn = zoom_btns

        more_btn = self._build_more_button(threshold_label_up, threshold_label_lo)

        for b in [open_btn, export_btn, self._drag_btn, self._line_btn, more_btn, *zoom_btns]:
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # スペースキーを再生に使うため

        mode_label = QLabel('編集')
        mode_label.setObjectName('groupLabel')
        view_label = QLabel('表示')
        view_label.setObjectName('groupLabel')

        transport = QHBoxLayout()
        transport.setSpacing(2)
        for b in self._transport.buttons():
            transport.addWidget(b)
        sep3 = QFrame()
        sep3.setFrameShape(QFrame.Shape.VLine)
        sep3.setStyleSheet('color:#c4c4c4;')

        layout.addLayout(transport)
        layout.addWidget(sep)
        layout.addWidget(mode_label)
        layout.addLayout(modes)
        layout.addWidget(sep2)
        layout.addWidget(view_label)
        for b in zoom_btns:
            layout.addWidget(b)
        layout.addStretch()
        layout.addWidget(more_btn)
        layout.addWidget(sep3)
        layout.addWidget(open_btn)
        layout.addWidget(export_btn)
        self._toolbar = bar
        return bar

    def _build_more_button(self, label_up: QLabel, label_lo: QLabel) -> QPushButton:
        """ふだんは使わない操作をまとめた「その他」のプルダウン。"""
        btn = QPushButton('その他')
        btn.setObjectName('moreBtn')
        btn.setToolTip('編集内容の消去、目安の線の設定など')
        menu = QMenu(btn)

        self._clear_act = QAction('編集内容をすべて消去', self)
        self._clear_act.setToolTip('音量の調整をすべて消して元の音量に戻します（⌘Z で取り消せます）')
        self._clear_act.triggered.connect(self._reset_envelope)
        menu.addAction(self._clear_act)
        menu.addSeparator()

        # 目安の線（背景の色分け）の設定。プルダウンの中で直接数字を変えられる
        box = QWidget()
        row = QHBoxLayout(box)
        row.setContentsMargins(12, 4, 12, 4)
        row.setSpacing(6)
        title = QLabel('目安の線')
        title.setToolTip(self._upper_spin.toolTip())
        for w in [title, label_up, self._upper_spin, label_lo, self._lower_spin]:
            row.addWidget(w)
        threshold_act = QWidgetAction(menu)
        threshold_act.setDefaultWidget(box)
        menu.addAction(threshold_act)
        menu.addSeparator()

        how_act = QAction('保存のしくみ', self)
        how_act.triggered.connect(self._show_save_help)
        menu.addAction(how_act)
        btn.setMenu(menu)
        self._more_menu = menu
        return btn

    def _build_level_bar(self) -> QWidget:
        """再生位置から先の音量を数値で変える欄。"""
        bar = QWidget()
        bar.setObjectName('levelBar')
        bar.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        bar.setFixedHeight(38)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(10, 3, 10, 3)
        layout.setSpacing(8)

        title = QLabel('再生位置から')
        title.setObjectName('groupLabel')
        self._level_time = QLabel('0:00.00')
        self._level_time.setObjectName('levelTime')

        self._level_spin = QDoubleSpinBox()
        self._level_spin.setRange(GAIN_MIN_DB, GAIN_MAX_DB)
        self._level_spin.setDecimals(1)
        self._level_spin.setSingleStep(1.0)
        self._level_spin.setSuffix(' dB')
        self._level_spin.setFixedWidth(90)
        self._level_spin.setKeyboardTracking(False)
        self._level_spin.setToolTip('再生位置の音量の増減。数字を変えて「この音量にする」を押すと、'
                                    '再生位置から次の変わり目までの音量が変わります')
        self._level_spin.installEventFilter(self)

        self._level_btn = QPushButton('この音量にする')
        self._level_btn.setObjectName('primaryBtn')
        self._level_btn.setToolTip('再生位置から次の変わり目まで（なければ最後まで）の音量を変えます')
        self._level_btn.clicked.connect(self._apply_level)
        self._level_spin.lineEdit().returnPressed.connect(self._apply_level)

        fade_label = QLabel('フェード')
        fade_label.setToolTip('音量を急に変えず、少しずつ切り替えること。その長さを秒で指定します')
        self._fade_spin = QDoubleSpinBox()
        self._fade_spin.setRange(0.0, FADE_MAX_SEC)
        self._fade_spin.setDecimals(2)
        self._fade_spin.setSingleStep(0.05)
        self._fade_spin.setValue(0.2)
        self._fade_spin.setSuffix(' 秒')
        self._fade_spin.setFixedWidth(84)
        self._fade_spin.setToolTip('音量を切り替えるのにかける時間。0 にすると瞬時に切り替えます。'
                                   '切り替わる区間は波形の上にオレンジの帯で出ます')
        self._fade_spin.installEventFilter(self)
        fade_note = QLabel('音量を少しずつ切り替える時間')
        fade_note.setObjectName('groupLabel')

        self._quiet_check = QCheckBox('静かな所で切り替える')
        self._quiet_check.setChecked(True)
        self._quiet_check.setToolTip('再生位置より前の 1 秒以内で、いちばん音の小さい所で音量を切り替えます。'
                                     '話の切れ目などで変わるので目立ちにくくなります')
        for w in [self._level_btn, self._quiet_check]:
            w.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        self._level_spin.valueChanged.connect(self._update_fade_preview)
        self._fade_spin.valueChanged.connect(self._update_fade_preview)
        self._quiet_check.toggled.connect(self._update_fade_preview)

        for w in [title, self._level_time, self._level_spin, self._level_btn,
                  fade_label, self._fade_spin, fade_note, self._quiet_check]:
            layout.addWidget(w)
        layout.addStretch()
        self._level_bar = bar
        bar.setEnabled(False)
        return bar

    def _sync_level(self) -> None:
        """再生位置の時刻と音量を欄に出す。入力中の数字は上書きしない。"""
        t = self._waveform.playhead()
        self._level_time.setText(format_ruler(t, 0.01))
        if self._envelope is not None and not self._level_spin.hasFocus():
            self._level_spin.blockSignals(True)
            self._level_spin.setValue(round(self._envelope.gain_db_at(t), 1))
            self._level_spin.blockSignals(False)
        self._update_fade_preview()

    def _planned_change(self) -> tuple[float, float]:
        """「この音量にする」で切り替えを終える時刻と、フェードの長さ。"""
        t = self._waveform.playhead()
        fade = self._fade_spin.value()
        if self._quiet_check.isChecked() and fade > 0 and self._file is not None:
            t = quiet_change_time(self._file.times, self._file.rms_db, t, fade)
        return t, fade

    def _update_fade_preview(self, *_) -> None:
        """音量の数字を変えたか、フェードの欄を触っている間だけ、切り替わる区間を波形に出す。"""
        if self._envelope is None:
            return
        t = self._waveform.playhead()
        pending = abs(self._level_spin.value() - round(self._envelope.gain_db_at(t), 1)) >= 0.05
        if pending or self._fade_spin.hasFocus():
            end, fade = self._planned_change()
            self._waveform.set_fade_preview((max(end - fade, 0.0), end))
        else:
            self._waveform.set_fade_preview(None)

    @pyqtSlot()
    def _apply_level(self) -> None:
        if self._envelope is None:
            return
        self._level_spin.interpretText()
        t = self._waveform.playhead()
        gain = self._level_spin.value()
        end, fade = self._planned_change()
        change_at = None if end == t else end
        self._envelope.set_level_from(t, gain, fade, change_at)
        self._waveform.refresh_envelope()
        where = format_ruler(t if change_at is None else change_at, 0.01)
        self._on_envelope_committed(f'ここから音量を {gain:+.1f} dB（{where}）')
        self._level_spin.clearFocus()
        self._sync_level()

    def _build_side_panel(self) -> QWidget:
        """左のトラックの欄。ファイルの情報と保存の状態、編集の履歴、操作のヒント。"""
        panel = QWidget()
        panel.setObjectName('trackPanel')
        panel.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        panel.setFixedWidth(220)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(6)

        self._info_label = QLabel('—')
        self._info_label.setStyleSheet('color:#555; font-size:11px;')
        self._info_label.setMinimumHeight(48)  # 3行
        self._save_label = QLabel()
        self._save_label.setObjectName('saveStatus')
        self._save_label.setStyleSheet('font-size:11px;')
        self._save_label.setMinimumHeight(54)  # 3行。履歴の欄に押しつぶされないように
        how_btn = QPushButton('保存のしくみ')
        how_btn.setObjectName('linkBtn')
        how_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        how_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        how_btn.clicked.connect(self._show_save_help)
        layout.addWidget(self._info_label)
        layout.addWidget(self._save_label)
        layout.addWidget(how_btn, alignment=Qt.AlignmentFlag.AlignLeft)
        self._update_save_status()

        layout.addWidget(self._build_history_panel(), stretch=1)

        self._hint = QLabel(HINTS[MODE_LINE])
        self._hint.setStyleSheet('color:#6a6a6a; font-size:11px;')
        self._hint.setWordWrap(True)
        title = QLabel('操作方法')
        title.setObjectName('sectionTitle')
        layout.addWidget(title)
        layout.addWidget(self._hint)
        return panel

    def _build_history_panel(self) -> QWidget:
        group = QWidget()
        layout = QVBoxLayout(group)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        title = QLabel('編集の履歴')
        title.setObjectName('sectionTitle')
        layout.addWidget(title)

        buttons = QHBoxLayout()
        buttons.setSpacing(6)
        self._undo_btn = QPushButton('← 戻る')
        self._undo_btn.setToolTip('1つ前の状態へ戻ります（⌘Z）')
        self._undo_btn.clicked.connect(self._undo)
        self._redo_btn = QPushButton('進む →')
        self._redo_btn.setToolTip('戻した操作をやり直します（⇧⌘Z）')
        self._redo_btn.clicked.connect(self._redo)
        for b in [self._undo_btn, self._redo_btn]:
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # スペースキーを再生に使うため
            b.setEnabled(False)
            buttons.addWidget(b)
        layout.addLayout(buttons)

        self._history_list = QListWidget()
        self._history_list.setObjectName('historyList')
        self._history_list.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._history_list.setMinimumHeight(90)
        self._history_list.setWordWrap(True)
        self._history_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._history_list.setToolTip('項目を押すと、その時点まで戻ります')
        self._history_list.itemClicked.connect(
            lambda item: self._go_to_history(self._history_list.row(item)))
        layout.addWidget(self._history_list)
        return group

    def _connect_signals(self):
        self._waveform.envelope_committed.connect(self._on_envelope_committed)
        self._waveform.seek_requested.connect(self._seek)
        self._waveform.view_changed.connect(self._on_view_changed)
        self._scroll.valueChanged.connect(self._on_scroll)

        self._transport.play_pause_toggled.connect(self._toggle_play)
        self._transport.stop_requested.connect(self._stop)
        self._transport.seek_requested.connect(self._on_transport_seek)

        self._upper_spin.valueChanged.connect(self._on_threshold_changed)
        self._lower_spin.valueChanged.connect(self._on_threshold_changed)


    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------

    @pyqtSlot()
    def _open_file(self):
        exts = sorted(SUPPORTED_AUDIO | SUPPORTED_VIDEO)
        audio_filter = f'Audio/Video Files ({" ".join("*" + e for e in exts)});;All Files (*)'
        path, _ = QFileDialog.getOpenFileName(self, 'ファイルを開く', '', audio_filter)
        if path:
            self.load_path(path)

    def load_path(self, path: str) -> None:
        if self._worker is not None:
            return
        self._stop()
        self._set_busy(f'{Path(path).name} を読み込み中...')
        self._worker = LoadWorker(path, self)
        self._worker.loaded.connect(self._on_loaded)
        self._worker.failed.connect(self._on_load_failed)
        self._worker.finished.connect(self._on_worker_finished)
        self._worker.start()

    @pyqtSlot(object)
    def _on_loaded(self, file: LoadedFile):
        self._file = file
        self._duration = file.audio.shape[0] / file.sr

        self._envelope = Envelope(self._duration)
        restored = edit_store.load_points(file.path)
        if restored:
            self._envelope.set_points(restored)
        self._exported_points = None
        self._history.start('前回の編集を復元' if restored else 'ファイルを開く',
                            self._envelope.get_points())
        self._update_history_actions()

        self._waveform.load_waveform(file.times, file.rms_db, file.peak_db,
                                     self._duration, self._envelope)
        self._waveform.set_thresholds(self._upper_spin.value(), self._lower_spin.value())
        self._sync_level()

        self._transport.set_duration(self._duration)
        self._player.load(file.audio, file.sr, self._envelope)

        p = Path(file.path)
        channels = {1: 'モノラル', 2: 'ステレオ'}.get(file.audio.shape[1], f'{file.audio.shape[1]}ch')
        minutes, seconds = divmod(int(round(self._duration)), 60)
        # 横の欄の幅は固定なので、長い名前は途中を省く（全体はツールチップで見られる）
        name = self._info_label.fontMetrics().elidedText(p.name, Qt.TextElideMode.ElideMiddle, 160)
        self._info_label.setText(
            f'<span style="color:#222; font-size:13px; font-weight:bold">{html.escape(name)}</span><br>'
            f'{p.suffix.upper()[1:]}・{channels}・{file.sr / 1000:g} kHz<br>'
            f'{minutes}分{seconds:02d}秒・ピーク {float(file.peak_db.max()):.1f} dB'
        )
        self._info_label.setToolTip(file.path)
        self._exported_path = None
        self._autosaved_at = None
        self._autosave_failed = False
        self._update_save_status()
        self.setWindowTitle(f'{APP_NAME} — {p.name}')
        if restored:
            self._status.showMessage(f'{p.name} を開き、前回の編集内容を復元しました。元のファイルは変更しません')
        else:
            self._status.showMessage(f'{p.name} を開きました。元のファイルは変更しません')
        self._pos_timer.start()

    @pyqtSlot(str)
    def _on_load_failed(self, message: str):
        QMessageBox.critical(self, 'エラー', f'ファイルを読み込めませんでした:\n{message}')
        self._status.showMessage('読み込み失敗')

    @pyqtSlot()
    def _export_file(self):
        if self._file is None or self._envelope is None or self._worker is not None:
            if self._file is None:
                QMessageBox.information(self, '書き出し', 'まずファイルを開いてください。')
            return

        p = Path(self._file.path)
        if self._file.source_type == 'video':
            default_name = p.stem + '_volume_adjusted' + p.suffix
            file_filter = f'Video Files (*{p.suffix});;All Files (*)'
        else:
            ext = p.suffix.lower() if p.suffix.lower() in AUDIO_OUTPUTS else '.wav'
            default_name = p.stem + '_volume_adjusted' + ext
            file_filter = 'Audio Files (*.wav *.flac *.m4a *.mp3);;All Files (*)'

        out_path, _ = QFileDialog.getSaveFileName(
            self, '新しいファイルとして書き出す', str(p.parent / default_name), file_filter
        )
        if not out_path:
            return
        if not Path(out_path).suffix:
            out_path += Path(default_name).suffix

        clipped = self._clipped_seconds()
        if clipped >= CLIP_WARN_SEC:
            answer = QMessageBox.question(
                self, '音割れの確認',
                f'約 {clipped:.1f} 秒分で音量が上がりすぎ、音割れします。\n'
                '波形の上端の赤い位置です。このまま書き出しますか？',
            )
            if answer != QMessageBox.StandardButton.Yes:
                return

        self._set_busy('書き出し中...')
        self._progress.setRange(0, 1000)
        self._worker = ExportWorker(self._file, self._envelope.copy(), out_path, self)
        self._worker.progress.connect(lambda v: self._progress.setValue(int(v * 1000)))
        self._worker.succeeded.connect(lambda path, points=self._envelope.get_points():
                                       self._on_exported(path, points))
        self._worker.failed.connect(self._on_export_failed)
        self._worker.finished.connect(self._on_worker_finished)
        self._worker.start()

    def _on_exported(self, path: str, points: list[tuple[float, float]]) -> None:
        self._exported_points = points
        self._exported_path = path
        self._update_save_status()
        self._status.showMessage(f'書き出し完了: {path}')
        self._show_exported(path)

    def _show_exported(self, path: str) -> None:
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Information)
        box.setWindowTitle('書き出し完了')
        box.setText(f'新しいファイルを作りました。\n{Path(path).name}')
        box.setInformativeText(f'場所: {Path(path).parent}\n\n元のファイルはそのまま残っています。')
        reveal_btn = box.addButton('Finder で表示', QMessageBox.ButtonRole.ActionRole)
        box.addButton('OK', QMessageBox.ButtonRole.AcceptRole)
        box.exec()
        if box.clickedButton() is reveal_btn:
            subprocess.run(['open', '-R', path], check=False)

    # ------------------------------------------------------------------
    # 保存の状態
    # ------------------------------------------------------------------

    def _save_edits(self) -> None:
        """編集内容をアプリ専用の場所へ自動で保存する。元のファイルには書かない。"""
        self._autosave_failed = not edit_store.save_points(self._file.path, self._envelope.get_points())
        if not self._autosave_failed:
            self._autosaved_at = datetime.now()
        self._update_save_status()

    @pyqtSlot()
    def _save_now(self):
        if self._envelope is None:
            return
        self._save_edits()
        if self._autosave_failed:
            self._status.showMessage('編集内容を保存できませんでした')
        else:
            self._status.showMessage('編集内容は自動で保存されています。'
                                     '音声のファイルを作るには「新しいファイルに書き出す」を使います')

    def save_status(self) -> list[tuple[str, str, str]]:
        """（項目、状態、色の種類）の一覧。色は ok / warn / error / muted。"""
        if self._envelope is None:
            return [('元のファイル', '—', 'muted'), ('編集内容', '—', 'muted'), ('書き出し', '—', 'muted')]
        if self._autosave_failed:
            edits = ('保存できません', 'error')
        elif self._envelope.is_flat():
            edits = ('調整なし', 'muted')
        elif self._autosaved_at is not None:
            edits = (f'自動保存済み {self._autosaved_at:%H:%M}', 'ok')
        else:
            edits = ('保存済み（前回の内容）', 'ok')
        if not self.has_unexported_changes():
            export = ('済み', 'ok') if self._exported_path else ('—', 'muted')
        elif self._exported_path:
            export = ('その後に変更あり', 'warn')
        else:
            export = ('まだです', 'warn')
        return [('元のファイル', '変更しません', 'ok'), ('編集内容', *edits), ('書き出し', *export)]

    def _update_save_status(self) -> None:
        colors = {'ok': '#2e8b45', 'warn': '#b26a00', 'error': '#d0302a', 'muted': '#888'}
        rows = ''.join(
            f'<tr><td style="color:#666; padding-right:8px">{name}</td>'
            f'<td style="color:{colors[kind]}">{html.escape(value)}</td></tr>'
            for name, value, kind in self.save_status())
        self._save_label.setText(f'<table cellspacing="0" cellpadding="1">{rows}</table>')
        tips = ['元のファイル: 読み込むだけで、書き換えません',
                '編集内容: このアプリ専用の場所に自動で保存します。次に同じファイルを開くと続きから編集できます']
        if self._exported_path:
            tips.append(f'書き出したファイル: {self._exported_path}')
        self._save_label.setToolTip('\n'.join(tips))

    def save_help_text(self) -> tuple[str, str]:
        return ('このアプリは、元のファイルを書き換えません。', (
            '<b>1. 元のファイル</b><br>'
            '読み込むだけです。変更も削除もしません。<br><br>'
            '<b>2. 編集内容（自動で保存）</b><br>'
            '音量の調整は、操作するたびにこの Mac の中のアプリ専用の場所へ自動で保存されます。'
            '同じファイルをもう一度開くと、続きから編集できます。<br>'
            'これは調整の記録で、音声のファイルではありません。ほかのアプリでは使えません。<br><br>'
            '<b>3. 新しいファイルに書き出す（完成品）</b><br>'
            '調整した音声を、元とは別の新しいファイルとして作ります。'
            'ほかのアプリで使ったり、人に渡したりするのはこのファイルです。'
        ))

    @pyqtSlot()
    def _show_save_help(self):
        title, body = self.save_help_text()
        box = QMessageBox(self)
        box.setWindowTitle('保存のしくみ')
        box.setText(title)
        box.setInformativeText(body)
        box.exec()

    def has_unexported_changes(self) -> bool:
        if self._envelope is None:
            return False
        if self._exported_points is None:
            return not self._envelope.is_flat()
        return self._envelope.get_points() != self._exported_points

    def _confirm_close(self) -> bool:
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle('確認')
        box.setText('書き出していない調整があります。閉じますか？')
        box.setInformativeText('編集内容は自動で保存されているので、次に同じファイルを開くと続きから編集できます。'
                               'ただし、調整した音声のファイルは「新しいファイルに書き出す」まで作られません。')
        close_btn = box.addButton('書き出さずに閉じる', QMessageBox.ButtonRole.DestructiveRole)
        cancel_btn = box.addButton('キャンセル', QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(cancel_btn)
        box.exec()
        return box.clickedButton() is close_btn

    def _clipped_seconds(self) -> float:
        file = self._file
        over = file.peak_db + self._envelope.gain_db_array(file.times) > 0.0
        return float(np.count_nonzero(over)) * (file.times[1] - file.times[0] if len(file.times) > 1 else 0.0)

    @pyqtSlot(str)
    def _on_export_failed(self, message: str):
        QMessageBox.critical(self, 'エラー', f'書き出しに失敗しました:\n{message}')
        self._status.showMessage('書き出し失敗')

    def _set_busy(self, message: str) -> None:
        self._toolbar.setEnabled(False)
        self._level_bar.setEnabled(False)
        self._waveform.setEnabled(False)
        self._progress.setRange(0, 0)
        self._progress.show()
        self._status.showMessage(message)

    @pyqtSlot()
    def _on_worker_finished(self):
        self._worker.deleteLater()
        self._worker = None
        self._toolbar.setEnabled(True)
        self._level_bar.setEnabled(self._envelope is not None)
        self._waveform.setEnabled(True)
        self._progress.hide()

    # ------------------------------------------------------------------
    # Edit history
    # ------------------------------------------------------------------

    @pyqtSlot(str)
    def _on_envelope_committed(self, label: str):
        if self._envelope is None:
            return
        if self._history.push(label, self._envelope.get_points()):
            self._update_history_actions()
        self._save_edits()
        self._sync_level()

    def _go_to_history(self, index: int) -> None:
        points = self._history.go_to(index)
        if points is None:
            return
        self._envelope.set_points(points)
        self._waveform.refresh_envelope()
        self._save_edits()
        self._update_history_actions()
        self._sync_level()

    @pyqtSlot()
    def _undo(self):
        if self._history.can_undo():
            self._go_to_history(self._history.index - 1)

    @pyqtSlot()
    def _redo(self):
        if self._history.can_redo():
            self._go_to_history(self._history.index + 1)

    def _update_history_actions(self) -> None:
        for act, btn, enabled in [(self._undo_act, self._undo_btn, self._history.can_undo()),
                                  (self._redo_act, self._redo_btn, self._history.can_redo())]:
            act.setEnabled(enabled)
            btn.setEnabled(enabled)

        # 今の位置より後ろ（進むで戻れる項目）は薄く表示する
        lst = self._history_list
        lst.clear()
        for i, entry in enumerate(self._history.entries):
            when = f'{entry.time.month}/{entry.time.day} {entry.time:%H:%M:%S}'
            item = QListWidgetItem(f'{entry.label}\n{when}')
            item.setToolTip(f'{entry.label}\n{entry.time:%Y-%m-%d %H:%M:%S}')
            if i > self._history.index:
                item.setForeground(QColor('#b0b0b0'))
            lst.addItem(item)
        if self._history.entries:
            lst.setCurrentRow(self._history.index)
            lst.scrollToItem(lst.currentItem())

    def _set_mode(self, mode: str) -> None:
        self._waveform.set_mode(mode)
        (self._drag_btn if mode == MODE_DRAG else self._line_btn).setChecked(True)
        self._hint.setText(HINTS[mode])

    @pyqtSlot()
    def _reset_envelope(self):
        if self._envelope:
            self._envelope.reset()
            self._waveform.refresh_envelope()
            self._on_envelope_committed('編集内容をすべて消去')
            self._status.showMessage('編集内容をすべて消去しました。⌘Z で元に戻せます')

    @pyqtSlot()
    def _on_threshold_changed(self):
        upper, lower = self._upper_spin.value(), self._lower_spin.value()
        # 上限は常に下限より上にする
        self._upper_spin.setMinimum(lower + 1.0)
        self._lower_spin.setMaximum(upper - 1.0)
        self._waveform.set_thresholds(upper, lower)

    # ------------------------------------------------------------------
    # View
    # ------------------------------------------------------------------

    def _zoom(self, factor: float) -> None:
        # 再生位置が見えていればそこを中心に、見えていなければ画面の中央を中心にする
        start, end = self._waveform._view_start, self._waveform._view_end
        pos = self._player.position_sec
        self._waveform.zoom(factor, pos if start <= pos <= end else None)

    def _waveform_show_all(self):
        if self._duration > 0:
            self._waveform.show_all()

    @pyqtSlot(float, float)
    def _on_view_changed(self, start: float, end: float):
        span = end - start
        zoomed = span < self._duration - 0.001
        self._scroll.setVisible(zoomed)
        self._scroll.blockSignals(True)
        self._scroll.setRange(0, int((self._duration - span) * 1000))
        self._scroll.setPageStep(int(span * 1000))
        self._scroll.setValue(int(start * 1000))
        self._scroll.blockSignals(False)

    @pyqtSlot(int)
    def _on_scroll(self, value: int):
        self._waveform.set_view(value / 1000.0, self._scroll.pageStep() / 1000.0)

    # ------------------------------------------------------------------
    # Transport
    # ------------------------------------------------------------------

    @pyqtSlot()
    def _toggle_play(self):
        if self._file is None:
            return
        if self._player.is_playing:
            self._player.pause()
            self._transport.set_playing(False)
            return
        try:
            self._player.play()
        except PlayerError as e:
            QMessageBox.critical(self, 'エラー', f'再生を開始できませんでした:\n{e}')
            return
        self._transport.set_playing(True)

    @pyqtSlot()
    def _stop(self):
        self._player.stop()
        self._transport.set_playing(False)
        self._transport.update_position(0.0)
        self._waveform.set_playhead(0.0)
        self._sync_level()

    def _seek(self, t: float) -> None:
        self._player.seek(t)
        self._transport.update_position(t)
        self._waveform.set_playhead(t)
        self._sync_level()

    @pyqtSlot(float)
    def _on_transport_seek(self, frac: float):
        self._seek(frac * self._duration)

    @pyqtSlot()
    def _on_pos_timer(self):
        if self._player.poll_finished():
            self._transport.set_playing(False)
        if self._player.is_playing:
            pos = self._player.position_sec
            self._transport.update_position(pos)
            self._waveform.set_playhead(pos, follow=True)
            self._sync_level()

    # ------------------------------------------------------------------
    # About
    # ------------------------------------------------------------------

    def about_text(self) -> str:
        lines = [f'<b>{APP_NAME}</b> {VERSION}']
        if COPYRIGHT_HOLDER:
            lines.append(f'Copyright &copy; 2026 {COPYRIGHT_HOLDER}')
        lines.append('このソフトウェアはフリーソフトウェアです。GNU General Public License v3.0 の'
                     '条件のもとで、再配布や改変ができます。<b>無保証です。</b>')
        lines.append(FFMPEG_NOTICE)
        lines.append('FFmpeg、LAME、Qt、PyQt6、libsndfile など第三者のソフトウェアを含みます。'
                     'ライセンスの全文と各ソフトウェアの表記は「ライセンスを表示」から確認できます。')
        if SOURCE_URL:
            lines.append(f'ソースコード: <a href="{SOURCE_URL}">{SOURCE_URL}</a>')
        return '<br><br>'.join(lines)

    @pyqtSlot()
    def _show_about(self):
        box = QMessageBox(self)
        box.setWindowTitle(f'{APP_NAME}について')
        box.setTextFormat(Qt.TextFormat.RichText)
        box.setText(self.about_text())
        box.setIconPixmap(self.windowIcon().pixmap(64, 64))
        licenses = licenses_dir()
        show = box.addButton('ライセンスを表示', QMessageBox.ButtonRole.ActionRole)
        show.setEnabled(licenses is not None)
        box.addButton(QMessageBox.StandardButton.Ok)
        box.exec()
        if box.clickedButton() is show and licenses is not None:
            subprocess.run(['open', str(licenses)], check=False)

    # ------------------------------------------------------------------
    # Window events
    # ------------------------------------------------------------------

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls() and self._worker is None:
            event.acceptProposedAction()

    def dropEvent(self, event):
        for url in event.mimeData().urls():
            if url.isLocalFile():
                self.load_path(url.toLocalFile())
                break

    def eventFilter(self, obj, event):
        # 数値の入力欄はスペースを自分で使おうとするので、渡さずにショートカットへ回す
        if (event.type() == QEvent.Type.ShortcutOverride and event.key() == Qt.Key.Key_Space
                and event.modifiers() == Qt.KeyboardModifier.NoModifier):
            return True
        if obj is getattr(self, '_fade_spin', None) and event.type() in (QEvent.Type.FocusIn, QEvent.Type.FocusOut):
            QTimer.singleShot(0, self._update_fade_preview)
        return super().eventFilter(obj, event)

    def closeEvent(self, event):
        if self._worker is not None:
            self._status.showMessage('処理が終わるまでお待ちください')
            event.ignore()
            return
        if self.has_unexported_changes() and not self._confirm_close():
            event.ignore()
            return
        self._player.stop()
        event.accept()
