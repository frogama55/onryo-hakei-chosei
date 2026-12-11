"""Qt が英語で出す文字列を日本語にする。

macOS のアプリケーションメニュー（「〜について」「〜を隠す」「〜を終了」など）、ダイアログの標準ボタン、
入力欄の右クリックメニューは Qt が英語で作る。Qt の翻訳ファイル（qttranslations）は同梱していないので、
アプリで使う分だけをここで訳す。原文は Qt 6.11 のソース（qcocoamenuitem.mm、qplatformtheme.cpp など）のもの。
"""
from PyQt6.QtCore import QTranslator

# (文脈, 原文) -> 訳。%1 はアプリの名前に置き換わる
TRANSLATIONS = {
    # macOS のアプリケーションメニュー（表記は macOS の標準に合わせる）
    ('MAC_APPLICATION_MENU', 'About %1'): '%1について',
    ('MAC_APPLICATION_MENU', 'Preferences...'): '設定...',
    ('MAC_APPLICATION_MENU', 'Services'): 'サービス',
    ('MAC_APPLICATION_MENU', 'Hide %1'): '%1を非表示',
    ('MAC_APPLICATION_MENU', 'Hide Others'): 'ほかを非表示',
    ('MAC_APPLICATION_MENU', 'Show All'): 'すべてを表示',
    ('MAC_APPLICATION_MENU', 'Quit %1'): '%1を終了',
    ('QCocoaMenuItem', 'About Qt'): 'Qt について',
    ('QCocoaMenuItem', 'Cut'): 'カット',
    ('QCocoaMenuItem', 'Copy'): 'コピー',
    ('QCocoaMenuItem', 'Paste'): 'ペースト',
    ('QCocoaMenuItem', 'Select All'): 'すべてを選択',
    # ダイアログの標準ボタン
    ('QPlatformTheme', 'OK'): 'OK',
    ('QPlatformTheme', 'Save'): '保存',
    ('QPlatformTheme', 'Save All'): 'すべて保存',
    ('QPlatformTheme', 'Open'): '開く',
    ('QPlatformTheme', '&Yes'): 'はい',
    ('QPlatformTheme', 'Yes to &All'): 'すべてはい',
    ('QPlatformTheme', '&No'): 'いいえ',
    ('QPlatformTheme', 'N&o to All'): 'すべていいえ',
    ('QPlatformTheme', 'Abort'): '中止',
    ('QPlatformTheme', 'Retry'): '再試行',
    ('QPlatformTheme', 'Ignore'): '無視',
    ('QPlatformTheme', 'Close'): '閉じる',
    ('QPlatformTheme', 'Cancel'): 'キャンセル',
    ('QPlatformTheme', 'Discard'): '破棄',
    ('QPlatformTheme', 'Help'): 'ヘルプ',
    ('QPlatformTheme', 'Apply'): '適用',
    ('QPlatformTheme', 'Reset'): 'リセット',
    ('QPlatformTheme', 'Restore Defaults'): 'デフォルトに戻す',
    ('QCocoaTheme', "Don't Save"): '保存しない',
    ('QMessageBox', 'OK'): 'OK',
    ('QMessageBox', 'Show Details...'): '詳細を表示...',
    ('QMessageBox', 'Hide Details...'): '詳細を隠す...',
    # 数値の入力欄の右クリックメニュー
    ('QLineEdit', '&Undo'): '取り消す',
    ('QLineEdit', '&Redo'): 'やり直す',
    ('QLineEdit', 'Cu&t'): 'カット',
    ('QLineEdit', '&Copy'): 'コピー',
    ('QLineEdit', '&Paste'): 'ペースト',
    ('QLineEdit', 'Delete'): '削除',
    ('QLineEdit', 'Select All'): 'すべてを選択',
    ('QAbstractSpinBox', '&Select All'): 'すべてを選択',
    ('QAbstractSpinBox', '&Step up'): '増やす',
    ('QAbstractSpinBox', 'Step &down'): '減らす',
}


class JapaneseTranslator(QTranslator):
    def translate(self, context, source_text, disambiguation=None, n=-1):
        # 訳がないときは None（Qt では空の文字列ではなく「訳なし」になり、原文が使われる）
        return TRANSLATIONS.get((context, source_text))

    def isEmpty(self) -> bool:
        return False
