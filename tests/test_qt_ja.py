"""Qt が英語で出す文字列の日本語化。"""
import os
import unittest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PyQt6.QtCore import QCoreApplication
from PyQt6.QtWidgets import QApplication, QDoubleSpinBox, QMessageBox

from utils.qt_ja import JapaneseTranslator


class QtJapaneseTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.translator = JapaneseTranslator()
        cls.app.installTranslator(cls.translator)

    @classmethod
    def tearDownClass(cls):
        cls.app.removeTranslator(cls.translator)

    def test_mac_application_menu(self):
        tr = QCoreApplication.translate
        self.assertEqual(tr('MAC_APPLICATION_MENU', 'About %1'), '%1について')
        self.assertEqual(tr('MAC_APPLICATION_MENU', 'Hide %1'), '%1を非表示')
        self.assertEqual(tr('MAC_APPLICATION_MENU', 'Hide Others'), 'ほかを非表示')
        self.assertEqual(tr('MAC_APPLICATION_MENU', 'Show All'), 'すべてを表示')
        self.assertEqual(tr('MAC_APPLICATION_MENU', 'Quit %1'), '%1を終了')
        self.assertEqual(tr('MAC_APPLICATION_MENU', 'Services'), 'サービス')

    def test_unknown_text_stays(self):
        self.assertEqual(QCoreApplication.translate('X', 'Something'), 'Something')

    def test_message_box_buttons(self):
        box = QMessageBox()
        box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                               | QMessageBox.StandardButton.Cancel)
        texts = {b.text() for b in box.buttons()}
        self.assertEqual(texts, {'はい', 'いいえ', 'キャンセル'})

    def test_spin_box_context_menu(self):
        spin = QDoubleSpinBox()
        menu = spin.lineEdit().createStandardContextMenu()
        texts = {a.text().split('\t')[0] for a in menu.actions() if a.text()}
        self.assertIn('コピー', texts)
        self.assertIn('すべてを選択', texts)
        self.assertFalse(any(t.isascii() for t in texts), texts)


if __name__ == '__main__':
    unittest.main()
