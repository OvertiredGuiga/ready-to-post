"""Bilingual local Qt interface for pre-publication video checks."""

from __future__ import annotations

import html
import math
import sys
from pathlib import Path
from typing import Any

from PySide6.QtCore import QLibraryInfo, QLocale, Qt, QThread, QTimer, QTranslator, Signal
from PySide6.QtGui import QColor, QCloseEvent, QDragEnterEvent, QDropEvent, QKeySequence, QPalette, QShortcut
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel,
    QMainWindow, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
)

from .probe import ProbeError, probe, verify_decode
from .rules import evaluate


STYLE = """
QWidget#canvas, QMainWindow { background: #111216; color: #eaebf0; }
QScrollArea { border: 0; background: #111216; }
QLabel { color: #eaebf0; font-size: 14px; }
QLabel#brand { color: #afadff; font-size: 12px; font-weight: 700; letter-spacing: 1px; }
QLabel#title { color: #f4f4fa; font-size: 37px; font-weight: 700; }
QLabel#lead { color: #aeb1c0; font-size: 16px; }
QLabel#section { color: #f2f2f8; font-size: 18px; font-weight: 700; }
QLabel#platform { color: #f2f2f8; font-size: 18px; font-weight: 700; }
QLabel[muted="true"] { color: #aeb1c0; font-size: 13px; }
QLabel#footer { color: #979bac; font-size: 12px; }
QLabel#source { color: #aeb1c0; font-size: 12px; }
QLabel#metric { color: #e3e5ee; font-size: 14px; }
QLabel#notice { color: #c3c4d3; font-size: 13px; }
QLabel#notice[tone="error"] { color: #ffada8; }
QLabel#notice[tone="ok"] { color: #b7e3cb; }
QLabel#check[status="ok"] { color: #b7e3cb; }
QLabel#check[status="warning"] { color: #f0cd9e; }
QLabel#check[status="error"] { color: #ffada8; }
QLabel#check[status="info"] { color: #c3c4d3; }
QFrame#panel { background: #191b21; border: 1px solid #2b2e3a; border-radius: 13px; }
QFrame#drop { background: #191b24; border: 1px dashed #4e5069; border-radius: 13px; }
QFrame#drop[hovered="true"] { background: #222438; border-color: #a9a5ff; }
QFrame#line { background: #30323e; max-height: 1px; min-height: 1px; border: 0; }
QPushButton {
    color: #ededf5; background: #252733; border: 1px solid #3b3d50;
    border-radius: 8px; padding: 9px 14px; min-height: 20px; font-size: 13px;
}
QPushButton:hover { background: #2f3242; }
QPushButton:focus { border: 2px solid #bfbbff; padding: 8px 13px; }
QPushButton:disabled { color: #858894; background: #20222a; border-color: #30323d; }
QPushButton#primary { background: #b5afff; color: #141323; border-color: #b5afff; font-weight: 700; }
QPushButton#primary:hover { background: #ccc7ff; }
QPushButton#primary:focus { border: 2px solid #efedff; }
QPushButton#primary:disabled { color: #9696ab; background: #282a3b; border-color: #32344b; }
QComboBox#language {
    color: #d9dae6; background: #191b21; border: 1px solid #36394a;
    border-radius: 7px; padding: 4px 8px; min-height: 22px; font-size: 12px;
}
QComboBox#language:focus { border: 1px solid #bfbbff; }
QComboBox#language QAbstractItemView {
    color: #ededf5; background: #232530; border: 1px solid #3b3d50;
    selection-background-color: #454367; selection-color: #fff;
}
QScrollBar:vertical { background: transparent; width: 10px; margin: 3px; }
QScrollBar::handle:vertical { background: #424558; border-radius: 3px; min-height: 20px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
"""


def _label(value: str = "", *, name: str = "", muted: bool = False) -> QLabel:
    label = QLabel(value)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    if name:
        label.setObjectName(name)
    if muted:
        label.setProperty("muted", True)
    return label


def _state(widget: QWidget, key: str, value: Any) -> None:
    widget.setProperty(key, value)
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()


