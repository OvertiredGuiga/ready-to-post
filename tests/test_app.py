"""Headless smoke tests using the actual Qt window and FFmpeg fixtures."""

from __future__ import annotations

import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from test_probe import HAVE_FFMPEG, make_video

QT_AVAILABLE = importlib.util.find_spec("PySide6") is not None


@unittest.skipUnless(QT_AVAILABLE and HAVE_FFMPEG, "PySide6 e FFmpeg são necessários para o teste gráfico")
class DesktopAppTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        from tanoformato.app import STYLE

        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")
        cls.app.setStyleSheet(STYLE)

        cls.temp = tempfile.TemporaryDirectory(prefix="tanoformato-gui-")
        cls.addClassCleanup(cls.temp.cleanup)
        cls.clip = Path(cls.temp.name) / "vídeo de teste.mp4"
        cls.broken = Path(cls.temp.name) / "inválido.mp4"
        make_video(cls.clip, sound=True)
        cls.broken.write_bytes(b"Isto n\xc3\xa3o \xc3\xa9 v\xc3\xaddeo.")

    def setUp(self) -> None:
        from tanoformato.app import MainWindow

        self.window = MainWindow()  # English is the shipped default
        self.window.show()
        self.app.processEvents()

    def tearDown(self) -> None:
        try:
            self.wait_for_worker()
        finally:
            self.window.close()
            self.app.processEvents()

    def wait_for_worker(self) -> None:
        deadline = time.monotonic() + 8
        while self.window.worker is not None and time.monotonic() < deadline:
            self.app.processEvents()
            time.sleep(0.005)
        self.app.processEvents()
        self.assertIsNone(self.window.worker, "A interface não finalizou a checagem")

    def test_select_video_real_worker_cards_and_decode(self) -> None:
        from PySide6.QtWidgets import QLabel

        with patch("tanoformato.app.QFileDialog.getOpenFileName", return_value=(str(self.clip), "")):
            self.window.open_button.click()
        self.wait_for_worker()
        self.assertEqual(self.window.path, self.clip)
        self.assertIn("64 × 96", self.window.metrics.text())
        self.assertIn("AAC", self.window.metrics.text())
        self.assertEqual([c.heading.text() for c in self.window.cards], ["TikTok", "Instagram", "YouTube"])
        self.assertEqual(self.window.lang, "en")
        for card in self.window.cards:
            labels = [label.text().lower() for label in card.findChildren(QLabel)]
            self.assertTrue(any("not verified" in label for label in labels), labels)
        self.window.decode_button.click()
        self.wait_for_worker()
        self.assertEqual(self.window.notice.property("tone"), "ok")
        self.assertIn("decode check complete", self.window.notice.text().lower())

    def test_bad_media_clears_previous_results_and_shows_error(self) -> None:
        self.window.load_file(self.clip)
        self.wait_for_worker()
        self.window.load_file(self.broken)
        self.wait_for_worker()
        self.assertIsNone(self.window.path)
        self.assertTrue(self.window.summary.isHidden())
        self.assertEqual(self.window.notice.property("tone"), "error")
        self.assertIn("could not analyze the video", self.window.notice.text().lower())

    def select_language(self, code: str) -> None:
        index = self.window.language_box.findData(code)
        self.assertGreaterEqual(index, 0, f"Missing language option: {code}")
        self.window.language_box.setCurrentIndex(index)
        self.app.processEvents()
        self.assertEqual(self.window.lang, code)

    def test_toggle_language_with_loaded_file_keeps_metadata_and_decode(self) -> None:
        from PySide6.QtWidgets import QLabel

        original_bytes = self.clip.read_bytes()
        self.window.load_file(self.clip)
        self.wait_for_worker()
        self.window.decode_button.click()
        self.wait_for_worker()
        self.assertIn("decode check complete", self.window.notice.text().lower())
        self.assertIn("0.4 s", self.window.metrics.text())

        with patch("tanoformato.app.probe") as probe_again, patch("tanoformato.app.verify_decode") as decode_again:
            self.select_language("pt-BR")
            self.assertTrue(self.window.summary.isVisible())
            self.assertEqual(self.window.path, self.clip)
            self.assertEqual(self.window.file_name.text(), self.clip.name)
            self.assertIn("0,4 s", self.window.metrics.text())
            self.assertIn("teste concluído", self.window.notice.text().lower())
            self.assertEqual(self.window.notice.property("tone"), "ok")
            for card in self.window.cards:
                labels = [label.text().lower() for label in card.findChildren(QLabel) if label.isVisibleTo(card)]
                self.assertTrue(any("não verificada" in label for label in labels), labels)

            self.select_language("en")
            self.assertEqual(self.window.path, self.clip)
            self.assertIn("0.4 s", self.window.metrics.text())
            self.assertIn("decode check complete", self.window.notice.text().lower())
            probe_again.assert_not_called()
            decode_again.assert_not_called()
        self.assertEqual(self.clip.read_bytes(), original_bytes)

    def test_toggle_language_keeps_error_state_and_translates_visible_feedback(self) -> None:
        self.window.load_file(self.broken)
        self.wait_for_worker()
        self.assertEqual(self.window.notice.property("tone"), "error")
        self.assertIn("could not analyze the video", self.window.notice.text().lower())

        self.select_language("pt-BR")
        self.assertEqual(self.window.notice.property("tone"), "error")
        self.assertIn("não foi possível analisar", self.window.notice.text().lower())
        self.assertTrue(self.window.summary.isHidden())
        self.assertIsNone(self.window.path)

        self.select_language("en")
        self.assertEqual(self.window.notice.property("tone"), "error")
        self.assertIn("could not analyze the video", self.window.notice.text().lower())

    def test_single_file_drop_and_remote_drop_rejection(self) -> None:
        from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
        from PySide6.QtGui import QDropEvent

        def drop(*urls: QUrl) -> bool:
            data = QMimeData()
            data.setUrls(list(urls))
            event = QDropEvent(
                QPointF(20, 20), Qt.DropAction.CopyAction, data,
                Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
            )
            self.window.dropEvent(event)
            return event.isAccepted()

        self.assertFalse(drop(QUrl("https://example.invalid/test.mp4")))
        self.assertFalse(drop(QUrl.fromLocalFile(str(self.clip)), QUrl.fromLocalFile(str(self.broken))))
        self.assertIsNone(self.window.worker)
        self.assertTrue(drop(QUrl.fromLocalFile(str(self.clip))))
        self.wait_for_worker()
        self.assertEqual(self.window.path, self.clip)

    def test_cards_stack_in_a_narrow_window(self) -> None:
        self.window.resize(420, 600)
        self.app.processEvents()
        self.assertEqual(self.window.columns, 1)
        self.assertFalse(self.window.scroll.horizontalScrollBar().isVisible())
        self.window.resize(1100, 760)
        self.app.processEvents()
        self.assertEqual(self.window.columns, 3)


