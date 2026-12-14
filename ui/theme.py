"""画面の色。明るいグレーを基調に、波形は青、音量の調整はオレンジで示す。"""
import os
import tempfile

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QColor, QImage, QPainter, QPen, QPolygonF


def rgba(hex_color: str, alpha: int = 255) -> QColor:
    c = QColor(hex_color)
    c.setAlpha(alpha)
    return c


# 波形の表示（ui/waveform_widget.py）
WAVE = {
    'background': '#ffffff',
    'grid': rgba('#000000', 70),         # 目盛りのある線。波形の上に重ねるので半透明
    'grid_minor': rgba('#000000', 34),   # その間の細かい線
    'grid_label': '#7a7a7a',
    'label_bg': rgba('#ffffff', 200),
    'time_label': '#555555',
    'ruler': '#f2f2f2',
    'ruler_line': '#b8b8b8',
    'empty_text': '#8a8a8a',
    'zone_upper': rgba('#d9534f', 22),
    'zone_middle': rgba('#ffffff', 0),
    'zone_lower': rgba('#4a74d9', 0),
    'fill': rgba('#4a6fd6', 210),
    'outline': '#2f4fb8',
    'original': rgba('#3d4452', 210),        # 調整前の波形の縁（点線）
    'original_fill': rgba('#a3aab8', 110),   # 調整前の波形（下げた分が灰色で見える）
    'clip': '#e0322a',
    'upper': '#d9534f',
    'lower': '#d98a1c',
    'gain_label': QColor('#b35f00'),
    'gain_zero': rgba('#c26a00', 110),
    'envelope': rgba('#f08c00', 230),
    'fade': rgba('#f08c00', 38),            # 音量が切り替わっている区間
    'fade_edge': rgba('#f08c00', 120),
    'fade_preview': rgba('#f08c00', 80),    # 「この音量にする」で切り替わる区間（押す前）
    'fade_label': QColor('#9a4f00'),
    'point': '#f5a623',
    'point_drag': '#ffd36b',
    'point_border': '#7a4a00',
    'point_text': '#333333',
    'playhead': '#1f1f1f',
}

