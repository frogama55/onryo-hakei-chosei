# PyInstaller の設定。scripts/build_release.sh から使う
from pathlib import Path
import sys

ROOT = Path(SPECPATH).parent
sys.path.insert(0, str(ROOT))
from app_info import APP_ID, APP_NAME, COPYRIGHT_HOLDER, VERSION


a = Analysis(
    [str(ROOT / 'main.py')],
    pathex=[str(ROOT)],
    # FFmpeg はここで渡さない。PyInstaller が Homebrew の GPL 版を拾うため、
    # scripts/build_release.sh でビルド後に組み込む
    datas=[(str(ROOT / 'third_party' / 'licenses'), 'licenses')],
    excludes=['tkinter', 'unittest', 'pydoc', 'readline', 'ssl', '_ssl', '_hashlib',
              'lzma', '_lzma', 'bz2', '_bz2', 'psutil', 'charset_normalizer', 'requests'],
)


# 使わない Qt の部品を外す。同梱する Qt を qtbase の範囲に収め、ソースの提供と
# 第三者の表記の対象を小さくするため（QtPdf は PDFium、画像の形式は libtiff などを含む）
QT_KEEP_PLUGINS = ('platforms/libqcocoa', 'platforms/libqoffscreen', 'styles/libqmacstyle')
QT_DROP_FRAMEWORKS = ('QtPdf', 'QtNetwork', 'QtSvg')


def keep_qt(entry) -> bool:
    dest = entry[0].replace('\\', '/')
    if '/Qt6/translations/' in dest:
        return False
    if '/Qt6/plugins/' in dest:
        return any(f'/plugins/{p}' in dest for p in QT_KEEP_PLUGINS)
    top = dest.split('/', 1)[0]
    return not any(f'/{name}.framework' in dest or top == name for name in QT_DROP_FRAMEWORKS)


a.binaries = [e for e in a.binaries if keep_qt(e)]
a.datas = [e for e in a.datas if keep_qt(e)]

pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name=APP_ID, console=False)
coll = COLLECT(exe, a.binaries, a.datas, name=APP_ID)
app = BUNDLE(
    coll,
    name=f'{APP_NAME}.app',
    icon=str(ROOT / 'app_icon.icns'),
    bundle_identifier='io.github.frogama55.onryo-hakei-chosei',
    version=VERSION,
    info_plist={
        'CFBundleName': APP_NAME,
        'CFBundleDisplayName': APP_NAME,
        'NSHumanReadableCopyright': f'Copyright (C) 2026 {COPYRIGHT_HOLDER}. GPL-3.0',
        'NSHighResolutionCapable': True,
        'LSMinimumSystemVersion': '15.5',  # 同梱の Python に合わせる
        'LSApplicationCategoryType': 'public.app-category.music',
        # macOS が足すメニュー（音声入力、絵文字など）や保存ダイアログを日本語にする
        'CFBundleDevelopmentRegion': 'ja',
        'CFBundleLocalizations': ['ja'],
    },
)
