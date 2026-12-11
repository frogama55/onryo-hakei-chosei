"""配布版に同梱するライセンス文書を third_party/licenses に集める。

配布版に入る部品ごとにフォルダを作る。何が入るかの一覧は THIRD_PARTY_NOTICES.md。
packaging/licenses/ はネットから入手した文書（入手元は THIRD_PARTY_NOTICES.md）で、リポジトリで管理する。
"""
import shutil
import sys
from importlib.metadata import distribution
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'third_party' / 'licenses'
SITE = Path(distribution('numpy').locate_file(''))
FFMPEG = ROOT / 'third_party' / 'ffmpeg'
FETCHED = ROOT / 'packaging' / 'licenses'


def copy(source: Path, dest: str) -> None:
    if not source.is_file() or source.stat().st_size == 0:
        raise SystemExit(f'ライセンス文書が見つかりません: {source}')
    target = OUT / dest
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)


def package_licenses(package: str, folder: str) -> None:
    """パッケージに含まれるライセンス文書を、すべてフォルダの構造ごと写す。"""
    files = [f for f in distribution(package).files
             if Path(f).name.upper().startswith(('LICENSE', 'COPYING', 'AUTHORS'))
             or Path(f).name == 'license_notes.md']
    if not files:
        raise SystemExit(f'{package} のライセンス文書が見つかりません')
    for f in files:
        parts = Path(f).parts
        if parts[0].endswith('.dist-info'):
            # dist-info/licenses/ の下はその構造のまま、dist-info の直下はファイル名だけにする
            rel = Path(*parts[2:]) if parts[1:2] == ('licenses',) else Path(parts[-1])
        else:
            rel = Path(*parts)  # パッケージの中の文書は、名前が重ならないよう場所ごと写す
        copy(Path(f.locate()), f'{folder}/{rel}')


shutil.rmtree(OUT, ignore_errors=True)
OUT.mkdir(parents=True)
copy(ROOT / 'LICENSE', 'LICENSE.txt')
copy(ROOT / 'THIRD_PARTY_NOTICES.md', 'THIRD_PARTY_NOTICES.md')

# FFmpeg と LAME（scripts/build_ffmpeg.sh でビルド）
copy(FFMPEG / 'COPYING.FFmpeg', 'FFmpeg/LGPL-2.1.txt')
copy(FFMPEG / 'BUILD_INFO.txt', 'FFmpeg/BUILD_INFO.txt')
copy(FFMPEG / 'COPYING.LAME', 'LAME/LGPL.txt')

# Qt と PyQt6
package_licenses('PyQt6-Qt6', 'Qt')
copy(ROOT / 'LICENSE', 'Qt/GPL-3.0.txt')  # LGPL 3 は GPL 3 の条文を取り込んでいる
copy(FETCHED / 'Qt-third-party.txt', 'Qt/third-party.txt')
package_licenses('PyQt6', 'PyQt6')
package_licenses('PyQt6-sip', 'PyQt6-sip')

# libsndfile（python-soundfile に同梱。FLAC、Ogg、Vorbis、Opus、mpg123、LAME を静的に含む）
package_licenses('soundfile', 'python-soundfile')
copy(SITE / '_soundfile_data' / 'COPYING', 'libsndfile/LGPL-2.1.txt')
copy(FETCHED / 'mpg123-COPYING', 'libsndfile/mpg123-COPYING.txt')
copy(FFMPEG / 'COPYING.LAME', 'libsndfile/LAME-LGPL.txt')
copy(FETCHED / 'flac-COPYING.Xiph', 'libsndfile/FLAC-COPYING.Xiph.txt')
copy(FETCHED / 'libogg-COPYING', 'libsndfile/libogg-COPYING.txt')
copy(FETCHED / 'libvorbis-COPYING', 'libsndfile/libvorbis-COPYING.txt')
copy(FETCHED / 'opus-COPYING', 'libsndfile/opus-COPYING.txt')
copy(FETCHED / 'libsndfile-binaries-mac_build.sh', 'libsndfile/build/mac_build.sh')
copy(FETCHED / 'libsndfile-binaries-darwin.cmake', 'libsndfile/build/darwin.cmake')

# PortAudio（python-sounddevice に同梱）
package_licenses('sounddevice', 'python-sounddevice')
copy(FETCHED / 'portaudio-LICENSE.txt', 'PortAudio/LICENSE.txt')

# Python と、そのほかのパッケージ
copy(Path(sys.base_prefix) / 'lib' / 'python3.12' / 'LICENSE.txt', 'Python/LICENSE.txt')
copy(FETCHED / 'Python-3.12.11-license.rst', 'Python/license-and-incorporated-software.rst')
copy(FETCHED / 'gettext-intl-COPYING.LIB', 'gettext-libintl/LGPL-2.1.txt')
for package, folder in [('numpy', 'NumPy'), ('cffi', 'CFFI'), ('typing_extensions', 'typing_extensions'),
                        ('threadpoolctl', 'threadpoolctl'), ('pyinstaller', 'PyInstaller')]:
    package_licenses(package, folder)

count = sum(1 for p in OUT.rglob('*') if p.is_file())
print(f'{count} 件を {OUT} に集めました')
