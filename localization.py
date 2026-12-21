"""Application language preferences and English message catalogue lookup."""
import json
from pathlib import Path
from PyQt6.QtCore import QLocale, QTranslator, QLibraryInfo

ROOT = Path(__file__).resolve().parent
PREFERENCE = ROOT / "language.txt"
_messages = {}
_language = "en"


def preferred_language():
    try:
        lang = PREFERENCE.read_text(encoding="utf-8-sig").strip()
        if lang in ("en", "ru"):
            return lang
    except (OSError, UnicodeError):
        pass
    return "ru" if QLocale.system().name().startswith("ru") else "en"


def set_language(app, lang):
    global _language, _messages
    _language = lang
    _messages = json.loads((ROOT / "ru.json").read_text(encoding="utf-8")) if lang == "ru" else {}
    QLocale.setDefault(QLocale(lang))
    if hasattr(app, "qt_translator"):
        app.removeTranslator(app.qt_translator)
    app.qt_translator = QTranslator(app)
    path = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    if lang == "ru" and app.qt_translator.load("qtbase_ru", path):
        app.installTranslator(app.qt_translator)


def language():
    return _language


def tr_text(message, *args):
    template = _messages.get(message, message)
    return template.format(*args) if args else template