STYLE = '''
    QMainWindow, QWidget { background:#ececec; color:#222; }
    QMenuBar { background:#ececec; color:#222; }
    QMenuBar::item:selected { background:#d6d6d6; }
    QMenu { background:#fafafa; color:#222; border:1px solid #bdbdbd; }
    QMenu::item:selected { background:#4a6fd6; color:white; }

    /* ボタンは濃いめの枠で囲み、下の縁を少し濃くして押せる物に見せる */
    QPushButton {
        background:qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #ffffff, stop:1 #f1f1f1);
        color:#222; border:1px solid #8e8e8e; border-bottom-color:#6f6f6f;
        border-radius:4px; padding:3px 10px; font-size:12px;
    }
    QPushButton:hover { background:#ffffff; border-color:#5f5f5f; }
    QPushButton:pressed { background:#d9d9d9; border-color:#5f5f5f; }
    QPushButton:disabled { color:#a8a8a8; border-color:#c8c8c8; background:#f0f0f0; }
    QPushButton:checked {
        background:#d7e3ff; border-color:#3a5cc0; color:#1b3f8f; font-weight:bold;
    }
    QPushButton::menu-indicator {
        image:url(@MENU_ARROW@); width:10px; height:6px;
        subcontrol-origin:padding; subcontrol-position:center right; right:8px;
    }
    QPushButton#moreBtn { padding-right:26px; }
    #toolbar QPushButton, #levelBar QPushButton { min-height:20px; }
    QPushButton#segLeft { border-top-right-radius:0; border-bottom-right-radius:0; }
    QPushButton#segRight { border-top-left-radius:0; border-bottom-left-radius:0; border-left:none; }
    QPushButton#primaryBtn {
        background:#4a6fd6; border-color:#2f4fb8; border-bottom-color:#243f99; color:white;
    }
    QPushButton#primaryBtn:hover { background:#5b80e0; }
    QPushButton#primaryBtn:pressed { background:#3a5cc0; }
    QPushButton#primaryBtn:disabled { background:#a9b8e6; border-color:#8c9ed6; color:#eef1fa; }

    /* 再生のボタン: 四角く大きめに並べる */
    QPushButton#transportBtn {
        min-width:34px; max-width:34px; min-height:30px; max-height:30px;
        padding:0; font-size:15px; background:#f7f7f7;
    }
    QPushButton#transportBtn:hover { background:#ffffff; }
    QPushButton#transportBtn:pressed, QPushButton#playBtn:pressed { background:#d9d9d9; }
    QPushButton#playBtn {
        min-width:40px; max-width:40px; min-height:30px; max-height:30px;
        padding:0; font-size:15px; color:#1e7a3c;
    }

    QCheckBox { spacing:6px; }
    QCheckBox::indicator {
        width:14px; height:14px; border:1px solid #8e8e8e; border-radius:3px; background:white;
    }
    QCheckBox::indicator:hover { border-color:#5f5f5f; }
    QCheckBox::indicator:checked {
        background:#4a6fd6; border-color:#2f4fb8; image:url(@CHECK@);
    }

    QDoubleSpinBox {
        background:white; color:#222; border:1px solid #8e8e8e;
        border-radius:3px; padding:1px 4px;
    }
    QDoubleSpinBox:hover { border-color:#5f5f5f; }
    QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {
        subcontrol-origin:border; width:16px;
        background:#e6e6e6; border-left:1px solid #8e8e8e;
    }
    QDoubleSpinBox::up-button { subcontrol-position:top right;
        border-top-right-radius:3px; border-bottom:1px solid #8e8e8e; }
    QDoubleSpinBox::down-button { subcontrol-position:bottom right;
        border-bottom-right-radius:3px; }
    QDoubleSpinBox::up-button:hover, QDoubleSpinBox::down-button:hover {
        background:#d4d4d4; }
    QDoubleSpinBox::up-button:pressed, QDoubleSpinBox::down-button:pressed {
        background:#c4c4c4; }
    QDoubleSpinBox::up-arrow { image:url(@ARROW_UP@); width:8px; height:5px; }
    QDoubleSpinBox::down-arrow { image:url(@ARROW_DOWN@); width:8px; height:5px; }

    #toolbar { background:#e2e2e2; border-bottom:1px solid #c4c4c4; }
    #levelBar { background:#ececec; border-bottom:1px solid #c4c4c4; }
    #levelBar QLabel, #levelBar QCheckBox { background:transparent; }
    QLabel#levelTime { font-family:"Menlo","Monaco"; color:#333; min-width:70px; }
    #toolbar QLabel, #toolbar QFrame { background:transparent; }
    QLabel#groupLabel { color:#6a6a6a; font-size:11px; }

    /* 左のトラックの欄 */
    #trackPanel { background:#e6e6e6; border-right:1px solid #c4c4c4; }
    #trackPanel QWidget { background:#e6e6e6; }
    QLabel#trackName { font-size:13px; font-weight:bold; color:#222; }
    QLabel#sectionTitle {
        color:#6a6a6a; font-size:11px; padding-top:6px; border-top:1px solid #cfcfcf;
    }
    QPushButton#linkBtn { background:transparent; border:none; color:#3a5cc0; padding:0; font-size:11px; }
    QPushButton#linkBtn:hover { text-decoration:underline; }
    QListWidget#historyList {
        background:white; color:#222; border:1px solid #c4c4c4; font-size:11px;
    }
    QListWidget#historyList::item { padding:3px 4px; border-bottom:1px solid #eeeeee; }
    QListWidget#historyList::item:hover { background:#f0f4ff; }
    QListWidget#historyList::item:selected { background:#d7e3ff; color:#1b3f8f; }

    /* 下の時刻の欄 */
    #timeBar { background:#e2e2e2; border-top:1px solid #c4c4c4; }
    #timeBar QLabel { background:transparent; }
    QLabel#timeReadout {
        background:white; color:#111; border:1px solid #bdbdbd; border-radius:2px;
        font-family:"Menlo","Monaco"; font-size:16px; padding:2px 10px;
    }
    QSlider::groove:horizontal { height:4px; background:#c9c9c9; border-radius:2px; }
    QSlider::sub-page:horizontal { background:#4a6fd6; border-radius:2px; }
    QSlider::handle:horizontal {
        width:12px; height:12px; margin:-5px 0; border-radius:6px;
        background:white; border:1px solid #8a8a8a;
    }

    QScrollBar:horizontal { background:#e6e6e6; height:12px; border-top:1px solid #d0d0d0; }
    QScrollBar::handle:horizontal { background:#b8b8b8; border-radius:4px; min-width:30px; margin:2px; }
    QScrollBar::add-line, QScrollBar::sub-line { width:0; }
    QStatusBar { background:#ececec; color:#555; font-size:11px; }
    QLabel { color:#222; }
'''