_COPY = {
    "en": {
        "brand": "PRE-PUBLISH  /  SHORT VIDEO",
        "lead": "Check your video before posting to TikTok, Reels or Shorts.",
        "select_language": "Interface language",
        "drop": "Drop a video here",
        "local": "The file stays on this computer.",
        "choose": "Choose video",
        "files": "Videos",
        "all_files": "All files",
        "decode": "Test decoding through the end",
        "platform_checks": "Checks by platform",
        "footer": "No account or upload. Each platform confirms monetization.",
        "waiting_video": "Waiting for a video.",
        "init": "Choose a video to get started.",
        "invalid_path": "Select a single video file, not a folder or web address.",
        "reading": "Reading {name}…",
        "decoding": "Testing decoding through the end. This may take a moment.",
        "decode_ok": "Decode check complete: FFmpeg reported no errors while decoding the video and its audio tracks.",
        "meta_ok": "Metadata checked. The decode test is optional.",
        "decode_error": "Could not finish the decode check.",
        "probe_error": "Could not analyze the video.",
        "no_access": "The file is unavailable. Check that it still exists and is readable.",
        "unexpected": "The check could not finish. Try another file.",
        "error_other_language": "For the original error details, switch to {language}.",
        "closing": "Finishing the current check before closing.",
        "unknown_duration": "unknown duration",
        "unknown_fps": "unknown FPS",
        "unknown_codec": "unknown codec",
        "audio_codec": "{codec} audio",
        "audio_present": "audio present",
        "no_audio": "no audio track",
        "monetization": "Monetization: {text}",
        "source": "Official source",
        "source_plain": "Source: {text}",
        "source_date": " · checked on {date}",
        "ok": "OK",
        "warning": "Attention",
        "error": "Requirement not met",
        "info": "Note",
    },
    "pt-BR": {
        "brand": "PRÉ-PUBLICAÇÃO  /  VÍDEO CURTO",
        "lead": "Confira seu vídeo antes de postar no TikTok, Reels ou Shorts.",
        "select_language": "Idioma da interface",
        "drop": "Solte um vídeo aqui",
        "local": "O arquivo fica neste computador.",
        "choose": "Escolher vídeo",
        "files": "Vídeos",
        "all_files": "Todos os arquivos",
        "decode": "Testar reprodução até o fim",
        "platform_checks": "Checagem por plataforma",
        "footer": "Sem conta ou upload. A confirmação de monetização é feita em cada plataforma.",
        "waiting_video": "Aguardando um vídeo.",
        "init": "Escolha um vídeo para começar.",
        "invalid_path": "Selecione um único arquivo de vídeo, não uma pasta ou endereço.",
        "reading": "Lendo {name}…",
        "decoding": "Testando a decodificação até o fim. Isto pode levar alguns instantes.",
        "decode_ok": "Teste concluído: o FFmpeg não relatou erro ao decodificar o vídeo e suas faixas de áudio.",
        "meta_ok": "Metadados verificados. O teste de reprodução é opcional.",
        "decode_error": "Não foi possível testar até o fim.",
        "probe_error": "Não foi possível analisar o vídeo.",
        "no_access": "Arquivo indisponível. Confira se ainda existe e se você pode lê-lo.",
        "unexpected": "Não foi possível terminar a checagem. Tente outro arquivo.",
        "error_other_language": "Para ver os detalhes originais do erro, mude para {language}.",
        "closing": "Terminando a checagem atual antes de fechar.",
        "unknown_duration": "duração desconhecida",
        "unknown_fps": "FPS desconhecido",
        "unknown_codec": "codec desconhecido",
        "audio_codec": "áudio {codec}",
        "audio_present": "áudio presente",
        "no_audio": "sem faixa de áudio",
        "monetization": "Monetização: {text}",
        "source": "Fonte oficial",
        "source_plain": "Fonte: {text}",
        "source_date": " · revisada em {date}",
        "ok": "OK",
        "warning": "Atenção",
        "error": "Requisito não atendido",
        "info": "Nota",
    },
}
_LANGUAGES = {"en": "English", "pt-BR": "Português (Brasil)"}
_PLATFORMS = ("TikTok", "Instagram", "YouTube")


