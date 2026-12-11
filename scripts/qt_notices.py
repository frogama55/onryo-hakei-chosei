"""Qt のソースの qt_attribution.json から、同梱する Qt に含まれる第三者のソフトウェアの表記を作る。

使い方: python scripts/qt_notices.py third_party/src/qtbase-everywhere-src-<版>.tar.xz
出力: packaging/licenses/Qt-third-party.txt（リポジトリで管理する）

同梱するのは QtCore / QtGui / QtWidgets / QtDBus と、cocoa・offscreen・macstyle のプラグインだけ
（packaging/app.spec）。macOS で使わない部品や、外した部品（ネットワーク、SQL、JPEG など）は除く。
迷うものは含める（表記が多すぎても問題はないが、足りないと問題になる）。
"""
import json
import posixpath
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'packaging' / 'licenses' / 'Qt-third-party.txt'

EXCLUDE = (
    'cmake/', 'src/3rdparty/D3D12MemoryAllocator/', 'src/3rdparty/android/', 'src/3rdparty/gradle/',
    'src/3rdparty/libpsl/', 'src/3rdparty/md4/', 'src/3rdparty/sqlite/', 'src/3rdparty/wasm/',
    'src/3rdparty/wayland/', 'src/3rdparty/wintab/', 'src/3rdparty/xcb/', 'src/3rdparty/libjpeg/',
    'src/testinternal/', 'src/testlib/',
)


def main(tarball: str) -> None:
    with tarfile.open(tarball) as tar:
        names = tar.getnames()
        top = names[0].split('/')[0]

        def read(path: str) -> str:
            member = tar.extractfile(f'{top}/{path}')
            return member.read().decode('utf-8', errors='replace')

        attributions = sorted(n[len(top) + 1:] for n in names if n.endswith('/qt_attribution.json'))
        sections, used = [], []
        for path in attributions:
            if path.startswith(EXCLUDE):
                continue
            data = json.loads(read(path), strict=False)
            for entry in data if isinstance(data, list) else [data]:
                if entry.get('Type') == 'build' or entry.get('Type') == 'tool':
                    continue
                base = posixpath.dirname(path)
                files = entry.get('LicenseFiles') or (
                    [entry['LicenseFile']] if entry.get('LicenseFile') else [])
                texts = []
                for f in files:
                    texts.append(read(posixpath.normpath(posixpath.join(base, f))).strip())
                if not texts:
                    for lic in entry.get('LicenseId', '').replace('(', ' ').replace(')', ' ').split():
                        if lic in ('AND', 'OR', 'WITH'):
                            continue
                        name = f'{top}/LICENSES/{lic}.txt'
                        if name in names:
                            texts.append(read(f'LICENSES/{lic}.txt').strip())
                copyright = entry.get('Copyright', '')
                if isinstance(copyright, list):
                    copyright = '\n'.join(copyright)
                head = [f"== {entry.get('Name', entry.get('Id'))}",
                        f"Qt での用途: {entry.get('QtUsage', '').strip()}",
                        f"版: {entry.get('Version', '-')}",
                        f"ライセンス: {entry.get('License', '')} ({entry.get('LicenseId', '')})",
                        f"ソースの場所: qtbase/{base}",
                        '', copyright.strip(), '']
                sections.append('\n'.join(head) + '\n' + '\n\n'.join(texts) + '\n')
                used.append(entry.get('Name', entry.get('Id')))

    header = (f'Qt（{Path(tarball).name} に対応）に含まれる第三者のソフトウェア\n'
              '生成: scripts/qt_notices.py（各ディレクトリの qt_attribution.json から）\n\n'
              + '\n'.join(f'- {n}' for n in used) + '\n\n')
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(header + '\n\n'.join(sections), encoding='utf-8')
    print(f'{len(used)} 件を {OUT} に書きました')


if __name__ == '__main__':
    main(sys.argv[1])