@unittest.skipUnless(QT_AVAILABLE, "PySide6 é necessário para abrir a interface")
class AppEntryPointTest(unittest.TestCase):
    def test_actual_module_entry_point_starts(self) -> None:
        # A visible desktop app starts an event loop and stays open until
        # closed. A crash or Qt plugin error would exit before this timeout.
        env = {**os.environ, "QT_QPA_PLATFORM": "offscreen"}
        with tempfile.TemporaryDirectory(prefix="ready-to-post-smoke-") as temp:
            command = [sys.executable, "-m", "tanoformato.app"]
            if HAVE_FFMPEG:
                clip = Path(temp) / "synthetic-calibration.mp4"
                make_video(clip, sound=True)
                command.append(str(clip))
            with self.assertRaises(subprocess.TimeoutExpired):
                subprocess.run(command, env=env, capture_output=True, timeout=2, check=True)

    @unittest.skipUnless(HAVE_FFMPEG, "FFmpeg é necessário para gerar o vídeo sintético")
    def test_module_main_opens_path_in_default_english_gui(self) -> None:
        script = """
import pathlib
import runpy
import sys
from PySide6 import QtWidgets
from PySide6.QtCore import QTimer

sample = pathlib.Path(sys.argv[1])
BaseApplication = QtWidgets.QApplication

class ObservedApplication(BaseApplication):
    def __init__(self, args):
        super().__init__(args)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.check)
        self.timer.start(25)

    def check(self):
        for window in self.topLevelWidgets():
            if getattr(window, 'path', None) == sample and getattr(window, 'worker', None) is None:
                assert window.lang == "en", window.lang
                assert window.summary.isVisible()
                assert "64 × 96" in window.metrics.text()
                assert all(card.heading.text() for card in window.cards)
                self.exit(0)
                return

QtWidgets.QApplication = ObservedApplication
runpy.run_module("tanoformato.app", run_name="__main__", alter_sys=True)
"""
        with tempfile.TemporaryDirectory(prefix="ready-to-post-entry-") as temp:
            clip = Path(temp) / "synthetic-calibration.mp4"
            make_video(clip, sound=True)
            env = {**os.environ, "QT_QPA_PLATFORM": "offscreen"}
            subprocess.run([sys.executable, "-c", script, str(clip)], env=env, capture_output=True, timeout=8, check=True)