def _arrow_images() -> dict[str, str]:
    """入力欄の上下ボタンの三角を画像にして一時フォルダに置く。

    スタイルシートで上下ボタンに色を付けると Qt は三角を描かなくなるため、
    自分で描く。@2x も作り、Retina の画面でもぼやけないようにする。
    """
    folder = os.path.join(tempfile.gettempdir(), 'onryo-hakei-ui')
    os.makedirs(folder, exist_ok=True)
    paths = {}
    for name, up in [('up', True), ('down', False)]:
        for scale, suffix in [(1, ''), (2, '@2x')]:
            w, h = 8 * scale, 5 * scale
            img = QImage(w, h, QImage.Format.Format_ARGB32)
            img.fill(Qt.GlobalColor.transparent)
            p = QPainter(img)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor('#444444'))
            pts = ([QPointF(0, h), QPointF(w, h), QPointF(w / 2, 0)] if up else
                   [QPointF(0, 0), QPointF(w, 0), QPointF(w / 2, h)])
            p.drawPolygon(QPolygonF(pts))
            p.end()
            path = os.path.join(folder, f'arrow-{name}{suffix}.png')
            img.save(path)
        paths[name] = os.path.join(folder, f'arrow-{name}.png')

    # 「その他」の下向きの三角（大きめ、濃いめ）と、チェックボックスの印（白）
    for scale, suffix in [(1, ''), (2, '@2x')]:
        w, h = 10 * scale, 6 * scale
        img = QImage(w, h, QImage.Format.Format_ARGB32)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor('#333333'))
        p.drawPolygon(QPolygonF([QPointF(0, 0), QPointF(w, 0), QPointF(w / 2, h)]))
        p.end()
        img.save(os.path.join(folder, f'menu-arrow{suffix}.png'))

        n = 12 * scale
        img = QImage(n, n, QImage.Format.Format_ARGB32)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor('#ffffff'))
        pen.setWidthF(2.0 * scale)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.drawPolyline(QPolygonF([QPointF(2.5 * scale, 6.5 * scale), QPointF(5 * scale, 9 * scale),
                                  QPointF(9.5 * scale, 3 * scale)]))
        p.end()
        img.save(os.path.join(folder, f'check{suffix}.png'))
    paths['menu'] = os.path.join(folder, 'menu-arrow.png')
    paths['check'] = os.path.join(folder, 'check.png')
    return paths


def build_style() -> str:
    """STYLE に三角の画像の場所を入れて返す。QApplication の作成後に呼ぶ。"""
    arrows = _arrow_images()
    return (STYLE.replace('@ARROW_UP@', arrows['up'])
                 .replace('@ARROW_DOWN@', arrows['down'])
                 .replace('@MENU_ARROW@', arrows['menu'])
                 .replace('@CHECK@', arrows['check']))