def _tr(lang: str, key: str, **values: Any) -> str:
    return _COPY[lang][key].format(**values)


def _duration(value: Any, lang: str = "en") -> str:
    if not isinstance(value, (float, int)) or not math.isfinite(value) or value < 0:
        return _tr(lang, "unknown_duration")
    number = f"{value:.6f}".rstrip("0").rstrip(".")
    return f"{number.replace('.', ',') if lang == 'pt-BR' else number} s"


def _fps(value: Any, lang: str = "en") -> str:
    if not isinstance(value, (float, int)) or not math.isfinite(value) or value <= 0:
        return _tr(lang, "unknown_fps")
    number = f"{value:.3f}".rstrip("0").rstrip(".")
    return f"{number.replace('.', ',') if lang == 'pt-BR' else number} FPS"


class _VideoWorker(QThread):
    result = Signal(str, object)
    failure = Signal(str, str, object)

    def __init__(self, mode: str, path: Path, lang: str, parent: QWidget) -> None:
        super().__init__(parent)
        self.mode = mode
        self.path = path
        self.lang = lang

    def run(self) -> None:
        try:
            if self.mode == "decode":
                verify_decode(self.path, lang=self.lang)
                payload = None
            else:
                payload = probe(self.path, lang=self.lang)
        except ProbeError as exc:
            self.failure.emit(self.mode, self.lang, exc)
        except (FileNotFoundError, PermissionError):
            self.failure.emit(self.mode, self.lang, "no_access")
        except Exception:
            self.failure.emit(self.mode, self.lang, "unexpected")
        else:
            self.result.emit(self.mode, payload)


class _Card(QFrame):
    def __init__(self, platform: str, lang: str) -> None:
        super().__init__()
        self.setObjectName("panel")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(17, 15, 17, 15)
        self.box.setSpacing(9)
        self.heading = _label(platform, name="platform")
        self.box.addWidget(self.heading)
        self.fill(None, lang)

    def fill(self, card: dict[str, Any] | None, lang: str) -> None:
        while self.box.count() > 1:
            item = self.box.takeAt(1)
            if item and item.widget():
                widget = item.widget()
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        if not card:
            self.box.addWidget(_label(_tr(lang, "waiting_video"), muted=True))
            self.box.addStretch()
            return
        self.heading.setText(str(card.get("platform") or self.heading.text()))
        if card.get("label"):
            self.box.addWidget(_label(str(card["label"]), muted=True))
        for check in card.get("checks", []):
            status = check.get("status", "info")
            prefix = _tr(lang, status if status in {"ok", "warning", "error", "info"} else "info")
            widget = _label(f"{prefix}: {check.get('text', '')}", name="check")
            widget.setProperty("status", status)
            self.box.addWidget(widget)
        if card.get("monetization"):
            divider = QFrame()
            divider.setObjectName("line")
            self.box.addWidget(divider)
            self.box.addWidget(_label(_tr(lang, "monetization", text=card["monetization"]), muted=True))
        self.box.addStretch()
        if card.get("source"):
            source = _label(name="source")
            link = html.escape(str(card["source"]), quote=True)
            date = html.escape(str(card.get("checked_on", "")))
            extra = _tr(lang, "source_date", date=date) if date else ""
            if str(card["source"]).startswith("https://"):
                source.setTextFormat(Qt.TextFormat.RichText)
                source.setText(f'<a style="color:#bbb6ff" href="{link}">{_tr(lang, "source")}</a>{extra}')
                source.setOpenExternalLinks(True)
                source.setTextInteractionFlags(Qt.TextInteractionFlag.LinksAccessibleByMouse |
                                               Qt.TextInteractionFlag.LinksAccessibleByKeyboard)
                source.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            else:
                date_text = _tr(lang, "source_date", date=card.get("checked_on")) if date else ""
                source.setText(_tr(lang, "source_plain", text=card["source"]) + date_text)
            self.box.addWidget(source)


