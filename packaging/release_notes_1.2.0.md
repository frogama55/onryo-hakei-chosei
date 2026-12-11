# 音量波形調整 1.2.0

音量の調整を、波形を見ながら簡単に、直感的に行える macOS 用のフリーソフトです。最初の公開版です。

## 動作環境

macOS 15.5 以降、Apple シリコンの Mac（M1 以降）

## インストール

1. 下の `onryo-hakei-chosei-1.2.0-macos-arm64.zip` をダウンロードして開きます
2. `音量波形調整.app` を「アプリケーション」フォルダへ移します
3. アプリをダブルクリックします

Apple の署名がないため、初回は警告が出て開けません。警告を閉じて「システム設定」→「プライバシーとセキュリティ」を開き、
下の方にある「このまま開く」を押してください。

使い方は [README](https://github.com/frogama55/onryo-hakei-chosei#readme) を参照してください。

## 添付ファイル

| ファイル | 内容 |
|---|---|
| `onryo-hakei-chosei-1.2.0-macos-arm64.zip` | アプリ本体 |
| `ffmpeg-8.1.3.tar.xz`、`lame-3.100.tar.gz`、`BUILD_INFO.txt` | 同梱の FFmpeg と LAME のソースコードと、ビルドの設定・LAME の変更点 |
| `qtbase-everywhere-src-6.11.1.tar.xz` | 同梱の Qt のソースコード |
| `pyqt6-6.11.0.tar.gz` | 同梱の PyQt6 のソースコード |
| `libsndfile-1.2.2.tar.xz`、`mpg123-1.32.3.tar.bz2` | 同梱の libsndfile のソースコード（MP3 の部分は mpg123 と LAME） |
| `gettext-1.0.tar.gz` | 同梱の libintl（GNU gettext）のソースコード |

音量波形調整そのもののソースコードは、下の「Source code」にあります。

SHA-256:

```
d8a905b4e5897b7d9fe8ee47d868c6d1d4855a2a3f330b7f6ea8fd4cedf2a851  onryo-hakei-chosei-1.2.0-macos-arm64.zip
7138d28c96d9d3e3af4ee3d8cad72741f8ffb40da90c1112235dea3ecd3178a3  ffmpeg-8.1.3.tar.xz
ddfe36cab873794038ae2c1210557ad34857a4b6bdc515785d1da9e175b1da1e  lame-3.100.tar.gz
d9594a31228aa23ad6b531719a29b45f0f3989fe6c136d45767ea179f233c1ac  qtbase-everywhere-src-6.11.1.tar.xz
45dd60aa69976de1918b5ced6b4e7b6a25abd2a919ecef5fd5826ecc76718889  pyqt6-6.11.0.tar.gz
3799ca9924d3125038880367bf1468e53a1b7e3686a934f098b7e1d286cdb80e  libsndfile-1.2.2.tar.xz
2d9913a57d4ee8f497a182c6e82582602409782a4fb481e989feebf4435867b4  mpg123-1.32.3.tar.bz2
85d99b79c981a404874c02e0342176cf75c7698e2b51fe41031cf6526d974f1a  gettext-1.0.tar.gz
```

## ライセンス

GNU General Public License v3.0。**無保証です。** 大事なファイルは、元のファイルを残したまま作業してください。

This software uses libraries from the FFmpeg project under the LGPLv2.1.
FFmpeg と LAME は LGPL の範囲でビルドし、動的リンクで同梱しています（`--enable-gpl` / `--enable-nonfree` は使っていません）。
第三者のソフトウェアの一覧は
[THIRD_PARTY_NOTICES.md](https://github.com/frogama55/onryo-hakei-chosei/blob/v1.2.0/THIRD_PARTY_NOTICES.md)、
ライセンスの全文はアプリのメニュー「音量波形調整について」→「ライセンスを表示」にあります。
