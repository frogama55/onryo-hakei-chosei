# 第三者ソフトウェア

音量波形調整の本体は [GNU General Public License v3.0](LICENSE) で配布しています。
配布版（`.app`）には、次のソフトウェアが含まれます。各ソフトウェアは、それぞれの著作者の著作物です。

ライセンスの全文と著作権の表記は、配布版の中の `licenses` フォルダにあります。
アプリのメニュー「音量波形調整について」→「ライセンスを表示」で開けます
（`音量波形調整.app/Contents/Resources/licenses`）。

## 一覧

| ソフトウェア | 版 | ライセンス | 用途 | `licenses` の中 |
|---|---|---|---|---|
| FFmpeg | 8.1.3 | LGPL 2.1 以降 | 音声と動画の読み書き | `FFmpeg/` |
| LAME | 3.100 | LGPL 2 以降 | MP3 の書き出し（FFmpeg と libsndfile から） | `LAME/`、`libsndfile/` |
| Qt（QtCore、QtGui、QtWidgets、QtDBus） | 6.11.1 | LGPL 3 | 画面 | `Qt/` |
| Qt に含まれる第三者のソフトウェア | - | MIT、BSD など | Qt の一部 | `Qt/third-party.txt` |
| PyQt6 | 6.11.0 | GPL 3 | Qt を Python から使う | `PyQt6/` |
| PyQt6-sip | 13.11.1 | BSD-2-Clause | PyQt6 の一部 | `PyQt6-sip/` |
| libsndfile | 1.2.2 | LGPL 2.1 以降 | 音声ファイルの読み書き | `libsndfile/` |
| mpg123 | 1.32.3 | LGPL 2.1 | libsndfile の一部（MP3 の読み込み） | `libsndfile/` |
| libogg / libvorbis | 1.3.5 / 1.3.7 | BSD-3-Clause | libsndfile の一部 | `libsndfile/` |
| FLAC（libFLAC） | 1.4.3 | BSD-3-Clause | libsndfile の一部 | `libsndfile/` |
| Opus | 1.4 | BSD-3-Clause | libsndfile の一部 | `libsndfile/` |
| python-soundfile | 0.14.0 | BSD-3-Clause | libsndfile を Python から使う | `python-soundfile/` |
| PortAudio | 19.7.0 | MIT | 音声の再生 | `PortAudio/` |
| python-sounddevice | 0.5.5 | MIT | PortAudio を Python から使う | `python-sounddevice/` |
| NumPy | 2.4.6 | BSD-3-Clause ほか | 数値計算 | `NumPy/` |
| CFFI | 2.0.0 | MIT | ライブラリの呼び出し | `CFFI/` |
| typing_extensions | 4.15.0 | PSF-2.0 | NumPy が使用 | `typing_extensions/` |
| threadpoolctl | 3.6.0 | BSD-3-Clause | NumPy が使用 | `threadpoolctl/` |
| Python | 3.12.11 | PSF-2.0（同梱の部品は各ライセンス） | 実行環境 | `Python/` |
| GNU gettext の libintl | 1.0 | LGPL 2.1 以降 | Python が使用 | `gettext-libintl/` |
| PyInstaller のブートローダー | 6.22.3 | GPL 2 以降（例外条項つき） | アプリの起動 | `PyInstaller/` |

## LGPL と GPL の部品のソースコード

次の部品は、配布版と同じ [GitHub Releases](https://github.com/frogama55/onryo-hakei-chosei/releases) の
ページに、配布版で使ったものと同じ版のソースコードを置いています。

| 部品 | 添付するファイル | 変更 |
|---|---|---|
| FFmpeg | `ffmpeg-8.1.3.tar.xz`、`BUILD_INFO.txt`（ビルドの設定） | 変更なし |
| LAME | `lame-3.100.tar.gz`、`BUILD_INFO.txt` | macOS でビルドするため、`include/libmp3lame.sym` から `lame_init_old` の1行を削除（FFmpeg と一緒に同梱するもの） |
| Qt | `qtbase-everywhere-src-6.11.1.tar.xz` | 変更なし（PyQt6-Qt6 のホイールに含まれる Qt をそのまま使用） |
| PyQt6 | `pyqt6-6.11.0.tar.gz` | 変更なし |
| libsndfile、mpg123 | `libsndfile-1.2.2.tar.xz`、`mpg123-1.32.3.tar.bz2`、`lame-3.100.tar.gz` | 変更なし（python-soundfile のホイールに含まれるものをそのまま使用）。ビルドの手順は `licenses/libsndfile/build/`（その中で libvorbis の configure から `-force_cpusubtype_ALL` を除いている） |
| GNU gettext の libintl | `gettext-1.0.tar.gz` | 変更なし（Homebrew の gettext 1.0 をそのまま使用） |

LGPL の部品は、すべて動的ライブラリのまま同梱しています。利用者は、同じ名前の互換のライブラリに置き換えられます。
音量波形調整の本体のソースコードは、このリポジトリと、Releases の各版の「Source code」にあります。

## FFmpeg

This software uses libraries from the FFmpeg project under the LGPLv2.1.

FFmpeg は `--enable-gpl` と `--enable-nonfree` を使わずにビルドしています。
FFmpeg は FFmpeg プロジェクトの著作物であり、本ソフトウェアの作者のものではありません。
AAC の処理には macOS に内蔵の機能を使います。映像は再圧縮せず、そのままコピーします。

## mpg123

Copyright (c) 1995-2020 by Michael Hipp and others,
free software under the terms of the LGPL v2.1

## PyInstaller

配布版は PyInstaller で作っています。PyInstaller のブートローダーは GPL 2 以降に、
作ったプログラムを制限なく配布できる例外条項が付いたライセンスです（`licenses/PyInstaller/COPYING.txt`）。
