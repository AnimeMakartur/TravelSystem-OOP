"""Шар представлення TravelSystem (Python + PyQt6).

Програму запускають з головної точки входу Code/Main.py:
    python Main.py [шлях_до_db.json]          — GUI
Цей модуль (app.py) можна запускати й напряму з папки View — поводінка та ж.

База даних завантажується автоматично при старті зі шляху за замовчуванням
(../DataBase/travel_db.json) — без кнопок і діалогів вибору файла. JSON бази
парсить готовий парсер Python (стандартний модуль json, див. db_loader.py).
"""

import os
import sys

from travel_client import appBaseDir

DefaultDb = os.path.join(appBaseDir(), "..", "DataBase", "travel_db.json")


def _displayReachable():
    """Груба перевірка доступності X-дисплея до старту Qt (щоб не падати з qpa-xcb)."""
    if os.environ.get("WAYLAND_DISPLAY"):
        return True
    display = os.environ.get("DISPLAY", "")
    if not display:
        return False
    if display.startswith("unix:"):
        display = display[len("unix:") :]
    host, sep, num = display.rpartition(":")
    if not sep:
        return False
    try:
        n = int(num.split(".")[0])
    except ValueError:
        return False
    if host in ("", "unix"):
        return os.path.exists(f"/tmp/.X11-unix/X{n}")
    import socket

    try:
        with socket.create_connection((host, 6000 + n), timeout=1.5):
            return True
    except OSError:
        return False


def runGui(dbPath=None):
    from PyQt6.QtWidgets import QApplication

    from main_window import AppStyleSheet, MainWindow

    # Headless-fallback актуальний лише на Linux/X11: якщо дисплей не задано/недоступний —
    # не падаємо з "could not connect to display", а переходимо в offscreen із попередженням.
    # На Windows (os.name == "nt") Qt сам використовує рідний плагін "windows", тому
    # перевірку DISPLAY пропускаємо — інакше GUI на голій Windows завжди ставав би offscreen.
    # Перевіряємо навіть коли QT_QPA_PLATFORM=xcb задано примусово (Dockerfile/compose).
    qpa = os.environ.get("QT_QPA_PLATFORM", "")
    if os.name != "nt" and qpa in ("", "xcb", "wayland", "wayland-egl") and not _displayReachable():
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        print(
            "Warning: X display is not available (DISPLAY=%r, WAYLAND_DISPLAY=%r) — GUI started "
            "in headless mode QT_QPA_PLATFORM=offscreen. For a full GUI on Linux — "
            "DISPLAY=:0 (socket /tmp/.X11-unix is forwarded by docker-compose); in Docker on "
            "Windows — VcXsrv/Xming + .env DISPLAY=host.docker.internal:0."
            % (os.environ.get("DISPLAY", ""), os.environ.get("WAYLAND_DISPLAY", ""))
        )

    app = QApplication(sys.argv)
    app.setApplicationName("TravelSystem")
    app.setStyleSheet(AppStyleSheet)
    window = MainWindow(dbPath=dbPath)
    window.show()
    return app.exec()


def main():
    args = sys.argv[1:]
    db = args[0] if args else os.path.normpath(DefaultDb)
    sys.exit(runGui(db))


if __name__ == "__main__":
    main()
