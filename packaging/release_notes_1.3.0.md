# 音量波形調整 1.3.0

画面を明るく見やすくし、音量の調整の仕方を増やしました。1.2.0 で見つかった不具合も直しています。

## 変わったこと

- **画面**: 明るいグレーの地に青い波形の、すっきりした見た目にしました。再生のボタンを左上に、ファイルの情報と編集の履歴を左の欄に置いています
- **再生位置から音量を変える**: 再生位置を決めて音量（dB）を入れると、そこから次の変わり目まで（なければ最後まで）の音量が変わります
- **フェード**: 音量の切り替えにかける時間を秒で指定できます。切り替わる所は、押す前からオレンジの帯で表示されます。「静かな所で切り替える」をオンにすると、話の切れ目など音の小さい所で切り替えます
- **ライン編集から始まる**: 最初のモードをライン編集にしました。波形の下の時間の目盛りをクリックすると、再生位置が移動します
- **調整前と調整後の区別**: 調整後の波形を青、調整前の波形を灰色と点線で示します。下げた分が灰色の帯として見えます
- **細かい表示**: 時間を 0.01 秒まで表示し、0.25 秒分まで拡大できます。グリッドも細かくしました
- **「その他」**: 編集内容をすべて消去（⌘Z で戻せます）、目安の線の設定、保存のしくみをまとめました

## 直した不具合

- ライン編集で点にマウスを重ねると、アプリが終了することがあった
- Retina の画面で、再生中や点を動かしたときに操作が重かった（描き直しが約 20 分の 1 の時間になりました）

## 動作環境

macOS 15.5 以降、Apple シリコンの Mac（M1 以降）

## インストール

1. 下の `onryo-hakei-chosei-1.3.0-macos-arm64.zip` をダウンロードして開きます
2. `音量波形調整.app` を「アプリケーション」フォルダへ移します（1.2.0 を使っていた場合は置き換えます）
3. アプリをダブルクリックします

Apple の署名がないため、初回は警告が出て開けません。警告を閉じて「システム設定」→「プライバシーとセキュリティ」を開き、
下の方にある「このまま開く」を押してください。

1.2.0 で自動保存された編集内容は、そのまま引き継がれます。

使い方は [README](https://github.com/frogama55/onryo-hakei-chosei#readme) を参照してください。

## 添付ファイル

| ファイル | 内容 |
|---|---|
| `onryo-hakei-chosei-1.3.0-macos-arm64.zip` | アプリ本体 |
| `ffmpeg-8.1.3.tar.xz`、`lame-3.100.tar.gz`、`BUILD_INFO.txt` | 同梱の FFmpeg と LAME のソースコードと、ビルドの設定・LAME の変更点 |
| `qtbase-everywhere-src-6.11.1.tar.xz` | 同梱の Qt のソースコード |
| `pyqt6-6.11.0.tar.gz` | 同梱の PyQt6 のソースコード |
| `libsndfile-1.2.2.tar.xz`、`mpg123-1.32.3.tar.bz2` | 同梱の libsndfile のソースコード（MP3 の部分は mpg123 と LAME） |
| `gettext-1.0.tar.gz` | 同梱の libintl（GNU gettext）のソースコード |

同梱の第三者のソフトウェアは 1.2.0 から変わっていません。音量波形調整そのもののソースコードは、下の「Source code」にあります。

SHA-256:

```
fa50fd855c1874e9312305971f256caa513f665827bba9d80e84b72ff1d3e288  onryo-hakei-chosei-1.3.0-macos-arm64.zip
157aa6370209191d3beb31a87d24f816bd27d860f597d3ede694ba1476975ec9  BUILD_INFO.txt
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
[THIRD_PARTY_NOTICES.md](https://github.com/frogama55/onryo-hakei-chosei/blob/v1.3.0/THIRD_PARTY_NOTICES.md)、
ライセンスの全文はアプリのメニュー「音量波形調整について」→「ライセンスを表示」にあります。