class MainWindow(QMainWindow):
    """Single window, without persistence or unsolicited network access."""

    def __init__(self, lang: str = "en") -> None:
        super().__init__()
        self.lang = lang if lang in _LANGUAGES else "en"
        self.metadata: dict[str, Any] | None = None
        self._notice_state: tuple[str, str, dict[str, Any]] = ("init", "info", {})
        self.setWindowTitle("Ready to Post")
        self.resize(1090, 760)
        self.setMinimumSize(345, 370)
        self.setAcceptDrops(True)
        self.worker: _VideoWorker | None = None
        self.path: Path | None = None
        self.close_pending = False
        self.columns = 0

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.setCentralWidget(self.scroll)
        content = QWidget()
        content.setObjectName("canvas")
        self.scroll.setWidget(content)
        outer = QVBoxLayout(content)
        outer.setContentsMargins(27, 27, 27, 20)
        outer.setSpacing(0)

        header = QHBoxLayout()
        header.setSpacing(6)
        self.brand = _label(name="brand")
        header.addWidget(self.brand, 1)
        self.language_box = QComboBox()
        self.language_box.setObjectName("language")
        for locale, title in _LANGUAGES.items():
            self.language_box.addItem(title, locale)
        self.language_box.setCurrentIndex(self.language_box.findData(self.lang))
        self.language_box.currentIndexChanged.connect(
            lambda _: self.set_language(self.language_box.currentData())
        )
        header.addWidget(self.language_box, alignment=Qt.AlignmentFlag.AlignTop)
        outer.addLayout(header)
        outer.addSpacing(5)
        outer.addWidget(_label("Ready to Post", name="title"))
        outer.addSpacing(3)
        self.lead = _label(name="lead")
        outer.addWidget(self.lead)
        outer.addSpacing(20)

        self.drop = QFrame()
        self.drop.setObjectName("drop")
        drop_layout = QVBoxLayout(self.drop)
        drop_layout.setContentsMargins(19, 14, 19, 14)
        drop_layout.setSpacing(5)
        self.drop_title = _label(name="section")
        self.drop_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        drop_layout.addWidget(self.drop_title)
        self.drop_note = _label(muted=True)
        self.drop_note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        drop_layout.addWidget(self.drop_note)
        drop_layout.addSpacing(4)
        self.open_button = QPushButton()
        self.open_button.setObjectName("primary")
        self.open_button.clicked.connect(self.choose)
        drop_layout.addWidget(self.open_button, alignment=Qt.AlignmentFlag.AlignHCenter)
        outer.addWidget(self.drop)
        outer.addSpacing(12)

        self.summary = QFrame()
        self.summary.setObjectName("panel")
        summary_layout = QVBoxLayout(self.summary)
        summary_layout.setContentsMargins(15, 12, 15, 12)
        summary_layout.setSpacing(6)
        self.file_name = _label(name="section")
        self.metrics = _label(name="metric")
        self.file_name.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.metrics.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.decode_button = QPushButton()
        self.decode_button.clicked.connect(self.start_decode)
        summary_layout.addWidget(self.file_name)
        summary_layout.addWidget(self.metrics)
        summary_layout.addWidget(self.decode_button, alignment=Qt.AlignmentFlag.AlignLeft)
        self.summary.hide()
        outer.addWidget(self.summary)

        self.notice = _label(name="notice")
        self.notice.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        outer.addWidget(self.notice)
        outer.addSpacing(17)
        self.platform_title = _label(name="section")
        outer.addWidget(self.platform_title)
        outer.addSpacing(8)

        self.grid = QGridLayout()
        self.grid.setHorizontalSpacing(10)
        self.grid.setVerticalSpacing(10)
        outer.addLayout(self.grid)
        self.cards = [_Card(platform, self.lang) for platform in _PLATFORMS]
        self._layout_cards()
        outer.addStretch(1)
        outer.addSpacing(17)
        self.footer = _label(name="footer")
        outer.addWidget(self.footer)
        self.open_shortcut = QShortcut(QKeySequence.StandardKey.Open, self)
        self.open_shortcut.activated.connect(self.choose)
        self._retranslate()
        self.open_button.setFocus()

    def set_language(self, lang: str) -> None:
        """Update presentation from cached data, without touching the file."""
        if lang not in _LANGUAGES or lang == self.lang:
            return
        self.lang = lang
        index = self.language_box.findData(lang)
        if self.language_box.currentIndex() != index:
            self.language_box.setCurrentIndex(index)
        self._retranslate()

    def _retranslate(self) -> None:
        label = _tr(self.lang, "select_language")
        self.language_box.setAccessibleName(label)
        self.language_box.setToolTip(label)
        for widget, key in (
            (self.brand, "brand"), (self.lead, "lead"), (self.drop_title, "drop"),
            (self.drop_note, "local"), (self.open_button, "choose"),
            (self.decode_button, "decode"), (self.platform_title, "platform_checks"),
            (self.footer, "footer"),
        ):
            widget.setText(_tr(self.lang, key))
        self._render_results()
        self._render_notice()

    def _layout_cards(self) -> None:
        count = 3 if self.width() >= 850 else 1
        if count == self.columns:
            return
        self.columns = count
        for card in self.cards:
            self.grid.removeWidget(card)
        for i, card in enumerate(self.cards):
            self.grid.addWidget(card, i // count, i % count)
        for i in range(3):
            self.grid.setColumnStretch(i, 1 if i < count else 0)

    def resizeEvent(self, event: Any) -> None:
        super().resizeEvent(event)
        if hasattr(self, "cards"):
            self._layout_cards()

    def choose(self) -> None:
        if self.worker or self.close_pending:
            return
        filters = (
            _tr(self.lang, "files")
            + " (*.mp4 *.mov *.m4v *.mkv *.webm *.avi *.mpeg *.mpg *.mts *.m2ts *.ts);;"
            + _tr(self.lang, "all_files") + " (*)"
        )
        translator = QTranslator()
        locale = QLocale("pt_BR" if self.lang == "pt-BR" else "en_US")
        location = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
        installed = translator.load(locale, "qtbase", "_", location) and QApplication.installTranslator(translator)
        try:
            path, _ = QFileDialog.getOpenFileName(
                self, _tr(self.lang, "choose"), "", filters,
                options=QFileDialog.Option.DontUseNativeDialog,
            )
        finally:
            if installed:
                QApplication.removeTranslator(translator)
        if path:
            self.load_file(path)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if self.worker or self.close_pending:
            return
        urls = event.mimeData().urls()
        if len(urls) == 1 and urls[0].isLocalFile():
            _state(self.drop, "hovered", True)
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragLeaveEvent(self, event: Any) -> None:
        _state(self.drop, "hovered", False)
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:
        _state(self.drop, "hovered", False)
        urls = event.mimeData().urls()
        if not self.worker and len(urls) == 1 and urls[0].isLocalFile():
            event.acceptProposedAction()
            self.load_file(urls[0].toLocalFile())
        else:
            event.ignore()

    def _notice(self, key: str, tone: str = "info", **values: Any) -> None:
        self._notice_state = (key, tone, values)
        self._render_notice()

    def _render_notice(self) -> None:
        key, tone, values = self._notice_state
        message = _tr(self.lang, key, **values)
        if "error" in values:
            error = values["error"]
            error_lang = values["error_lang"]
            if isinstance(error, str) and error in {"no_access", "unexpected"}:
                detail = _tr(self.lang, error)
            elif hasattr(error, "localized"):
                detail = error.localized(self.lang)
            elif self.lang == error_lang:
                detail = str(error)
            else:
                detail = _tr(self.lang, "error_other_language", language=_LANGUAGES[error_lang])
            if detail:
                message += " " + detail
        self.notice.setText(message)
        self.notice.setAccessibleName(message)
        _state(self.notice, "tone", tone)

    def _set_busy(self, busy: bool) -> None:
        self.open_button.setEnabled(not busy)
        self.open_shortcut.setEnabled(not busy)
        self.decode_button.setEnabled(not busy)

    def load_file(self, value: str | Path) -> None:
        """Open a local file without retaining selection history."""
        if self.worker or self.close_pending:
            return
        path = Path(value).expanduser()
        self.path = None
        self.metadata = None
        self._render_results()
        if not path.is_file():
            self._notice("invalid_path", "error")
            return
        self._notice("reading", name=path.name)
        self._start_worker("probe", path)

    def start_decode(self) -> None:
        if self.path is not None and not self.worker and not self.close_pending:
            self._notice("decoding")
            self._start_worker("decode", self.path)

    def _start_worker(self, mode: str, path: Path) -> None:
        worker = _VideoWorker(mode, path, self.lang, self)
        worker.result.connect(self._on_result)
        worker.failure.connect(self._on_failure)
        worker.finished.connect(self._on_finished)
        self.worker = worker
        self._set_busy(True)
        worker.start()

    def _on_result(self, mode: str, payload: Any) -> None:
        if self.close_pending:
            return
        if mode == "decode":
            self._notice("decode_ok", "ok")
            return
        if self.worker is None:
            return
        self.path = self.worker.path
        self.metadata = payload
        self._render_results()
        self._notice("meta_ok", "ok")

    def _render_results(self) -> None:
        metadata = self.metadata
        if metadata is None or self.path is None:
            self.summary.hide()
            for card in self.cards:
                card.fill(None, self.lang)
            return
        self.file_name.setText(self.path.name)
        dims = f"{metadata['width']} × {metadata['height']}"
        video_codec = (str(metadata["video_codec"]).upper()
                       if metadata.get("video_codec") else _tr(self.lang, "unknown_codec"))
        if metadata.get("has_audio"):
            codec = metadata.get("audio_codec")
            audio = (_tr(self.lang, "audio_codec", codec=str(codec).upper())
                     if codec else _tr(self.lang, "audio_present"))
        else:
            audio = _tr(self.lang, "no_audio")
        self.metrics.setText("  ·  ".join((
            _duration(metadata.get("duration"), self.lang), dims,
            _fps(metadata.get("fps"), self.lang), video_codec, audio,
        )))
        for card, result in zip(self.cards, evaluate(metadata, lang=self.lang)):
            card.fill(result, self.lang)
        self.summary.show()

    def _on_failure(self, mode: str, error_lang: str, error: Any) -> None:
        if not self.close_pending:
            self._notice("decode_error" if mode == "decode" else "probe_error",
                         "error", error_lang=error_lang, error=error)

    def _on_finished(self) -> None:
        if self.worker:
            self.worker.deleteLater()
            self.worker = None
        self._set_busy(False)
        if self.close_pending:
            QTimer.singleShot(0, self.close)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.worker is not None and self.worker.isRunning():
            self.close_pending = True
            event.ignore()
            self._notice("closing")
            return
        super().closeEvent(event)


def _apply_theme(app: QApplication) -> None:
    app.setStyle("Fusion")
    palette = QPalette()
    for name, hex_value in {
        "Window": "#111216", "WindowText": "#eaebf0", "Base": "#191b21",
        "AlternateBase": "#20222a", "Text": "#eaebf0", "Button": "#252733",
        "ButtonText": "#ededf5", "ToolTipBase": "#232530", "ToolTipText": "#ededf5",
        "Highlight": "#454367", "HighlightedText": "#ffffff", "Link": "#bbb6ff",
    }.items():
        palette.setColor(getattr(QPalette.ColorRole, name), QColor(hex_value))
    app.setPalette(palette)
    app.setStyleSheet(STYLE)


def main() -> int:
    app = QApplication(sys.argv)
    _apply_theme(app)
    app.setApplicationName("Ready to Post")
    window = MainWindow()
    window.show()
    if len(sys.argv) == 2 and not sys.argv[1].startswith("--"):
        QTimer.singleShot(0, lambda: window.load_file(sys.argv[1]))
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

