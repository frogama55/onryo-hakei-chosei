# ソースコードから動かす・配布版を作る

使うだけなら、[README.md](README.md) の手順で配布版を入れてください。この文書は、改変したり、
自分で配布版を作ったりする人向けです。

## ソースコードから動かす

Python 3.12 と Homebrew が必要です。

```bash
pip install -r requirements.txt
brew install ffmpeg                         # 開発時は PATH の FFmpeg を使う
python main.py                              # 起動
python -m unittest discover -s tests -t .   # テスト
```

## 配布版を作る

```bash
python -m venv --system-site-packages .venv-release
.venv-release/bin/python -m pip install pyinstaller==6.22.3
./scripts/build_ffmpeg.sh    # FFmpeg と LAME を LGPL の範囲でビルド
./scripts/build_release.sh   # .app と zip を作り、ライセンスの監査を行う
.venv-release/bin/python scripts/test_release.py dist/*.zip   # 各形式の動作を確認
```

- `scripts/build_ffmpeg.sh`: FFmpeg と LAME のソースを入手して検証し、LGPL の範囲（`--enable-gpl` と
  `--enable-nonfree` なし）で動的ライブラリとしてビルドします。設定は `BUILD_INFO.txt` に書き出されます
- `scripts/build_release.sh`: テスト、ライセンス文書の収集（`scripts/collect_licenses.py`）、PyInstaller
  （`packaging/app.spec`）、FFmpeg の組み込み、監査（`scripts/audit_release.sh`）の順に行い、zip を作ります
- `scripts/audit_release.sh`: GPL や nonfree の部品、使わない Qt の部品、配布物の外への参照、
  ライセンス文書の不足を検査します。通らない配布物は配布しないでください
- `scripts/qt_notices.py`: Qt のソースから、Qt に含まれる第三者のソフトウェアの表記
  （`packaging/licenses/Qt-third-party.txt`）を作ります。Qt の版を変えたら作り直してください

`packaging/licenses/` には、各配布元から入手したライセンス文書などを置いています。

| ファイル | 入手元 |
|---|---|
| `Qt-third-party.txt` | qtbase 6.11.1 のソース（download.qt.io）から `scripts/qt_notices.py` で生成 |
| `Python-3.12.11-license.rst` | python/cpython の `v3.12.11` タグの `Doc/license.rst` |
| `portaudio-LICENSE.txt` | PortAudio/portaudio の `LICENSE.txt` |
| `libogg-COPYING`、`libvorbis-COPYING`、`flac-COPYING.Xiph`、`opus-COPYING` | xiph の各リポジトリの、libsndfile のビルドで使った版のタグ |
| `mpg123-COPYING` | mpg123 1.32.3 のソース |
| `gettext-intl-COPYING.LIB` | gettext 1.0 のソースの `gettext-runtime/intl/COPYING.LIB` |
| `libsndfile-binaries-*` | bastibe/libsndfile-binaries の `1.2.2` タグ（python-soundfile に同梱の libsndfile のビルド手順） |

## 配布するときの注意

配布版を配布する場合は、GPL と LGPL の条件として、配布版と同じ場所で対応するソースコードを提供してください。
提供するものは [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) の「LGPL と GPL の部品のソースコード」にあります。

## ダウンロードページ

`site/` が GitHub Pages のダウンロードページです。main へ push すると `.github/workflows/pages.yml` で公開されます。

- ダウンロードのボタンは `releases/latest/download/onryo-hakei-chosei-macos-arm64.zip` につないでいます。
  Release には、版の入った zip と一緒に、版の入らない名前の zip（`build_release.sh` が作る同じ中身のもの）も添付してください
- ページ自体には zip やソースを置かず、ソースの提供は Release に任せています
- リリースのたびに、ページの版の表記（`site/index.html` の「バージョン」）と zip の大きさを書き換えてください
- 画面写真（`site/images/screenshot.png`）は合成した音声で撮ったものです。実際の録音やファイル名を写さないでください
