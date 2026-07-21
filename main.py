import sys
import os
import winreg
import json
import shutil
import re
import tempfile
import time
import base64
import locale
try:
    import requests
except ImportError:
    requests = None
try:
    import patoolib
except ImportError:
    patoolib = None
try:
    import win32gui
    import win32api
    import win32con
    import win32gui
    import win32event
    import winerror
except ImportError:
    win32api = None
    win32gui = None
    win32con = None
    win32event = None
    winerror = None
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QComboBox, QListWidget, QPushButton, QStackedWidget, QLabel,
    QTabWidget, QFileDialog, QInputDialog, QMessageBox, QListWidgetItem,
    QDialog, QButtonGroup, QLineEdit, QListView, QStyle, QFrame, QSpacerItem, QSizePolicy, QStackedLayout, QSystemTrayIcon, QMenu
)
from PyQt6.QtCore import Qt, QSize, QRectF, QByteArray, pyqtSignal, QTimer, QPointF, QUrl, QEventLoop, QThread
from PyQt6.QtGui import QIcon, QPixmap, QPainter, QBrush, QColor, QPalette, QPainterPath, QDesktopServices, QCursor, QPen, QFontMetrics, QAction
from PyQt6.QtSvg import QSvgRenderer
from lib.ui_dialogs import ProfileItemWidget, ProfileDialog, ApiSelectionDialog, ModInfoDialog
from lib.overlay import OverlayController
from lib.translation import Translator
from lib.game_sidebar import CollapsibleGameSidebar
from lib.mod_card import V2ModCard, create_colored_icon, ICON_EDIT, ICON_URL, ICON_UPDATE, ICON_REMOVE, ICON_ADD, ICON_ADD_ALL, ICON_SETTINGS, ICON_INFO, ICON_NONE
import tempfile
from PyQt6.QtNetwork import QNetworkAccessManager, QNetworkRequest
from lib.download_tab import FileSelectionDialog, DownloadProgressDialog
import re
from lib.one_click_dialog import OneClickInstallDialog
from lib.download_manager_panel import DownloadManagerPanel
from collections import OrderedDict
from lib.migoto_config import MigotoConfigManager
from lib.mod_card_widget import MarqueeLabel, ModCardWidget, NoneModCardWidget
from lib.download_worker import DownloadQueueManager, ExtractionThread



def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")

    return os.path.join(base_path, relative_path)

if sys.platform == "win32":
    import subprocess
    if patoolib: 
        original_run = patoolib.util.run

        def run_silently(*args, **kwargs):
            creationflags = subprocess.CREATE_NO_WINDOW
            if 'creationflags' not in kwargs:
                kwargs['creationflags'] = creationflags
            return original_run(*args, **kwargs)
        patoolib.util.run = run_silently

class SingleInstance:
    def __init__(self, name):
        self.mutex = None
        self.mutex_name = name
        self.is_running = False
        self.mutex = win32event.CreateMutex(None, 1, self.mutex_name)
        last_error = win32api.GetLastError()
        if last_error == winerror.ERROR_ALREADY_EXISTS:
            self.is_running = True

    def release(self):
        if self.mutex:
            win32api.CloseHandle(self.mutex)
            self.mutex = None



class IconSyncWorker(QThread):
    def __init__(self, mod_manager_instance, parent=None):
        super().__init__(parent)
        self.mod_manager = mod_manager_instance

    def run(self):
        if not requests:
            print("Módulo 'requests' no disponible. No se pueden sincronizar los íconos.")
            return

        print("Iniciando sincronización de íconos de juegos desde GitHub en segundo plano...")
        headers = {'User-Agent': 'MIMM/1.0'}

        for game_name, game_info in self.mod_manager.game_data.items():
            short_name = game_info['short_name']
            print(f"Procesando íconos para: {game_name} ({short_name})")

            api_url = (
                f"{self.mod_manager.GITHUB_API_BASE_URL}/{self.mod_manager.GITHUB_REPO_OWNER}/"
                f"{self.mod_manager.GITHUB_REPO_NAME}/contents/{self.mod_manager.GITHUB_ICONS_PATH}/{short_name}"
            )
            
            try:
                response = requests.get(api_url, headers=headers, timeout=15)
                response.raise_for_status()
                files_data = response.json()
                
                if not isinstance(files_data, list):
                    print(f"Respuesta inesperada de la API para la carpeta '{short_name}': {files_data.get('message')}")
                    continue

                for file_info in files_data:
                    if file_info['type'] == 'file':
                        file_name = file_info['name']
                        download_url = file_info['download_url']
                        local_icon_path = os.path.join(self.mod_manager.user_icons_path, short_name, file_name)
                        
                        if not os.path.exists(local_icon_path):
                            print(f"El ícono '{file_name}' no existe localmente. Descargando...")
                            self.mod_manager._download_icon(download_url, local_icon_path)

            except requests.RequestException as e:
                print(f"No se pudo conectar a la API de GitHub para '{short_name}': {e}. Se omitirá la sincronización para este juego.")
            except Exception as e:
                print(f"Ocurrió un error inesperado al procesar '{short_name}': {e}")
        
        print("Sincronización de íconos de juegos finalizada.")


class ProfileItemWidgetV2(QWidget):
    def __init__(self, icon_path, name, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(5, 5, 5, 5)
        layout.setSpacing(12)

        self.avatar_label = QLabel()
        self.avatar_label.setFixedSize(40, 40)
        
        pixmap = QPixmap(icon_path)
        if pixmap.isNull():
            self.avatar_label.setStyleSheet("background-color: #27272a; border-radius: 20px;")
        else:
            target = QPixmap(40, 40)
            target.fill(Qt.GlobalColor.transparent)
            painter = QPainter(target)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            path = QPainterPath()
            path.addEllipse(0, 0, 40, 40)
            painter.setClipPath(path)
            painter.drawPixmap(0, 0, 40, 40, pixmap.scaled(40, 40, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation))
            painter.end()
            self.avatar_label.setPixmap(target)

        self.name_label = QLabel(name)
        self.name_label.setStyleSheet("font-size: 11pt; font-weight: bold; color: #e2e8f0; background: transparent;")

        layout.addWidget(self.avatar_label)
        layout.addWidget(self.name_label)
        layout.addStretch()

class ModManager(QMainWindow):
    ICON_ADD = "PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNCIgaGVpZ2h0PSIyNCIgdmlld0JveD0iMCAwIDI0IDI0IiBmaWxsPSJub25lIiBzdHJva2U9ImN1cnJlbnRDb2xvciIgc3Ryb2tlLXdpZHRoPSIyIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiPjxsaW5lIHgxPSIxMiIgeTE9IjUiIHgyPSIxMiIgeTI9IjE5Ii8+PGxpbmUgeDE9IjUiIHkxPSIxMiIgeDI9IjE5IiB5Mj0iMTIiLz48L3N2Zz4="
    ICON_EDIT = "PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNCIgaGVpZ2h0PSIyNCIgdmlld0JveD0iMCAwIDI0IDI0IiBmaWxsPSJub25lIiBzdHJva2U9ImN1cnJlbnRDb2xvciIgc3Ryb2tlLXdpZHRoPSIyIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiPjxwYXRoIGQ9Ik0xMiAzSDVhMiAyIDAgMCAwLTIgMnYxNGEyIDIgMCAwIDAgMiAyaDE0YTIgMiAwIDAgMCAyLTJ2LTciLz48cGF0aCBkPSJNMTguMzcgMi42M2EyLjEyMSAyLjEyMSAwIDAgMSAzIDNMMTIgMTVsLTQgMSAxLTQgOS4zNy05LjM3eiIvPjwvc3ZnPg=="
    ICON_REMOVE = "PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNCIgaGVpZ2h0PSIyNCIgdmlld0JveD0iMCAwIDI0IDI0IiBmaWxsPSJub25lIiBzdHJva2U9ImN1cnJlbnRDb2xvciIgc3Ryb2tlLXdpZHRoPSIyIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiPjxwYXRoIGQ9Ik0zIDZoMTgiLz48cGF0aCBkPSJNMTkgNnYxNGEyIDIgMCAwIDEtMiAySDdhMiAyIDAgMCAxLTItMlY2aDE0WiIvPjxwYXRoIGQ9Ik0xMCAxMXY2Ii8+PHBhdGggZD0iTTE0IDExdjYiLz48L3N2Zz4="
    ICON_URL = "PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNCIgaGVpZ2h0PSIyNCIgdmlld0JveD0iMCAwIDI0IDI0IiBmaWxsPSJub25lIiBzdHJva2U9ImN1cnJlbnRDb2xvciIgc3Ryb2tlLXdpZHRoPSIyIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiPjxjaXJjbGUgY3g9IjEyIiBjeT0iMTIiIHI9IjEwIj48L2NpcmNsZT48bGluZSB4MT0iMiIgeTE9IjEyIiB4Mj0iMjIiIHkyPSIxMiI+PC9saW5lPjxwYXRoIGQ9Ik0xMiAyYTE1LjMgMTUuMyAwIDAgMSA0IDEwIDE1LjMgMTUuMyAwIDAgMS00IDEwIDE1LjMgMTUuMyAwIDAgMS00LTEwIDE1LjMgMTUuMyAwIDAgMSA0LTEweiI+PC9wYXRoPjwvc3ZnPg=="
    ICON_UPDATE = "PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNCIgaGVpZ2h0PSIyNCIgdmlld0JveD0iMCAwIDI0IDI0IiBmaWxsPSJub25lIiBzdHJva2U9ImN1cnJlbnRDb2xvciIgc3Ryb2tlLXdpZHRoPSIyIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiPjxwb2x5bGluZSBwb2ludHM9IjIzIDQgMjMgMTAgMTcgMTAiPjwvcG9seWxpbmU+PHBvbHlsaW5lIHBvaW50cz0iMSAyMCAxIDE0IDcgMTQiPjwvcG9seWxpbmU+PHBhdGggZD0iTTMuNTEgOWE5IDkgMCAwIDEgMTQuODUtMy4zNkwyMyAxME0xIDE0bDQuNjQgNC4zNkE5IDkgMCAwIDAgMjAuNDkgMTUiPjwvcGF0aD48L3N2Zz4="
    ICON_NONE = "PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNCIgaGVpZ2h0PSIyNCIgdmlld0JveD0iMCAwIDI0IDI0IiBmaWxsPSJub25lIiBzdHJva2U9ImN1cnJlbnRDb2xvciIgc3Ryb2tlLXdpZHRoPSIyIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiPjxjaXJjbGUgY3g9IjEyIiBjeT0iMTIiIHI9IjEwIj48L2NpcmNsZT48bGluZSB4MT0iMTUiIHkxPSI5IiB4Mj0iOSIgeTI9IjE1Ij48L2xpbmU+PGxpbmUgeDE9IjkiIHkxPSI5IiB4Mj0iMTUiIHkyPSIxNSI+PC9saW5lPjwvc3ZnPg=="
    ICON_SEARCH = "PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNCIgaGVpZ2h0PSIyNCIgdmlld0JveD0iMCAwIDI0IDI0IiBmaWxsPSJub25lIiBzdHJva2U9ImN1cnJlbnRDb2xvciIgc3Ryb2tlLXdpZHRoPSIyIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiPjxjaXJjbGUgY3g9IjExIiBjeT0iMTEiIHI9IjgiPjwvY2lyY2xlPjxsaW5lIHgxPSIyMSIgeTE9IjIxIiB4Mj0iMTYuNjUiIHkyPSIxNi42NSI+PC9saW5lPjwvc3ZnPg=="
    ICON_LIKE = "PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNCIgaGVpZHRoPSIyNCIgdmlld0JveD0iMCAwIDI0IDI0IiBmaWxsPSJub25lIiBzdHJva2U9ImN1cnJlbnRDb2xvciIgc3Ryb2tlLXdpZHRoPSIyIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiPjxwYXRoIGQ9Ik0xNCA5VjVhMyAzIDAgMCAwLTMtM2wtNCA5djExaDExLjI4YTIgMiAwIDAgMCAyLTEuN2wxLjM4LTlhMiAyIDAgMCAwLTItMi4zeiI+PC9wYXRoPjxwYXRoIGQ9Ik03IDIyaC0zYTIgMiAwIDAgMS0yLTJ2LTdhMiAyIDAgMCAxIDItMmgzIj48L3BhdGg+PC9zdmc+"
    ICON_DOWNLOAD = "PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNCIgaGVpZHRoPSIyNCIgdmlld0JveD0iMCAwIDI0IDI0IiBmaWxsPSJub25lIiBzdHJva2U9ImN1cnJlbnRDb2xvciIgc3Ryb2tlLXdpZHRoPSIyIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiPjxwYXRoIGQ9Ik0yMSAxNXY0YTIgMiAwIDAgMS0yIDJINWEyIDIgMCAwIDEtMi0ydi00Ij48L3BhdGg+PHBvbHlsaW5lIHBvaW50cz0iNyAxMCAxMiAxNSAxNyAxMCI+PC9wb2x5bGluZT48bGluZSB4MT0iMTIiIHkxPSIxNSIgeDI9IjEyIiB5Mj0iMyI+PC9saW5lPjwvc3ZnPg=="
    ICON_VIEWS = "PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNCIgaGVpZHRoPSIyNCIgdmlld0JveD0iMCAwIDI0IDI0IiBmaWxsPSJub25lIiBzdHJva2U9ImN1cnJlbnRDb2xvciIgc3Ryb2tlLXdpZHRoPSIyIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiPjxwYXRoIGQ9Ik0xIDEycy41LTggMTEtOCAxMSA4IDExIDgtLjUtOC0xMS04LTExIDgtMTEgOHoiPjwvcGF0aD48Y2lyY2xlIGN4PSIxMiIgY3k9IjEyIiByPSIzIj48L2NpcmNsZT48L3N2Zz4="
    ICON_ADD_ALL = "PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNCIgaGVpZzh0PSIyNCIgdmlld0JveD0iMCAwIDI0IDI0IiBmaWxsPSJub25lIiBzdHJva2U9ImN1cnJlbnRDb2xvciIgc3Ryb2tlLXdpZHRoPSIyIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiPjxyZWN0IHg9IjMiIHk9IjMiIHdpZHRoPSI3IiBoZWlnaHQ9IjciPjwvcmVjdD48cmVjdCB4PSIxNCIgeT0iMyIgd2lkdGg9IjciIGhlaWdodD0iNyI+PC9yZWN0PjxyZWN0IHg9IjMiIHk9IjE0IiB3aWR0aD0iNyIgaGVpZ2h0PSI3Ij48L3JlY3Q+PGxpbmUgeDE9IjE3IiB5MT0iMTQiIHgyPSIxNyIgeTI9IjIxIj48L2xpbmU+PGxpbmUgeDE9IjE0IiB5MT0iMTcuNSIgeDI9IjIxIiB5Mj0iMTcuNSI+PC9saW5lPjwvc3ZnPg=="
    GITHUB_API_BASE_URL = "https://api.github.com/repos"
    GITHUB_REPO_OWNER = "RoberthMZ"
    GITHUB_REPO_NAME = "MIMM"
    GITHUB_ICONS_PATH = "icons"

    def __init__(self, startup_url=None):
        super().__init__()
        self.config = {}
        self.profiles = {}
        self.translator = None
        self.is_quitting = False
        self.startup_url_to_process = startup_url

    def initialize_application(self):
        self._ensure_protocol_is_registered()
        self.app_root_path = os.path.dirname(os.path.abspath(sys.argv[0]))
        translations_path = resource_path(os.path.join("lib", "lang"))
        self.user_icons_path = resource_path("icons") 
        self.app_data_path = os.path.join(os.getenv('APPDATA'), "MIMM")
        os.makedirs(self.app_data_path, exist_ok=True)
        self.icons_cache_path = os.path.join(self.app_data_path, "icons_cache")
        os.makedirs(self.icons_cache_path, exist_ok=True)
        self.translator = Translator(translations_path)
        self.config = self.load_config()
        if "language" not in self.config:
            try:
                system_lang, _ = locale.getdefaultlocale()
                lang_code = system_lang.split('_')[0].lower() 
                
                supported_languages = ['es', 'en', 'pt', 'zh', 'ru']
                if lang_code in supported_languages:
                    initial_lang = lang_code
                else:
                    initial_lang = 'en'
            except Exception:
                initial_lang = 'en'
            self.config['language'] = initial_lang
            self.save_config()
        else:
            initial_lang = self.config.get("language")

        self.translator.set_language(initial_lang)
        self.translator.language_changed.connect(self.retranslate_ui)
        self.setWindowTitle(self.translator.translate("window_title"))
        self.setGeometry(100, 100, 1335, 700)
        self.default_icon_path = os.path.join(self.user_icons_path, "Others", "default.png")
        self.xxmi_path = self.find_xxmi_path()
        self.management_folder_name = ".MIMM"
        self.root_namespace = "MIMM"
        self.migoto_config = MigotoConfigManager(self.root_namespace)
        self.game_data = {
             "Genshin Impact": { "folder": "GIMI", "short_name": "GI", "game_id": 8552, "categories": {
                "Personajes": {"t_key": "category_characters", "type": "api", "id": 18140},
                "Armas": {"t_key": "category_weapons", "type": "manual_icon", "api_id": 18137},
                "Otros": {"t_key": "category_others", "type": "direct_management", "api_id": 12526, "sub_categories": [
                    {"name": "UI", "t_key": "category_sub_ui", "id": 22474},
                    {"name": "Objetos", "t_key": "category_sub_objects", "id": 18310},
                    {"name": "Entidades", "t_key": "category_sub_entities", "id": 22725},
                    {"name": "Gadget", "t_key": "category_sub_gadget", "id": 23574},
                    {"name": "Waverider", "t_key": "category_sub_waverider", "id": 24279}
                ]}
            }},
            "Honkai: Star Rail": { "folder": "SRMI", "short_name": "HSR", "game_id": 18366, "categories": {
                "Personajes": {"t_key": "category_characters", "type": "api", "id": 22832},
                "Armas": {"t_key": "category_weapons", "type": "manual_icon", "api_id": 22833},
                "Otros": {"t_key": "category_others", "type": "direct_management", "api_id": 22628, "sub_categories": [
                    {"name": "UI", "t_key": "category_sub_ui", "id": 22830},
                    {"name": "Objetos", "t_key": "category_sub_objects", "id": 22829}
                ]}
            }},
            "Wuthering Waves": { "folder": "WWMI", "short_name": "WW", "game_id": 20357, "categories": {
                "Personajes": {"t_key": "category_characters", "type": "api", "id": 29524},
                "Otros": {"t_key": "category_others", "type": "direct_management", "api_id": 29493, "sub_categories": [
                    {"name": "UI", "t_key": "category_sub_ui", "id": 29496}
                ]}
            }},
            "Zenless Zone Zero": { "folder": "ZZMI", "short_name": "ZZZ", "game_id": 19567, "categories": {
                "Personajes": {"t_key": "category_characters", "type": "api", "id": 30305},
                "Bangboos": {"t_key": "category_bangboos", "type": "api", "id": 30702},
                "Otros": {"t_key": "category_others", "type": "direct_management", "api_id": 29874, "sub_categories": [
                    {"name": "UI", "t_key": "category_sub_ui", "id": 30395}
                ]}
            }}
        }
        for game in self.game_data.values():
            os.makedirs(os.path.join(self.user_icons_path, game['short_name']), exist_ok=True)
        os.makedirs(os.path.join(self.user_icons_path, "Others"), exist_ok=True)
        os.makedirs(os.path.join(self.user_icons_path, "Games"), exist_ok=True)
        self._sync_game_icons_from_github()
        self.profiles = self.load_profiles()
        self.current_game = ""
        self.current_category = None
        self._reconcile_all_profile_inis()
        self.category_widgets = {}
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.layout = QHBoxLayout(self.central_widget)
        self.setup_ui()
        self.download_queue_manager = DownloadQueueManager(self)
        self.download_manager_panel = DownloadManagerPanel(self.download_queue_manager, self)
        self.download_queue_manager.panel = self.download_manager_panel
        self.overlay_controller = OverlayController(self, self.translator)
        self.overlay_controller.mod_state_changed_from_overlay.connect(self.on_mod_state_changed_from_overlay)
        self._setup_tray_icon()
        self.command_file_path = os.path.join(self.app_data_path, "mimm_command.lock")
        self.command_check_timer = QTimer(self)
        self.command_check_timer.timeout.connect(self._check_for_command_file)
        self.command_check_timer.start(1500) 
        if not self.xxmi_path: 
            self.show_path_error()
        else:
            # Load the active game from CollapsibleGameSidebar
            self.on_game_changed(self.game_sidebar.active_game)
        
        if self.startup_url_to_process:
            print(f"ModManager inicializado con una URL: {self.startup_url_to_process}. Esperando para procesar...")
            QTimer.singleShot(250, lambda: self.process_startup_url(self.startup_url_to_process))

    def _sanitize_filename(self, name): return re.sub(r'[\\/*?:"<>|]', "", name)

    def _create_colored_icon(self, base64_svg, color):
        svg_data = base64.b64decode(base64_svg)
        svg_str = svg_data.decode('utf-8')
        
        colored_svg_str = svg_str.replace('currentColor', color.name())
        
        qt_svg_data = QByteArray(colored_svg_str.encode('utf-8'))
        pixmap = QPixmap()
        pixmap.loadFromData(qt_svg_data, 'svg')
        
        return QIcon(pixmap)
    
    def _download_icon(self, download_url, local_path):
        try:
            os.makedirs(os.path.dirname(local_path), exist_ok=True)
            response_icon = requests.get(download_url, timeout=15)
            response_icon.raise_for_status()
            with open(local_path, 'wb') as f:
                f.write(response_icon.content)
            print(f"Icono descargado y guardado en: {local_path}")
            return True
        except requests.RequestException as e:
            print(f"Error al descargar el ícono desde {download_url}: {e}")
            return False

    def _sync_game_icons_from_github(self):
        self.icon_sync_thread = IconSyncWorker(self)
        self.icon_sync_thread.start()
    
    def update_xxmi_path(self, new_path):
        if os.path.isdir(new_path):
            self.config["xxmi_path"] = new_path
            self.save_config()
            self.xxmi_path = new_path
            QMessageBox.information(self, "Ruta Actualizada", "La ruta de XXMI Launcher ha sido actualizada.")
        else:
            QMessageBox.warning(self, "Ruta Inválida", "La ruta seleccionada no es un directorio válido.")

    def _check_for_one_click_command(self):
        if not os.path.exists(self.command_file_path):
            return
        try:
            with open(self.command_file_path, 'r') as f:
                url = f.read().strip()
            os.remove(self.command_file_path)

            if not url.startswith("MIMM:"):
                return
            
            print(f"Comando 1-Click detectado: {url}")

            match = re.search(r'mmdl/(\d+),Mod,(\d+)', url)
            if match:
                file_id, mod_id = match.groups()
                self.showNormal()
                self.activateWindow()
                
                dialog = OneClickInstallDialog(mod_id, file_id, self)
                dialog.exec()

        except Exception as e:
            print(f"Error procesando el archivo de comando 1-Click: {e}")
            if os.path.exists(self.command_file_path):
                os.remove(self.command_file_path) 

    def retranslate_ui(self):
        self.setWindowTitle(self.translator.translate("window_title"))
        self.game_title_label.setText(self.translator.translate("select_game_title"))
        self.category_title_label.setText(self.translator.translate("categories_title"))
        self.add_profile_button.setToolTip(self.translator.translate("add_profile_tooltip"))
        self.add_all_profiles_button.setToolTip(self.translator.translate("add_all_profiles_tooltip"))
        self.edit_profile_button.setToolTip(self.translator.translate("edit_profile_tooltip"))
        self.remove_profile_button.setToolTip(self.translator.translate("remove_profile_tooltip"))
        if self.current_game:
            self.update_category_ui(self.current_game)
        if hasattr(self, 'tray_menu_actions'):
            for key, action in self.tray_menu_actions.items():
                action.setText(self.translator.translate(key))
        if self.workspace.currentWidget():
            list_widget = self.profile_list
            if list_widget and list_widget.currentItem():
                self.display_profile_mods(list_widget.currentItem())

    def setup_ui(self):
        self.setAcceptDrops(True)
        self.setStyleSheet("""
            QMainWindow {
                background-color: #08090a;
            }
            QWidget#SidebarMenu {
                background-color: #0c0d12;
                border-right: 1px solid #1e202c;
            }
            QWidget#MainContent {
                background-color: #08090a;
            }
            QLabel {
                color: #e2e8f0;
            }
            QListWidget {
                background-color: transparent;
                border: none;
                outline: none;
            }
            QListWidget::item {
                border-radius: 8px;
                padding: 6px;
                background-color: transparent;
                color: #94a3b8;
            }
            QListWidget::item:hover {
                background-color: #1e202c;
                color: #ffffff;
            }
            QListWidget::item:selected {
                background-color: #27272a;
                color: #ffffff;
            }
            QLineEdit {
                background-color: #15161d;
                border: 1px solid #2d3748;
                border-radius: 6px;
                color: #ffffff;
                padding: 6px 10px;
            }
            QLineEdit:focus {
                border-color: #cbd5e1;
            }
        """)

        # Collapsible Game Sidebar (leftmost)
        app_icon_path = os.path.join(self.app_root_path, "app_icon.ico")
        games_icons_dir = os.path.join(self.user_icons_path, "Games")
        last_game = self.config.get("last_game")
        initial_game = last_game if last_game in self.game_data else list(self.game_data.keys())[0]
        self.game_sidebar = CollapsibleGameSidebar(self.game_data, initial_game, app_icon_path, games_icons_dir, parent=self)
        self.game_sidebar.game_changed.connect(self.on_game_changed)
        self.layout.addWidget(self.game_sidebar)

        # Navigation Menu Sidebar
        self.nav_sidebar = QFrame()
        self.nav_sidebar.setObjectName("SidebarMenu")
        self.nav_sidebar.setFixedWidth(220)
        nav_layout = QVBoxLayout(self.nav_sidebar)
        nav_layout.setContentsMargins(15, 20, 15, 20)
        nav_layout.setSpacing(15)

        self.game_title_label = QLabel("Wuthering Waves") # Will update on game change
        self.game_title_label.setStyleSheet("font-size: 16pt; font-weight: 800; color: #f8fafc; margin-bottom: 10px;")
        nav_layout.addWidget(self.game_title_label)

        # Navigation options
        self.nav_buttons = {}
        nav_options = [
            ("📁 Mod Manager", "manager"),
            ("🌐 Mod Browser", "browser"),
            ("⚙️ Settings", "settings"),
            ("ℹ️ Info", "info")
        ]
        
        for label, tab_id in nav_options:
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setFixedHeight(40)
            btn.setStyleSheet("""
                QPushButton {
                    background-color: transparent;
                    color: #94a3b8;
                    border: none;
                    border-radius: 6px;
                    text-align: left;
                    padding-left: 12px;
                    font-size: 10.5pt;
                    font-weight: bold;
                    outline: none;
                }
                QPushButton:hover {
                    background-color: #1e202c;
                    color: #ffffff;
                }
                QPushButton:checked {
                    background-color: #27272a;
                    color: #ffffff;
                }
            """)
            btn.clicked.connect(self.on_nav_clicked)
            nav_layout.addWidget(btn)
            self.nav_buttons[tab_id] = btn

        nav_layout.addStretch()

        # Launch Button
        self.launch_btn = QPushButton("LAUNCH XXMI")
        self.launch_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.launch_btn.setFixedHeight(45)
        self.launch_btn.setStyleSheet("""
            QPushButton {
                background-color: #cbd5e1;
                color: #000000;
                font-weight: 800;
                font-size: 11pt;
                border: none;
                border-radius: 8px;
                outline: none;
            }
            QPushButton:hover {
                background-color: #f1f5f9;
            }
            QPushButton:pressed {
                background-color: #94a3b8;
            }
        """)
        self.launch_btn.clicked.connect(self.launch_game)
        nav_layout.addWidget(self.launch_btn)

        self.layout.addWidget(self.nav_sidebar)

        # Workspace Area
        self.workspace = QStackedWidget()
        self.workspace.setObjectName("MainContent")
        self.layout.addWidget(self.workspace)

        # 1. Mod Manager Page Setup
        self.manager_widget = QWidget()
        manager_layout = QHBoxLayout(self.manager_widget)
        manager_layout.setContentsMargins(0, 0, 0, 0)
        manager_layout.setSpacing(0)

        # Left pane (Profiles List)
        left_pane = QWidget()
        left_pane.setFixedWidth(280)
        left_pane_layout = QVBoxLayout(left_pane)
        left_pane_layout.setContentsMargins(15, 15, 15, 15)
        left_pane_layout.setSpacing(10)

        # Segmented Control: Characters vs Misc / Others
        seg_layout = QHBoxLayout()
        seg_layout.setSpacing(5)
        
        self.cat_char_btn = QPushButton("Characters")
        self.cat_char_btn.setCheckable(True)
        self.cat_char_btn.setChecked(True)
        self.cat_char_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        
        self.cat_misc_btn = QPushButton("Misc / Others")
        self.cat_misc_btn.setCheckable(True)
        self.cat_misc_btn.setCursor(Qt.CursorShape.PointingHandCursor)

        seg_stylesheet = """
            QPushButton {
                background-color: #15161d;
                color: #94a3b8;
                border: 1px solid #2d3748;
                border-radius: 6px;
                font-size: 9pt;
                font-weight: bold;
                padding: 6px 12px;
                outline: none;
            }
            QPushButton:hover {
                color: #ffffff;
                border-color: #4b5563;
            }
            QPushButton:checked {
                background-color: #27272a;
                color: #ffffff;
                border-color: #cbd5e1;
            }
        """
        for btn in [self.cat_char_btn, self.cat_misc_btn]:
            btn.setStyleSheet(seg_stylesheet)
            seg_layout.addWidget(btn)
        left_pane_layout.addLayout(seg_layout)

        # Connections for Segmented Control
        self.cat_char_btn.clicked.connect(lambda: self.on_category_changed("Personajes"))
        self.cat_misc_btn.clicked.connect(lambda: self.on_category_changed("Otros"))

        # Profile Search Bar
        self.profile_search = QLineEdit()
        self.profile_search.setPlaceholderText("Search profiles...")
        self.profile_search.textChanged.connect(self.filter_profile_list)
        left_pane_layout.addWidget(self.profile_search)

        # Profiles List Widget
        self.profile_list = QListWidget()
        self.profile_list.currentItemChanged.connect(self.display_profile_mods)
        left_pane_layout.addWidget(self.profile_list)

        # Add / Edit / Remove Profile Buttons
        profile_actions_layout = QHBoxLayout()
        profile_actions_layout.setSpacing(8)

        button_size, icon_size = 36, 18
        highlight_color = self.palette().color(QPalette.ColorRole.Highlight)
        button_stylesheet = f"""
            QPushButton {{ outline: none; background-color: #15161d; border: 1px solid #2d3748; border-radius: 6px; }}
            QPushButton:hover {{ background-color: #1e202c; border-color: #cbd5e1; }}
            QPushButton:pressed {{ background-color: #27272a; }}
        """
        self.add_profile_button = QPushButton()
        self.add_profile_button.setToolTip(self.translator.translate("add_profile_tooltip"))
        self.add_profile_button.setIcon(create_colored_icon(ICON_ADD, QColor("#cbd5e1"), icon_size))
        self.add_profile_button.clicked.connect(self.add_profile)

        self.add_all_profiles_button = QPushButton()
        self.add_all_profiles_button.setToolTip(self.translator.translate("add_all_profiles_tooltip"))
        self.add_all_profiles_button.setIcon(create_colored_icon(ICON_ADD_ALL, QColor("#cbd5e1"), icon_size))
        self.add_all_profiles_button.clicked.connect(self.add_all_profiles)

        self.edit_profile_button = QPushButton()
        self.edit_profile_button.setToolTip(self.translator.translate("edit_profile_tooltip"))
        self.edit_profile_button.setIcon(create_colored_icon(ICON_EDIT, QColor("#cbd5e1"), icon_size))
        self.edit_profile_button.clicked.connect(self.edit_profile)

        self.remove_profile_button = QPushButton()
        self.remove_profile_button.setToolTip(self.translator.translate("remove_profile_tooltip"))
        self.remove_profile_button.setIcon(create_colored_icon(ICON_REMOVE, QColor("#ef4444"), icon_size))
        self.remove_profile_button.clicked.connect(self.remove_profile)

        for btn in [self.add_profile_button, self.add_all_profiles_button, self.edit_profile_button, self.remove_profile_button]:
            btn.setFixedSize(button_size, button_size)
            btn.setStyleSheet(button_stylesheet)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            profile_actions_layout.addWidget(btn)

        left_pane_layout.addLayout(profile_actions_layout)
        manager_layout.addWidget(left_pane)

        # Right pane (Active Mods Grid Layout)
        self.right_pane = QWidget()
        self.mods_right_panel_layout = QVBoxLayout(self.right_pane)
        self.mods_right_panel_layout.setContentsMargins(20, 20, 20, 20)
        self.mods_right_panel_layout.setSpacing(15)
        manager_layout.addWidget(self.right_pane)

        self.workspace.addWidget(self.manager_widget)

        # 2. Mod Browser Container (DownloadTab loaded dynamically)
        self.browser_container = QWidget()
        self.browser_layout = QVBoxLayout(self.browser_container)
        self.browser_layout.setContentsMargins(0, 0, 0, 0)
        self.workspace.addWidget(self.browser_container)

        # 3. Settings Tab Container
        self.settings_container = QWidget()
        self.settings_layout = QVBoxLayout(self.settings_container)
        self.settings_layout.setContentsMargins(0, 0, 0, 0)
        self.workspace.addWidget(self.settings_container)

        # 4. Info Tab Container
        self.info_container = QWidget()
        self.info_layout = QVBoxLayout(self.info_container)
        self.info_layout.setContentsMargins(0, 0, 0, 0)
        self.workspace.addWidget(self.info_container)

        # Select Mod Manager by default
        self.nav_buttons["manager"].setChecked(True)
        self.workspace.setCurrentIndex(0)

    def dragEnterEvent(self, event):
        if self.profile_list and self.profile_list.currentItem():
            if event.mimeData().hasUrls():
                event.acceptProposedAction()
                return
        event.ignore()

    def dropEvent(self, event):
        list_widget = self.profile_list
        current_item = list_widget.currentItem()
        if not current_item:
            event.ignore()
            return
            
        profile_name = current_item.data(Qt.ItemDataRole.UserRole)
        category_type = self.category_widgets[self.current_category]['type']
        is_managed_profile = category_type != 'direct_management'

        paths = [url.toLocalFile() for url in event.mimeData().urls()]
        
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        mods_added_count = 0
        try:
            for path in paths:
                if self._process_dropped_item_for_dnd(path, profile_name, is_managed_profile):
                    mods_added_count += 1
        finally:
            QApplication.restoreOverrideCursor()

        if mods_added_count > 0:
            self.save_profiles()
            if is_managed_profile:
                self.update_managed_mods_list(profile_name)
            else:
                self.update_direct_mods_list_cards(profile_name)
            self._simulate_f10_press()
            self.show_message(
                self.translator.translate("dnd_import_complete_title"),
                self.translator.translate("dnd_import_complete_message", count=mods_added_count, name=profile_name)
            )

    def _process_dropped_item_for_dnd(self, source_path, profile_name, is_managed):
        if not os.path.exists(source_path):
            return False

        profile = self.profiles[self.current_game][self.current_category][profile_name]
        is_archive = os.path.isfile(source_path) and any(source_path.lower().endswith(ext) for ext in ['.zip', '.rar', '.7z'])
        is_folder = os.path.isdir(source_path)

        if not is_archive and not is_folder:
            return False
            
        base_name = os.path.basename(source_path)
        mod_name = self._sanitize_filename(base_name.rsplit('.', 1)[0] if is_archive else base_name)

        if any(m.get('name') == mod_name for m in profile.get("mods", [])):
            print(f"Saltando mod duplicado: {mod_name}")
            return False

        info_dialog = ModInfoDialog(mod_info={"display_name": mod_name.replace("_", " ")}, parent=self)
        if not info_dialog.exec():
            return False
        
        details = info_dialog.get_details()
        display_name = details["display_name"] or mod_name

        try:
            if is_managed:
                profile_folder_name = profile['folder_name']
                management_path = self.get_management_path(self.current_game)
                mod_dest_path = os.path.join(management_path, profile_folder_name, mod_name)
            else:
                mods_path = self.get_game_mods_path(self.current_game)
                mod_dest_path = os.path.join(mods_path, mod_name)

            if is_archive:
                with tempfile.TemporaryDirectory() as temp_dir:
                    patoolib.extract_archive(source_path, outdir=temp_dir)
                    extracted_contents = os.listdir(temp_dir)
                    source_mod_folder = temp_dir
                    if len(extracted_contents) == 1 and os.path.isdir(os.path.join(temp_dir, extracted_contents[0])):
                        source_mod_folder = os.path.join(temp_dir, extracted_contents[0])
                    shutil.copytree(source_mod_folder, mod_dest_path)
            else: 
                shutil.copytree(source_path, mod_dest_path)
            
            icon_path = self._copy_icon_to_cache(details['icon_source_path'], f"mod_{profile_name}_{mod_name}")
            
            if is_managed:
                slot_id = len(profile.get("mods", [])) + 1
                for root, _, files in os.walk(mod_dest_path):
                    for file in files:
                        if file.lower().endswith('.ini'):
                            self._rewrite_ini_file(os.path.join(root, file), slot_id, profile['folder_name'], mod_name)
                
                new_mod_info = {"name": mod_name, "path": mod_dest_path, "slot_id": slot_id, "display_name": display_name, "creator": details["creator"], "url": details["url"], "icon": icon_path}
            else:
                new_mod_info = {"name": mod_name, "folder_name": mod_name, "display_name": display_name, "creator": details["creator"], "url": details["url"], "icon": icon_path}
            
            profile["mods"].append(new_mod_info)
            return True

        except Exception as e:
            QMessageBox.critical(
                self,
                self.translator.translate("dnd_import_error_title"),
                self.translator.translate("dnd_import_error_message", name=base_name, e=e)
            )
            if 'mod_dest_path' in locals() and os.path.exists(mod_dest_path):
                self._safe_remove_directory(mod_dest_path)
            return False

    def find_xxmi_path(self):
        saved_path = self.config.get("xxmi_path")
        if saved_path and os.path.isdir(saved_path): return saved_path
        auto_path = self.scan_common_locations()
        if auto_path: self.config["xxmi_path"] = auto_path; self.save_config(); return auto_path
        reply = QMessageBox.information(self, self.translator.translate("title_initial_setup"), self.translator.translate("msg_xxmi_not_found"), QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel)
        if reply == QMessageBox.StandardButton.Ok:
            user_path = QFileDialog.getExistingDirectory(self, self.translator.translate("title_select_xxmi_folder"))
            if user_path and os.path.isdir(user_path): self.config["xxmi_path"] = user_path; self.save_config(); return user_path
        return None
        
    def scan_common_locations(self):
        target_folder = "XXMI Launcher"
        path_vars = ['LOCALAPPDATA', 'APPDATA', 'ProgramFiles', 'ProgramFiles(x86)']
        for var in path_vars:
            path = os.getenv(var)
            if path and os.path.isdir(path):
                full_path = os.path.join(path, target_folder)
                if os.path.isdir(full_path) and os.path.isdir(os.path.join(full_path, "GIMI")): return full_path
        return None

    def show_path_error(self):
        QMessageBox.critical(self, self.translator.translate("title_error"), self.translator.translate("msg_invalid_xxmi_path"))
        sys.exit()
    


    def edit_direct_mod_info(self, profile_name, mod_info):
        dialog = ModInfoDialog(mod_info, self)
        if dialog.exec():
            details = dialog.get_details()
            profile = self.profiles[self.current_game][self.current_category][profile_name]
            for i, mod in enumerate(profile["mods"]):
                if mod["folder_name"] == mod_info["folder_name"]:
                    profile["mods"][i]["display_name"] = details["display_name"] or mod_info["name"]
                    profile["mods"][i]["creator"] = details["creator"]
                    profile["mods"][i]["url"] = details["url"]
                    if details["icon_source_path"] and details["icon_source_path"] != mod_info.get("icon"):
                        new_icon_path = self._copy_icon_to_cache(details["icon_source_path"], f"mod_{profile_name}_{mod_info['folder_name']}")
                        old_icon = mod_info.get('icon')
                        if old_icon and os.path.exists(old_icon) and self.icons_cache_path in old_icon:
                            os.remove(old_icon)
                        profile["mods"][i]["icon"] = new_icon_path
                    break
            self.save_profiles()
            self.update_direct_mods_list_cards(profile_name)

    def update_category_ui(self, game_name):
        self.category_widgets.clear()
        categories = self.game_data[game_name]["categories"]
        for original_name, data in categories.items():
            self.category_widgets[original_name] = {"list": self.profile_list, "type": data["type"]}
        self.current_category = None
        # Select "Personajes" by default
        if "Personajes" in categories:
            self.cat_char_btn.setChecked(True)
            self.cat_misc_btn.setChecked(False)
            self.on_category_changed("Personajes")
        else:
            first = list(categories.keys())[0]
            self.on_category_changed(first)
    def update_profile_list(self, select_profile_name=None):
        if not self.current_game or not self.current_category: return
        list_widget = self.profile_list
        list_widget.blockSignals(True)
        name_to_select = select_profile_name
        if not name_to_select and list_widget.currentItem():
            name_to_select = list_widget.currentItem().data(Qt.ItemDataRole.UserRole)
        list_widget.clear()
        
        # Clear right mods panel
        while self.mods_right_panel_layout.count() > 0:
            child = self.mods_right_panel_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
                
        game_profiles = self.profiles.setdefault(self.current_game, {})
        category_profiles = game_profiles.setdefault(self.current_category, {})
        
        sorted_profiles = sorted(category_profiles.items())
        item_to_select = None
        for name, profile_data in sorted_profiles:
            icon_path = profile_data.get('icon') or self.default_icon_path
            if not (icon_path and os.path.exists(icon_path)):
                icon_path = self.default_icon_path
            profile_widget = ProfileItemWidgetV2(icon_path, name)
            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, name) 
            item.setSizeHint(QSize(250, 50)) 
            list_widget.addItem(item)
            list_widget.setItemWidget(item, profile_widget)
            if name == name_to_select:
                item_to_select = item
        list_widget.blockSignals(False)
        if item_to_select:
            list_widget.setCurrentItem(item_to_select)
        elif list_widget.count() > 0:
            list_widget.setCurrentRow(0)
        else:
            self.display_profile_mods(None)
    def fetch_gamebanana_data(self, category_id):
        if not requests:
            self.show_message(self.translator.translate("title_error"), self.translator.translate("msg_requests_required"), "critical")
            return None
        url = f"https://gamebanana.com/apiv11/Mod/Categories?&_idCategoryRow={category_id}&_sSort=a_to_z"
        headers = {'User-Agent': 'MIMM/1.0'}
        try:
            response = requests.get(url, timeout=15, headers=headers); response.raise_for_status()
            items, data = [], response.json()
            game_short_name = self.game_data[self.current_game]['short_name']
            game_icon_folder = os.path.join(self.user_icons_path, game_short_name)
            name_to_exclude = "NPCs & Entities"
            for item in data:
                name = item.get('_sName')
                if not name: continue
                if name.strip() == name_to_exclude:
                    continue
                local_icon_path = next((os.path.join(game_icon_folder, f"{name}{ext}") for ext in ['.png', '.jpg', '.jpeg', '.webp'] if os.path.exists(os.path.join(game_icon_folder, f"{name}{ext}"))), None)
                icon_url = item.get('_sIconUrl')
                if not local_icon_path and icon_url:
                    ext = os.path.splitext(icon_url)[1] or ".png"
                    if '?' in ext: ext = ext.split('?')[0]
                    local_icon_path = os.path.join(game_icon_folder, f"{name}{ext}")
                    if not os.path.exists(local_icon_path):
                        try:
                            self._download_icon(icon_url, local_icon_path)
                        except Exception as e:
                            print(f"Error downloading GameBanana category icon for {name}: {e}")
                            local_icon_path = None
                items.append({ "name": name, "icon_path": local_icon_path, "id": item.get('_idRow') })
            return items
        except json.JSONDecodeError:
            self.show_message(self.translator.translate("title_api_error"), self.translator.translate("msg_api_invalid_json"), "critical")
            return None
        except requests.RequestException as e:
            self.show_message(self.translator.translate("title_network_error"), self.translator.translate("msg_api_fetch_list_failed", e=e), "critical")
            return None

    def add_profile(self):
        category_type = self.category_widgets[self.current_category]['type']
        category_profiles = self.profiles.setdefault(self.current_game, {}).setdefault(self.current_category, {})
        newly_created_profile_name = None
        if category_type == 'api':
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            try:
                api_id = self.game_data[self.current_game]['categories'][self.current_category]['id']
                items = self.fetch_gamebanana_data(api_id)
                if not items: return
            finally: QApplication.restoreOverrideCursor()

            api_dialog = ApiSelectionDialog(items, self.default_icon_path, self)
            if api_dialog.exec():
                selected = api_dialog.get_selected_item()
                if selected and selected['name'] not in category_profiles:
                    source_icon_path = selected.get('icon_path')
                    final_icon_path = None 
                    should_create = True
                    if not source_icon_path:
                        reply = QMessageBox.question(self, self.translator.translate("title_no_local_icon"), self.translator.translate("msg_no_icon_found_prompt", name=selected['name']), QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
                        if reply == QMessageBox.StandardButton.Yes:
                            dialog = ProfileDialog(profile_name=selected['name'], is_name_editable=False, parent=self)
                            if dialog.exec():
                                details = dialog.get_details()
                                final_icon_path = self._copy_icon_to_cache(details['icon_source_path'], details['name'])
                            else:
                                should_create = False
                    else:
                        final_icon_path = self._copy_icon_to_cache(source_icon_path, selected['name'])
                    
                    if should_create:
                        self.create_managed_profile(selected['name'], final_icon_path, category_id=selected.get('id'))
                        newly_created_profile_name = selected['name']

        elif category_type in ['manual_icon', 'direct_management']:
            dialog = ProfileDialog(is_name_editable=True, parent=self)
            if dialog.exec():
                details = dialog.get_details()
                name = details['name']
                if not name: self.show_message(self.translator.translate("title_empty_name"), self.translator.translate("msg_name_cannot_be_empty"), "warning"); return
                if name in category_profiles: self.show_message(self.translator.translate("title_duplicate_name"), self.translator.translate("msg_profile_name_exists", name=name), "warning"); return
                icon_path = self._copy_icon_to_cache(details['icon_source_path'], name)
                if category_type == 'manual_icon': 
                    self.create_managed_profile(name, icon_path)
                else:
                    category_profiles[name] = {"mods": [], "icon": icon_path}
                    self.save_profiles()
                newly_created_profile_name = name
        if newly_created_profile_name:
            self.update_profile_list(select_profile_name=newly_created_profile_name)

    def add_all_profiles(self):
        if not self.current_game or not self.current_category:
            return

        category_type = self.category_widgets[self.current_category]['type']
        if category_type != 'api':
            self.show_message(
                self.translator.translate("title_info"),
                self.translator.translate("msg_add_all_not_supported")
            )
            return

        question = self.translator.translate("msg_confirm_add_all")
        reply = QMessageBox.question(self, self.translator.translate("title_confirm"), question,
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply != QMessageBox.StandardButton.Yes:
            return

        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            api_id = self.game_data[self.current_game]['categories'][self.current_category]['id']
            all_items = self.fetch_gamebanana_data(api_id)
            if not all_items:
                return

            category_profiles = self.profiles.setdefault(self.current_game, {}).setdefault(self.current_category, {})
            existing_names = set(category_profiles.keys())
            added_count = 0

            for item in all_items:
                name = item.get('name')
                if name and name not in existing_names:
                    source_icon_path = item.get('icon_path')
                    final_icon_path = self._copy_icon_to_cache(source_icon_path, name) if source_icon_path else None
                    
                    if self.create_managed_profile(name, final_icon_path, category_id=item.get('id'), update_ui=False):
                        added_count += 1
            
            if added_count > 0:
                self.save_profiles()
                self.update_profile_list()
                self.show_message(
                    self.translator.translate("success_title"),
                    self.translator.translate("msg_add_all_success", count=added_count)
                )
            else:
                self.show_message(
                    self.translator.translate("title_info"),
                    self.translator.translate("msg_add_all_none_added")
                )

        finally:
            QApplication.restoreOverrideCursor()

    def edit_profile(self):
        list_widget = self.profile_list
        current_item = list_widget.currentItem()
        if not list_widget or not current_item:
            self.show_message(self.translator.translate("title_no_selection"), self.translator.translate("msg_select_profile_to_edit"))
            return
        name = current_item.data(Qt.ItemDataRole.UserRole)
        if not name: return
        category_type = self.category_widgets[self.current_category]['type']
        is_name_editable = category_type in ['manual_icon', 'direct_management']

        profile_data = self.profiles[self.current_game][self.current_category][name]
        
        dialog = ProfileDialog(
            profile_name=name, 
            is_name_editable=is_name_editable, 
            current_icon_path=profile_data.get('icon'), 
            parent=self
        )

        if dialog.exec():
            details = dialog.get_details()
            new_name = details['name']
            
            category_profiles = self.profiles[self.current_game][self.current_category]

            if is_name_editable and new_name != name:
                if not new_name:
                    self.show_message(self.translator.translate("title_empty_name"), self.translator.translate("msg_name_cannot_be_empty"), "warning")
                    return
                if new_name in category_profiles:
                    self.show_message(self.translator.translate("title_duplicate_name"), self.translator.translate("msg_profile_name_exists", name=new_name), "warning")
                    return
                if category_type == 'manual_icon':
                    try:
                        management_path = self.get_management_path(self.current_game)
                        old_folder_path = os.path.join(management_path, profile_data['folder_name'])
                        
                        new_folder_name = self._sanitize_filename(new_name)
                        new_folder_path = os.path.join(management_path, new_folder_name)

                        if os.path.exists(old_folder_path):
                            os.rename(old_folder_path, new_folder_path)
                            profile_data['folder_name'] = new_folder_name
                            for mod_info in profile_data.get('mods', []):
                                mod_folder_name = os.path.basename(mod_info['path'])
                                for root, _, files in os.walk(os.path.join(new_folder_path, mod_folder_name)):
                                    for file in files:
                                        if file.lower().endswith('.ini'):
                                            self._rewrite_ini_file(os.path.join(root, file), mod_info['slot_id'], new_folder_name, mod_folder_name)
                        
                    except OSError as e:
                        self.show_message(self.translator.translate("title_file_error"), self.translator.translate("msg_rename_folder_failed", e=e), "critical")
                        return
                category_profiles[new_name] = profile_data
                del category_profiles[name]
                name = new_name 

            if details['icon_source_path']:
                new_icon_path = self._copy_icon_to_cache(details['icon_source_path'], name) 
                if new_icon_path and new_icon_path != profile_data.get('icon'):
                    old_icon = profile_data.get('icon')
                    if old_icon and os.path.exists(old_icon) and self.icons_cache_path in old_icon:
                        os.remove(old_icon)
                    profile_data['icon'] = new_icon_path
            self.save_profiles()
            self.update_profile_list(select_profile_name=name)

    def _save_image_content_to_cache(self, image_content, profile_name, mod_name):
        if not image_content:
            return None
        try:
            ext = ".png" 
            final_name = self._sanitize_filename(f"mod_{profile_name}_{mod_name}_{int(time.time())}{ext}")
            final_path = os.path.join(self.icons_cache_path, final_name)
            with open(final_path, 'wb') as f:
                f.write(image_content)
            return final_path
        except Exception as e:
            print(f"No se pudo guardar el contenido del icono en la caché: {e}")
            return None

    def create_managed_profile(self, name, icon_path=None, category_id=None, update_ui=True):
        management_path = self.get_management_path(self.current_game)
        if not management_path:
            return False
            
        folder_name = self._sanitize_filename(name)
        character_path = os.path.join(management_path, folder_name)

        if os.path.exists(character_path):
            self.show_message(self.translator.translate("title_error"), self.translator.translate("msg_profile_folder_exists"))
            return False

        try:
            profile_id = self._get_next_available_profile_id(self.current_game)
            os.makedirs(character_path, exist_ok=True)
            total_slots = 0
            ini_content = (
                f"; MIMM Config for: {name}\n"
                f"namespace = {self.root_namespace}\\{folder_name}\n\n"
                "[Constants]\n"
                "persist global $active_slot = 0\n"
                f"global $profile_id = {profile_id}\n"
                "persist global $saved_slot = -1\n"
                f"global $total_slots = {total_slots}\n\n"
                "[KeyMod]\n"
                f"condition = $profile_id == $\\{self.root_namespace}\\profile_manager\\active_profile_id\n"
                "key = VK_CLEAR VK_RETURN\n"
                "run = CommandListMod\n\n"
                "[CommandListMod]\n"
                "$active_slot = cursor_screen_x\n"
            )
            mod_switching_block = (
                f"\n[CommandListModNext]\n"
                f"if time > $\\{self.root_namespace}\\profile_manager\\mimm_cooldown && $active == 1\n"
                f"    $next_slot = $\\{self.root_namespace}\\{folder_name}\\active_slot + 1\n"
                f"    if $next_slot > $\\{self.root_namespace}\\{folder_name}\\total_slots\n"
                f"        $\\{self.root_namespace}\\{folder_name}\\active_slot = 0\n"
                f"    else\n"
                f"        $\\{self.root_namespace}\\{folder_name}\\active_slot = $next_slot\n"
                f"    endif\n"
                f"    $\\{self.root_namespace}\\profile_manager\\mimm_cooldown = time + 0.3\n"
                f"endif\n\n"
                f"[KeyModNext]\n"
                f"condition = $\\{self.root_namespace}\\profile_manager\\active_profile_id == {profile_id}\n"
                f"key = no_ctrl no_shift alt e\n"
                f"key = XB_LEFT_SHOULDER XB_RIGHT_THUMB\n"
                f"type = press\n"
                f"run = CommandListModNext\n\n"
                f"[CommandListModPrev]\n"
                f"if time > $\\{self.root_namespace}\\profile_manager\\mimm_cooldown && $active == 1\n"
                f"    $prev_slot = $\\{self.root_namespace}\\{folder_name}\\active_slot - 1\n"
                f"    if $prev_slot < 0\n"
                f"        $\\{self.root_namespace}\\{folder_name}\\active_slot = $\\{self.root_namespace}\\{folder_name}\\total_slots\n"
                f"    else\n"
                f"        $\\{self.root_namespace}\\{folder_name}\\active_slot = $prev_slot\n"
                f"    endif\n"
                f"    $\\{self.root_namespace}\\profile_manager\\mimm_cooldown = time + 0.3\n"
                f"endif\n\n"
                f"[KeyModPrev]\n"
                f"condition = $\\{self.root_namespace}\\profile_manager\\active_profile_id == {profile_id}\n"
                f"key = no_ctrl no_shift alt q\n"
                f"key = XB_LEFT_SHOULDER XB_LEFT_THUMB\n"
                f"type = press\n"
                f"run = CommandListModPrev\n"
            )
            toggle_slot_block = (
                f"\n[KeyModToggleSlot]\n"
                f"condition = $\\{self.root_namespace}\\profile_manager\\active_profile_id == {profile_id}\n"
                f"key = no_ctrl no_shift alt w\n"
                f"key = XB_LEFT_THUMB XB_RIGHT_THUMB\n"
                f"type = press\n"
                f"run = CommandListToggleSlot\n\n"
                f"[CommandListToggleSlot]\n"
                f"if $\\{self.root_namespace}\\{folder_name}\\saved_slot == -1\n"
                f"    $\\{self.root_namespace}\\{folder_name}\\saved_slot = $\\{self.root_namespace}\\{folder_name}\\active_slot\n"
                f"    $\\{self.root_namespace}\\{folder_name}\\active_slot = 0\n"
                f"else\n"
                f"    $\\{self.root_namespace}\\{folder_name}\\active_slot = $\\{self.root_namespace}\\{folder_name}\\saved_slot\n"
                f"    $\\{self.root_namespace}\\{folder_name}\\saved_slot = -1\n"
                f"endif\n"
            )
            final_ini_content = ini_content + mod_switching_block + toggle_slot_block

            with open(os.path.join(character_path, "MIMM_Profile.ini"), "w") as f:
                f.write(final_ini_content)
            
            self.profiles[self.current_game][self.current_category][name] = {
                "mods": [], "active_mod": None, "profile_id": profile_id,
                "folder_name": folder_name, "icon": icon_path, "category_id": category_id
            }
            
            self.save_profiles()
            if update_ui:
                self.update_profile_list()
                
            return True
        except Exception as e:
            print(f"Error al crear perfil gestionado '{name}': {e}")
            return False
        
    def _rewrite_profile_ini(self, profile_name, profile_data):
        self.migoto_config.rewrite_profile_ini(
            self.get_management_path(self.current_game),
            profile_name,
            profile_data
        )

    def _reconcile_all_profile_inis(self):
        print("Reconciling profile ini files...")
        old_game = self.current_game
        old_cat = self.current_category
        for game, game_data in self.profiles.items():
            self.current_game = game
            management_path = self.get_management_path(game)
            if not management_path:
                continue
            for category, cat_data in game_data.items():
                self.current_category = category
                game_categories = self.game_data.get(game, {}).get('categories', {})
                category_type = game_categories.get(category, {}).get('type')
                if category_type in ['api', 'manual_icon']:
                    for profile_name, profile_data in cat_data.items():
                        if isinstance(profile_data, dict) and 'profile_id' in profile_data and 'folder_name' in profile_data:
                            try:
                                self._rewrite_profile_ini(profile_name, profile_data)
                            except Exception as e:
                                print(f"Error rewriting profile ini for {profile_name}: {e}")
                            
                            # Sync missing profile icon from GameBanana
                            icon_path = profile_data.get('icon')
                            if not icon_path or not os.path.exists(icon_path):
                                category_id = profile_data.get('category_id')
                                if category_id:
                                    try:
                                        parent_cat_id = self.game_data.get(game, {}).get('categories', {}).get(category, {}).get('id')
                                        if parent_cat_id:
                                            gb_url = f"https://gamebanana.com/apiv11/Mod/Categories?&_idCategoryRow={parent_cat_id}&_sSort=a_to_z"
                                            headers = {'User-Agent': 'MIMM/1.0'}
                                            res = requests.get(gb_url, timeout=10, headers=headers)
                                            if res.status_code == 200:
                                                for item in res.json():
                                                    if item.get('_idRow') == category_id or item.get('_sName') == profile_name:
                                                        icon_url = item.get('_sIconUrl')
                                                        if icon_url:
                                                            game_short_name = self.game_data[game]['short_name']
                                                            game_icon_folder = os.path.join(self.user_icons_path, game_short_name)
                                                            ext = os.path.splitext(icon_url)[1] or ".png"
                                                            if '?' in ext: ext = ext.split('?')[0]
                                                            local_icon_path = os.path.join(game_icon_folder, f"{profile_name}{ext}")
                                                            self._download_icon(icon_url, local_icon_path)
                                                            profile_data['icon'] = local_icon_path
                                                            self.save_profiles()
                                                            print(f"Sincronizado icono de GameBanana para profile: {profile_name}")
                                                            break
                                    except Exception as ex:
                                        print(f"Error syncing GB icon for profile {profile_name}: {ex}")
        self.current_game = old_game
        self.current_category = old_cat

    def create_direct_profile(self, name, icon_path=None, update_ui=True):
        try:
            if not self.current_game or not self.current_category:
                print("ERROR: No se puede crear un perfil directo sin un juego/categoría actual.")
                return False

            category_profiles = self.profiles.setdefault(self.current_game, {}).setdefault(self.current_category, {})

            if name in category_profiles:
                print(f"Advertencia: El perfil directo '{name}' ya existe.")
                return True

            category_profiles[name] = {"mods": [], "icon": icon_path}
            self.save_profiles()
            
            if update_ui:
                self.update_profile_list()
            
            return True
        except Exception as e:
            print(f"ERROR al crear perfil directo '{name}': {e}")
            return False
        
    def focus_on_profile(self, game_name, category_key, profile_name):
        print(f"Enfocando UI en: {game_name} -> {category_key} -> {profile_name}")
        if game_name in self.game_sidebar.game_buttons:
            for g, btn in self.game_sidebar.game_buttons.items():
                btn.setChecked(g == game_name)
            self.on_game_changed(game_name)
            
            def force_correct_category_and_profiles():
                self.on_category_changed(category_key)
                self.update_profile_list(select_profile_name=profile_name)
                
            QTimer.singleShot(50, force_correct_category_and_profiles)

    def _rewrite_ini_file(self, ini_path, slot_id, character_folder_name, mod_folder_name):
        self.migoto_config.rewrite_ini_file(
            ini_path,
            slot_id,
            character_folder_name,
            mod_folder_name,
            self.profiles.get(self.current_game, {}).get(self.current_category, {})
        )
            
    def remove_profile(self):
        list_widget = self.profile_list; current_item = list_widget.currentItem()
        if not list_widget or not current_item: return
        name = current_item.data(Qt.ItemDataRole.UserRole)
        if not name: return
        category_type = self.category_widgets[self.current_category]['type']
        
        question_text = self.translator.translate("msg_confirm_delete_profile", name=name)
        reply = QMessageBox.question(self, self.translator.translate("title_confirm"), question_text, QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply != QMessageBox.StandardButton.Yes: return

        profile = self.profiles[self.current_game][self.current_category].get(name)
        if profile:
            try:
                os.chdir(self.app_root_path)
                print(f"DEBUG: Se ha restablecido el directorio de trabajo a: {os.getcwd()}")
            except Exception as e:
                print(f"ADVERTENCIA: No se pudo cambiar el directorio de trabajo: {e}")
            old_icon = profile.get('icon')
            if old_icon and os.path.exists(old_icon) and self.icons_cache_path in old_icon: os.remove(old_icon)
            if category_type != 'direct_management':
                management_path = self.get_management_path(self.current_game)
                profile_path = os.path.join(management_path, profile['folder_name'])
                
                if not self._safe_remove_directory(profile_path):
                    return
            else:
                mods_path = self.get_game_mods_path(self.current_game)
                for mod in profile.get("mods", []):
                    mod_path = os.path.join(mods_path, mod['folder_name'])
                    self._safe_remove_directory(mod_path)

        del self.profiles[self.current_game][self.current_category][name]
        self._simulate_f10_press()
        self.save_profiles(); self.update_profile_list()

    def _get_next_available_profile_id(self, game):
        used_ids = set()
        valid_categories = self.game_data.get(game, {}).get("categories", {})
        for category_name, profiles in self.profiles.get(game, {}).items():
            category_data = valid_categories.get(category_name)

            if not category_data or category_data.get('type') == 'direct_management':
                continue
            for profile in profiles.values():
                used_ids.add(profile.get('profile_id', 0))
        i = 1
        while i in used_ids:
            i += 1
        return i

    def display_profile_mods(self, item):
        # Clear right panel mods
        while self.mods_right_panel_layout.count() > 0:
            child = self.mods_right_panel_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
                
        if not item:
            no_profile_widget = QWidget()
            no_profile_layout = QVBoxLayout(no_profile_widget)
            no_profile_label = QLabel(self.translator.translate("msg_select_profile"))
            no_profile_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #94a3b8;")
            no_profile_layout.addWidget(no_profile_label, alignment=Qt.AlignmentFlag.AlignCenter)
            self.mods_right_panel_layout.addWidget(no_profile_widget)
            return

        profile_name = item.data(Qt.ItemDataRole.UserRole)
        profile_data = self.profiles[self.current_game][self.current_category].get(profile_name, {})
        category_data = self.game_data[self.current_game]['categories'][self.current_category]
        api_category_id = profile_data.get('category_id') or category_data.get('api_id') or category_data.get('id')
        
        # Header Layout
        header_widget = QWidget()
        header_layout = QHBoxLayout(header_widget)
        header_layout.setContentsMargins(0, 0, 0, 10)
        
        title_label = QLabel(f"Active Mods for: {profile_name}")
        title_label.setStyleSheet("font-size: 15pt; font-weight: 800; color: #ffffff;")
        header_layout.addWidget(title_label)
        
        header_layout.addStretch()
        
        # Browse GameBanana button
        browse_btn = QPushButton("Browse GameBanana")
        browse_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        browse_btn.setFixedHeight(35)
        browse_btn.setStyleSheet("""
            QPushButton {
                background-color: #27272a;
                color: #ffffff;
                border: 1px solid #4b5563;
                border-radius: 6px;
                padding: 0px 15px;
                font-weight: bold;
                outline: none;
            }
            QPushButton:hover {
                background-color: #3f3f46;
                border-color: #cbd5e1;
            }
        """)
        browse_btn.clicked.connect(lambda: self.open_browser_for_profile(profile_name, api_category_id))
        header_layout.addWidget(browse_btn)
        
        self.mods_right_panel_layout.addWidget(header_widget)
        
        # Active profile mods layout
        profile_mods_widget = QWidget()
        self.setup_profile_mods_tab(profile_mods_widget, profile_name)
        self.mods_right_panel_layout.addWidget(profile_mods_widget)

    def setup_direct_management_ui_cards(self, profile_name):
        highlight_color = self.palette().color(QPalette.ColorRole.Highlight)
        search_bar_stylesheet = f"""
            QLineEdit {{
                border: 1px solid #cccccc; border-radius: 15px; padding-left: 10px; outline: none;
                padding-right: 10px; height: 30px;
            }}
            QLineEdit:focus {{ border: 1px solid {highlight_color.name()}; }}
        """
        self.mod_search_bar = QLineEdit()
        self.mod_search_bar.setPlaceholderText("Buscar por nombre de mod...")
        self.mod_search_bar.setStyleSheet(search_bar_stylesheet)
        self.mod_search_bar.textChanged.connect(self.filter_mods_list)
        
        search_icon = self._create_colored_icon(self.ICON_SEARCH, self.palette().color(QPalette.ColorRole.Text))
        self.mod_search_bar.addAction(QAction(search_icon, "", self.mod_search_bar), QLineEdit.ActionPosition.LeadingPosition)
        self.mod_search_bar.setClearButtonEnabled(True)

        self.mods_list_widget = QListWidget()
        self.mods_list_widget.itemClicked.connect(lambda i: self.on_direct_mod_clicked(profile_name, i))
        self.mods_list_widget.setViewMode(QListView.ViewMode.IconMode)
        self.mods_list_widget.setResizeMode(QListView.ResizeMode.Adjust)
        self.mods_list_widget.setMovement(QListView.Movement.Static)
        self.mods_list_widget.setUniformItemSizes(True)
        self.mods_list_widget.setGridSize(QSize(290, 245))
        self.mods_list_widget.setStyleSheet("""
            QListWidget { padding: 5px; border: none; outline: none; }
            QListWidget::item { outline: none; margin-top: 25px; margin-left: -4px;}
            QListWidget::item:hover { background-color: transparent; border: none; }
            QListWidget::item:selected { background-color: transparent; }
        """)
        self._setup_add_mod_button(self.mods_list_widget, lambda: self.import_direct_mod(profile_name))
        self.update_direct_mods_list_cards(profile_name)
        return self.mod_search_bar, self.mods_list_widget

    def update_direct_mods_list_cards(self, profile_name):
        if not hasattr(self, 'mods_list_widget'): return
        
        self.mods_list_widget.blockSignals(True)
        self.mods_list_widget.clear()
        
        profile = self.profiles[self.current_game][self.current_category].get(profile_name, {})
        mods_path = self.get_game_mods_path(self.current_game)
        synced_mods = []
        for mod_info in profile.get("mods", []):
            mod_path = os.path.join(mods_path, mod_info['folder_name'])
            if not os.path.isdir(mod_path): continue 
            is_active = any(f.lower().endswith('.ini') for _, _, files in os.walk(mod_path) for f in files)
            mod_info['active'] = is_active
            synced_mods.append(mod_info)
        profile['mods'] = synced_mods
        self.save_profiles() 
        for mod_info in sorted(profile.get("mods", []), key=lambda m: m.get('display_name', m.get('name', '')).lower()):
            item = QListWidgetItem()
            mod_data_for_card = {
                "name": mod_info.get("name"),
                "display_name": mod_info.get("display_name", mod_info.get("name")),
                "creator": mod_info.get("creator"),
                "url": mod_info.get("url"),
                "icon": mod_info.get("icon"),
                "profile_url": mod_info.get("profile_url") 
            }
            item.setData(Qt.ItemDataRole.UserRole, mod_info) 
            card = V2ModCard(mod_data_for_card, is_active=mod_info.get("active", False), is_api=False, parent=self)
            card.clicked.connect(lambda p=profile_name, it=item: self.on_direct_mod_clicked(p, it))
            card.delete_requested.connect(lambda mod=mod_info: self.remove_direct_mod(profile_name, mod))
            card.edit_requested.connect(lambda mod=mod_info: self.edit_direct_mod_info(profile_name, mod))
            card.url_requested.connect(self.open_mod_url)
            card.update_requested.connect(lambda mod=mod_info: self.update_mod(profile_name, mod))
            item.setSizeHint(QSize(280, 220))
            self.mods_list_widget.addItem(item)
            self.mods_list_widget.setItemWidget(item, card)
        self.mods_list_widget.blockSignals(False)
        self.filter_mods_list()

    def on_direct_mod_clicked(self, profile_name, item):
        mod_info = item.data(Qt.ItemDataRole.UserRole)
        card_widget = self.mods_list_widget.itemWidget(item)
        if not mod_info or not card_widget: return
        mod_path = os.path.join(self.get_game_mods_path(self.current_game), mod_info['folder_name'])
        if not os.path.isdir(mod_path):
            QMessageBox.warning(self, "Error", f"La carpeta del mod '{mod_info['name']}' no fue encontrada.")
            self.update_direct_mods_list_cards(profile_name)
            return
        is_currently_active = mod_info.get('active', False)
        try:
            if is_currently_active: 
                for root, _, files in os.walk(mod_path):
                    for file_name in files:
                        if file_name.lower().endswith('.ini'):
                            os.rename(os.path.join(root, file_name), os.path.join(root, file_name + '.disabled'))
            else: 
                for root, _, files in os.walk(mod_path):
                    for file_name in files:
                        if file_name.lower().endswith('.ini.disabled'):
                            os.rename(os.path.join(root, file_name), os.path.join(root, file_name[:-9]))
            new_active_state = not is_currently_active
            mod_info['active'] = new_active_state
            card_widget.set_active(new_active_state)
            item.setData(Qt.ItemDataRole.UserRole, mod_info)
            self._simulate_f10_press()
            self.save_profiles()

        except OSError as e:
            QMessageBox.critical(self, "Error de Archivo", f"No se pudo renombrar los archivos del mod:\n{e}")
            self.update_direct_mods_list_cards(profile_name)

    def setup_managed_mod_ui(self, profile_name):
        highlight_color = self.palette().color(QPalette.ColorRole.Highlight)
        search_bar_stylesheet = f"QLineEdit {{ outline: none; border: 1px solid #cccccc; border-radius: 15px; padding-left: 10px; padding-right: 10px; height: 30px; }} QLineEdit:focus {{ border: 1px solid {highlight_color.name()}; }}"
        self.mod_search_bar = QLineEdit()
        self.mod_search_bar.setPlaceholderText(self.translator.translate("placeholder_search_mod_name")) 
        self.mod_search_bar.setStyleSheet(search_bar_stylesheet)
        self.mod_search_bar.textChanged.connect(self.filter_mods_list)
        search_icon = self._create_colored_icon(self.ICON_SEARCH, self.palette().color(QPalette.ColorRole.Text))
        self.mod_search_bar.addAction(QAction(search_icon, "", self.mod_search_bar), QLineEdit.ActionPosition.LeadingPosition)
        self.mod_search_bar.setClearButtonEnabled(True)
        self.mods_list_widget = QListWidget()
        self.mods_list_widget.itemClicked.connect(lambda i: self.on_managed_mod_clicked(profile_name, i))
        self.mods_list_widget.setViewMode(QListView.ViewMode.IconMode); self.mods_list_widget.setResizeMode(QListView.ResizeMode.Adjust); self.mods_list_widget.setMovement(QListView.Movement.Static); self.mods_list_widget.setUniformItemSizes(False); self.mods_list_widget.setGridSize(QSize(290, 245))
        self.mods_list_widget.setStyleSheet("QListWidget { padding: 5px; border: none; outline: none; } QListWidget::item { outline: none; margin-top: 25px; margin-left: -4px;} QListWidget::item:hover { background-color: transparent; border: none; } QListWidget::item:selected { background-color: transparent; }")
        self.update_managed_mods_list(profile_name)
        return self.mod_search_bar, self.mods_list_widget

    def setup_direct_management_ui_cards(self, profile_name):
        highlight_color = self.palette().color(QPalette.ColorRole.Highlight)
        search_bar_stylesheet = f"QLineEdit {{ outline: none; border: 1px solid #cccccc; border-radius: 15px; padding-left: 10px; padding-right: 10px; height: 30px; }} QLineEdit:focus {{ border: 1px solid {highlight_color.name()}; }}"
        self.mod_search_bar = QLineEdit()
        self.mod_search_bar.setPlaceholderText(self.translator.translate("placeholder_search_mod_name")) 
        self.mod_search_bar.setStyleSheet(search_bar_stylesheet)
        self.mod_search_bar.textChanged.connect(self.filter_mods_list)
        search_icon = self._create_colored_icon(self.ICON_SEARCH, self.palette().color(QPalette.ColorRole.Text))
        self.mod_search_bar.addAction(QAction(search_icon, "", self.mod_search_bar), QLineEdit.ActionPosition.LeadingPosition)
        self.mod_search_bar.setClearButtonEnabled(True)
        self.mods_list_widget = QListWidget()
        self.mods_list_widget.itemClicked.connect(lambda i: self.on_direct_mod_clicked(profile_name, i))
        self.mods_list_widget.setViewMode(QListView.ViewMode.IconMode); self.mods_list_widget.setResizeMode(QListView.ResizeMode.Adjust); self.mods_list_widget.setMovement(QListView.Movement.Static); self.mods_list_widget.setUniformItemSizes(True); self.mods_list_widget.setGridSize(QSize(290, 245))
        self.mods_list_widget.setStyleSheet("QListWidget { padding: 5px; border: none; outline: none; } QListWidget::item { outline: none; margin-top: 25px; margin-left: -4px;} QListWidget::item:hover { background-color: transparent; border: none; } QListWidget::item:selected { background-color: transparent; }")
        self.update_direct_mods_list_cards(profile_name)
        return self.mod_search_bar, self.mods_list_widget
    
    def _reposition_floating_buttons(self):
        if not hasattr(self, 'add_mod_button') or not self.add_mod_button.parentWidget(): return
        
        parent_widget = self.add_mod_button.parentWidget()
        list_widget_size = parent_widget.size()
        button_size = self.add_mod_button.size()
        margin_right = 20
        margin_bottom = 10
        
        list_widget_for_scrollbar = parent_widget.findChild(QListWidget)
        if list_widget_for_scrollbar:
            scrollbar = list_widget_for_scrollbar.verticalScrollBar()
            if scrollbar and scrollbar.isVisible():
                margin_right += scrollbar.width()
            
        add_btn_x = list_widget_size.width() - button_size.width() - margin_right
        add_btn_y = list_widget_size.height() - button_size.height() - margin_bottom
        self.add_mod_button.move(add_btn_x, add_btn_y)
        
        if hasattr(self, 'scan_mods_button') and self.scan_mods_button.isVisible():
            scan_button_size = self.scan_mods_button.size()
            spacing = 15
            scan_btn_y = add_btn_y + (button_size.height() - scan_button_size.height()) // 2
            scan_btn_x = add_btn_x - scan_button_size.width() - spacing
            self.scan_mods_button.move(scan_btn_x, scan_btn_y)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._reposition_floating_buttons()
        if hasattr(self, 'download_manager_panel'):
            self.download_manager_panel.adjust_position()

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(10, self._reposition_floating_buttons)

    def filter_mods_list(self):
        if not hasattr(self, 'mods_list_widget') or not hasattr(self, 'mod_search_bar'):
            return
        filter_text = self.mod_search_bar.text().lower()
        for i in range(self.mods_list_widget.count()):
            item = self.mods_list_widget.item(i)
            mod_info = item.data(Qt.ItemDataRole.UserRole)
            if mod_info.get("slot_id") == 0:
                item.setHidden(False)
                continue 
            searchable_name = (mod_info.get("display_name") or mod_info.get("name", "")).lower()
            if filter_text in searchable_name:
                item.setHidden(False)
            else:
                item.setHidden(True)

    def import_managed_mod(self, profile_name):
        if not patoolib: 
            QMessageBox.critical(self, "Error", "'patool' es necesario para esta función.")
            return

        archive_path, _ = QFileDialog.getOpenFileName(self, "Seleccionar Archivo de Mod", "", "Archivos Comprimidos (*.zip *.rar *.7z)")
        if not archive_path: 
            return

        mod_name = self._sanitize_filename(os.path.splitext(os.path.basename(archive_path))[0])
        profile = self.profiles[self.current_game][self.current_category][profile_name]
        
        if any(m.get('name') == mod_name for m in profile.get("mods", [])):
             QMessageBox.warning(self, "Conflicto", f"Un mod con el nombre de archivo '{mod_name}' ya existe en este perfil.")
             return

        info_dialog = ModInfoDialog(mod_info={"display_name": mod_name.replace("_", " ")}, parent=self)
        if not info_dialog.exec():
            return 

        details = info_dialog.get_details()
        if not details["display_name"]:
            details["display_name"] = mod_name 

        profile_folder_name = profile['folder_name']
        slot_id = len(profile.get("mods", [])) + 1
        management_path = self.get_management_path(self.current_game)
        profile_path = os.path.join(management_path, profile_folder_name)
        mod_dest_path = os.path.join(profile_path, mod_name)

        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                patoolib.extract_archive(archive_path, outdir=temp_dir)
                extracted_contents = os.listdir(temp_dir)
                source_mod_folder = temp_dir
                if len(extracted_contents) == 1 and os.path.isdir(os.path.join(temp_dir, extracted_contents[0])):
                    source_mod_folder = os.path.join(temp_dir, extracted_contents[0])
                shutil.copytree(source_mod_folder, mod_dest_path)
                for root, _, files in os.walk(mod_dest_path):
                    for file in files:
                        if file.lower().endswith('.ini'):
                            self._rewrite_ini_file(os.path.join(root, file), slot_id, profile_folder_name, mod_name)
            icon_path = self._copy_icon_to_cache(details['icon_source_path'], f"mod_{profile_name}_{mod_name}")
            new_mod_info = {
                "name": mod_name,
                "path": mod_dest_path,
                "slot_id": slot_id,
                "display_name": details["display_name"],
                "creator": details["creator"],
                "url": details["url"],
                "icon": icon_path
            }
            profile["mods"].append(new_mod_info)
            self._rewrite_profile_ini(profile_name, profile)
            self.save_profiles()
            self.update_managed_mods_list(profile_name)
            self._simulate_f10_press() 

        except Exception as e:
            QMessageBox.critical(self, "Error de Importación", f"No se pudo importar el archivo:\n{e}")
            if os.path.exists(mod_dest_path):
                shutil.rmtree(mod_dest_path)

    def update_managed_mods_list(self, profile_name):
        if not hasattr(self, 'mods_list_widget'): return
        self.mods_list_widget.blockSignals(True)
        self.mods_list_widget.clear()
        profile = self.profiles[self.current_game][self.current_category].get(profile_name, {})
        active_mod_path = profile.get("active_mod")
        # System default card
        item_none = QListWidgetItem()
        none_info = {"name": "None (Deactivated)", "creator": "System Default", "path": None, "slot_id": 0}
        item_none.setData(Qt.ItemDataRole.UserRole, none_info)
        card_none = V2ModCard(none_info, is_active=not active_mod_path, is_api=False, parent=self)
        card_none.clicked.connect(lambda p=profile_name, it=item_none: self.on_managed_mod_clicked(p, it))
        item_none.setSizeHint(QSize(280, 220))
        self.mods_list_widget.addItem(item_none)
        self.mods_list_widget.setItemWidget(item_none, card_none)

        sorted_mods = sorted(profile.get("mods", []), key=lambda m: m.get('display_name', m.get('name', '')).lower())
        for mod_info in sorted_mods:
            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, mod_info)
            card = V2ModCard(mod_info, is_active=(active_mod_path == mod_info.get("path")), is_api=False, parent=self)
            card.clicked.connect(lambda p=profile_name, it=item: self.on_managed_mod_clicked(p, it))
            card.delete_requested.connect(lambda mod=mod_info: self.remove_managed_mod(profile_name, mod))
            card.edit_requested.connect(lambda mod=mod_info: self.edit_managed_mod_info(profile_name, mod))
            card.url_requested.connect(self.open_mod_url)
            card.update_requested.connect(lambda mod=mod_info: self.update_mod(profile_name, mod))
            item.setSizeHint(QSize(280, 220))
            self.mods_list_widget.addItem(item)
            self.mods_list_widget.setItemWidget(item, card)
        self.mods_list_widget.blockSignals(False)
        self.filter_mods_list()

    def _simulate_f10_press(self):
        if not win32api:
            print("Librería 'pywin32' no disponible, no se puede simular F10.")
            return
        try:
            VK_F10 = 0x79  
            win32api.keybd_event(VK_F10, 0, 0, 0) 
            time.sleep(0.05) 
            win32api.keybd_event(VK_F10, 0, win32con.KEYEVENTF_KEYUP, 0) 
            print("Simulada pulsación de F10.")
        except Exception as e:
            print(f"No se pudo simular la pulsación de F10: {e}")

    def _safe_remove_directory(self, path, max_retries=5, delay=0.2):
        if not os.path.exists(path):
            return True 

        def onerror(func, path, exc_info):
            exc_instance = exc_info[1]
            if isinstance(exc_instance, PermissionError):
                print(f"Error de permiso en: {path}. Intentando cambiar permisos y reintentar.")
                try:
                    os.chmod(path, 0o777) 
                    func(path)
                except Exception as e:
                    print(f"Falló el reintento de eliminar {path}: {e}")
            
        for i in range(max_retries):
            try:
                shutil.rmtree(path, onerror=onerror)
                print(f"Carpeta {path} eliminada con éxito.")
                return True
            except Exception as e:
                print(f"Intento {i+1}/{max_retries} de rmtree falló para {path}: {e}")
                time.sleep(delay * (i + 1)) 

        self.show_message(
            self.translator.translate("title_file_error"),
            self.translator.translate("msg_could_not_delete_folder", path=path) + "\n\nAsegúrese de que el juego, el launcher y el Explorador de Archivos no estén usando esta carpeta.",
            "critical"
        )
        return False

    def remove_managed_mod(self, profile_name, mod_info_to_delete, confirm=True):
        if not mod_info_to_delete: return

        if confirm:
            question_text = self.translator.translate("msg_confirm_delete_mod", name=mod_info_to_delete.get('display_name', mod_info_to_delete['name']))
            reply = QMessageBox.question(self, self.translator.translate("title_confirm"), question_text, 
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if reply != QMessageBox.StandardButton.Yes: return

        profile = self.profiles[self.current_game][self.current_category][profile_name]

        if profile.get("active_mod") == mod_info_to_delete['path']:
            profile["active_mod"] = None
            self._activate_mod_via_keypress(profile['profile_id'], 0)
        
        old_icon = mod_info_to_delete.get('icon')
        if old_icon and os.path.exists(old_icon) and self.icons_cache_path in old_icon:
            os.remove(old_icon)

        if not self._safe_remove_directory(mod_info_to_delete['path']):
            self.update_managed_mods_list(profile_name) 
            return

        profile["mods"] = [m for m in profile["mods"] if m['path'] != mod_info_to_delete['path']]
        profile['mods'].sort(key=lambda m: m.get('slot_id', 999))
        new_slot_id = 1
        for mod_to_update in profile['mods']:
            mod_to_update['slot_id'] = new_slot_id
            mod_folder_name = os.path.basename(mod_to_update['path'])
            for root, _, files in os.walk(mod_to_update['path']):
                for file in files:
                    if file.lower().endswith('.ini'):
                        self._rewrite_ini_file(os.path.join(root, file), new_slot_id, profile['folder_name'], mod_folder_name)
            new_slot_id += 1
        self._rewrite_profile_ini(profile_name, profile)
        self.save_profiles()
        self.update_managed_mods_list(profile_name)
        self._simulate_f10_press()
        

    def on_managed_mod_clicked(self, profile_name, item):
        mod_info = item.data(Qt.ItemDataRole.UserRole)
        if not mod_info: return
        profile = self.profiles[self.current_game][self.current_category][profile_name]
        if mod_info.get("path") == profile.get("active_mod"):
            return
        profile["active_mod"] = mod_info.get("path")
        self.save_profiles()
        self._rewrite_profile_ini(profile_name, profile)
        self._activate_mod_via_keypress(profile['profile_id'], mod_info['slot_id'])
        for i in range(self.mods_list_widget.count()):
            current_item = self.mods_list_widget.item(i)
            widget = self.mods_list_widget.itemWidget(current_item)
            if widget and hasattr(widget, 'set_active'):
                item_data = current_item.data(Qt.ItemDataRole.UserRole)
                is_this_one_active = (item_data.get("path") == profile["active_mod"])
                widget.set_active(is_this_one_active)

    def edit_managed_mod_info(self, profile_name, mod_info):
        dialog = ModInfoDialog(mod_info, self)
        if dialog.exec():
            details = dialog.get_details()
            profile = self.profiles[self.current_game][self.current_category][profile_name]
            for i, mod in enumerate(profile["mods"]):
                if mod["path"] == mod_info["path"]:
                    profile["mods"][i]["display_name"] = details["display_name"] or mod_info["name"]
                    profile["mods"][i]["creator"] = details["creator"]
                    profile["mods"][i]["url"] = details["url"]
                    if details["icon_source_path"] and details["icon_source_path"] != mod_info.get("icon"):
                        new_icon_path = self._copy_icon_to_cache(details["icon_source_path"], f"mod_{profile_name}_{mod_info['name']}")
                        old_icon = mod_info.get('icon')
                        if old_icon and os.path.exists(old_icon) and self.icons_cache_path in old_icon:
                            os.remove(old_icon)
                        
                        profile["mods"][i]["icon"] = new_icon_path
                    break
            
            self.save_profiles()
            self.update_managed_mods_list(profile_name)

    def open_mod_url(self, url):
        if url:
            if not url.startswith(('http://', 'https://')):
                url = 'http://' + url
            QDesktopServices.openUrl(QUrl(url))
            
        else:
            QMessageBox.information(self, "Sin URL", "Este mod no tiene una URL configurada.")
        
    def _activate_mod_via_keypress(self, profile_id, slot_id):
        if not win32api: QMessageBox.critical(self, "Error", "La librería 'pywin32' no está disponible para activar mods."); return
        
        import ctypes
        user32 = ctypes.windll.user32
        
        # Lock physical input to prevent cursor race condition
        input_blocked = False
        try:
            input_blocked = user32.BlockInput(True)
        except Exception:
            pass
        
        try:
            original_pos = win32gui.GetCursorPos()
            win32api.SetCursorPos((slot_id, profile_id))
            time.sleep(0.01)  # minimal settle time
            
            VK_CLEAR, VK_SPACE, VK_RETURN = 0x0C, 0x20, 0x0D
            
            # Combo 1: Set active profile (VK_CLEAR + VK_SPACE)
            # 3DMigoto reads cursor_screen_y as profile_id
            win32api.keybd_event(VK_CLEAR, 0, 0, 0)
            win32api.keybd_event(VK_SPACE, 0, 0, 0)
            time.sleep(0.03)
            win32api.keybd_event(VK_SPACE, 0, win32con.KEYEVENTF_KEYUP, 0)
            win32api.keybd_event(VK_CLEAR, 0, win32con.KEYEVENTF_KEYUP, 0)
            
            # Wait for 3DMigoto to process combo 1 across multiple frames
            time.sleep(0.2)
            
            # Re-assert cursor position before combo 2
            win32api.SetCursorPos((slot_id, profile_id))
            time.sleep(0.01)
            
            # Combo 2: Set active slot (VK_CLEAR + VK_RETURN)
            # condition: profile_id must already be set by combo 1
            # 3DMigoto reads cursor_screen_x as slot_id
            win32api.keybd_event(VK_CLEAR, 0, 0, 0)
            win32api.keybd_event(VK_RETURN, 0, 0, 0)
            time.sleep(0.03)
            win32api.keybd_event(VK_RETURN, 0, win32con.KEYEVENTF_KEYUP, 0)
            win32api.keybd_event(VK_CLEAR, 0, win32con.KEYEVENTF_KEYUP, 0)
            time.sleep(0.03)
            
            win32api.SetCursorPos(original_pos)
        finally:
            if input_blocked:
                try:
                    user32.BlockInput(False)
                except Exception:
                    pass
        
        print(f"Activado Perfil {profile_id}, Slot {slot_id}")
        
    def get_game_mods_path(self, game): return os.path.join(self.xxmi_path, self.game_data[game]["folder"], "Mods")
    
    def import_direct_mod(self, profile_name):
        if not patoolib: 
            QMessageBox.critical(self, "Error", "'patool' es necesario para esta función.")
            return
        
        archive_path, _ = QFileDialog.getOpenFileName(self, "Seleccionar Archivo de Mod", "", "Archivos Comprimidos (*.zip *.rar *.7z)")
        if not archive_path: return
        
        mods_path = self.get_game_mods_path(self.current_game)
        mod_folder_name = self._sanitize_filename(os.path.splitext(os.path.basename(archive_path))[0])
        mod_dest_path = os.path.join(mods_path, mod_folder_name)
        
        if os.path.exists(mod_dest_path):
            QMessageBox.warning(self, "Conflicto", f"Un mod con el nombre '{mod_folder_name}' ya existe.")
            return

        info_dialog = ModInfoDialog(mod_info={"display_name": mod_folder_name.replace("_", " ")}, parent=self)
        if not info_dialog.exec(): return

        details = info_dialog.get_details()
        if not details["display_name"]:
            details["display_name"] = mod_folder_name

        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                patoolib.extract_archive(archive_path, outdir=temp_dir)
                extracted_contents = os.listdir(temp_dir)
                source_mod_folder = temp_dir
                if len(extracted_contents) == 1 and os.path.isdir(os.path.join(temp_dir, extracted_contents[0])):
                    source_mod_folder = os.path.join(temp_dir, extracted_contents[0])
                shutil.copytree(source_mod_folder, mod_dest_path)

            profile = self.profiles[self.current_game][self.current_category][profile_name]
            icon_path = self._copy_icon_to_cache(details['icon_source_path'], f"mod_{profile_name}_{mod_folder_name}")

            new_mod_info = {
                "name": mod_folder_name,
                "folder_name": mod_folder_name,
                "display_name": details["display_name"],
                "creator": details["creator"],
                "url": details["url"],
                "icon": icon_path
            }
            profile["mods"].append(new_mod_info)
            self.save_profiles()
            self.update_direct_mods_list_cards(profile_name) 
            self._simulate_f10_press() 

        except Exception as e:
            QMessageBox.critical(self, "Error de Importación", f"No se pudo importar el archivo:\n{e}")
            if os.path.exists(mod_dest_path):
                shutil.rmtree(mod_dest_path)
            
    def update_direct_mods_list(self, profile_name):
        if not hasattr(self, 'other_mods_list_widget'): return
        self.other_mods_list_widget.clear()
        profile = self.profiles[self.current_game][self.current_category][profile_name]
        mods_path = self.get_game_mods_path(self.current_game)
        synced_mods = []
        for mod_info in profile.get("mods", []):
            mod_path = os.path.join(mods_path, mod_info['folder_name'])
            if not os.path.isdir(mod_path): continue 
            is_active = any(f.lower().endswith('.ini') for _, _, files in os.walk(mod_path) for f in files)
            mod_info['active'] = is_active; synced_mods.append(mod_info)
        profile['mods'] = synced_mods; self.save_profiles()
        for mod_info in profile.get("mods", []):
            status = " [ACTIVO]" if mod_info['active'] else " [INACTIVO]"
            item = QListWidgetItem(mod_info['name'] + status); item.setData(Qt.ItemDataRole.UserRole, mod_info); self.other_mods_list_widget.addItem(item)
            
    def toggle_direct_mod(self, profile_name):
        if not self.other_mods_list_widget.currentItem(): return
        mod_info = self.other_mods_list_widget.currentItem().data(Qt.ItemDataRole.UserRole)
        mod_path = os.path.join(self.get_game_mods_path(self.current_game), mod_info['folder_name'])
        if not os.path.isdir(mod_path): QMessageBox.warning(self, "Error", f"La carpeta del mod '{mod_info['name']}' no fue encontrada."); self.update_direct_mods_list(profile_name); return
        try:
            if mod_info['active']:
                renamed_count = 0
                for root, _, files in os.walk(mod_path):
                    for file_name in files:
                        if file_name.lower().endswith('.ini'): os.rename(os.path.join(root, file_name), os.path.join(root, file_name + '.disabled')); renamed_count += 1
                if renamed_count == 0: QMessageBox.information(self, "Información", "No se encontraron archivos .ini para desactivar.")
            else:
                for root, _, files in os.walk(mod_path):
                    for file_name in files:
                        if file_name.lower().endswith('.ini.disabled'): os.rename(os.path.join(root, file_name), os.path.join(root, file_name[:-9]))
        except OSError as e: QMessageBox.critical(self, "Error de Archivo", f"No se pudo renombrar los archivos del mod:\n{e}")
        self.update_direct_mods_list(profile_name)

    def remove_direct_mod(self, profile_name, mod_info_to_delete, confirm=True):
        if not mod_info_to_delete: return

        if confirm:
            question_text = self.translator.translate("msg_confirm_delete_mod_permanent", name=mod_info_to_delete.get('display_name', mod_info_to_delete['name']))
            reply = QMessageBox.question(self, self.translator.translate("title_confirm"), question_text,
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if reply != QMessageBox.StandardButton.Yes: return
        mod_path = os.path.join(self.get_game_mods_path(self.current_game), mod_info_to_delete['folder_name'])
        if not self._safe_remove_directory(mod_path):
            self.update_direct_mods_list_cards(profile_name) 
            return

        old_icon = mod_info_to_delete.get('icon')
        if old_icon and os.path.exists(old_icon) and self.icons_cache_path in old_icon:
            os.remove(old_icon)
        
        profile = self.profiles[self.current_game][self.current_category][profile_name]
        profile['mods'] = [m for m in profile['mods'] if m['folder_name'] != mod_info_to_delete['folder_name']]
        self.save_profiles()
        self.update_direct_mods_list_cards(profile_name)

    def _check_for_command_file(self):
        if not os.path.exists(self.command_file_path):
            return
        print(f"[{time.time()}] DETECTADO el archivo de comando: {self.command_file_path}")
        try:
            with open(self.command_file_path, 'r') as f:
                url = f.read().strip()
            os.remove(self.command_file_path)
            print(f"Archivo de comando leído y borrado. Contenido: '{url}'")
            if url:
                self.process_startup_url(url)
        except Exception as e:
            print(f"Error procesando el archivo de comando: {e}")
            if os.path.exists(self.command_file_path):
                os.remove(self.command_file_path)

    def process_startup_url(self, url):
        if not url.startswith("mimm:"):
            return
        print(f"Procesando URL de 1-Click: {url}")

        match = re.search(r'mmdl/(\d+),Mod,(\d+)', url)
        if match:
            file_id, mod_id = match.groups()
            self.showNormal()  
            self.activateWindow() 
            self.raise_()         
            dialog = OneClickInstallDialog(mod_id, file_id, self)
            dialog.exec()
        else:
            print(f"La URL '{url}' no tiene el formato esperado.")

    def _ensure_protocol_is_registered(self):
        app_name = "MIMM"
        try:
            if getattr(sys, 'frozen', False):
                exe_path = sys.executable
                expected_command = f'"{exe_path}" "%1"'
            else:
                python_exe_path = sys.executable
                script_path = os.path.abspath(sys.argv[0])
                expected_command = f'"{python_exe_path}" "{script_path}" "%1"'

            key_path = rf'Software\Classes\{app_name}\shell\open\command'
            needs_registration = False
            
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
                    current_command, _ = winreg.QueryValueEx(key, None)
                    if current_command != expected_command:
                        print("Comando de protocolo incorrecto. Actualizando...")
                        needs_registration = True
            except FileNotFoundError:
                print("Protocolo no registrado. Registrando...")
                needs_registration = True

            if needs_registration:
                print(f"Registrando comando: {expected_command}")
                main_key_path = rf'Software\Classes\{app_name}'
                with winreg.CreateKey(winreg.HKEY_CURRENT_USER, main_key_path) as key:
                    winreg.SetValue(key, '', winreg.REG_SZ, f'URL:{app_name} Protocol')
                    winreg.SetValueEx(key, 'URL Protocol', 0, winreg.REG_SZ, '')

                    with winreg.CreateKey(key, r'shell\open\command') as cmd_key:
                        winreg.SetValue(cmd_key, '', winreg.REG_SZ, expected_command)
                
                print("Protocolo registrado/actualizado con éxito.")

        except Exception as e:
            print(f"ADVERTENCIA: No se pudo verificar/registrar el protocolo. Error: {e}")

    def show_message(self, title, message, level="info"):
        msg_box = QMessageBox(self)
        msg_box.setWindowTitle(title)
        msg_box.setText(message)
        if level == "critical":
            msg_box.setIcon(QMessageBox.Icon.Critical)
        elif level == "warning":
            msg_box.setIcon(QMessageBox.Icon.Warning)
        else:
            msg_box.setIcon(QMessageBox.Icon.Information)
        msg_box.exec()

    def setup_profile_mods_tab(self, parent_widget, profile_name):
        layout = QVBoxLayout(parent_widget)
        layout.setContentsMargins(5, 5, 5, 5) 
        
        category_type = self.category_widgets[self.current_category]['type']
        is_managed_profile = category_type != 'direct_management'
        
        scan_callback = None
        if is_managed_profile:
            search_bar, mods_list = self.setup_managed_mod_ui(profile_name)
            add_callback = lambda: self.import_managed_mod(profile_name)
            scan_callback = lambda: self.scan_and_register_untracked_mods(profile_name)
        else:
            search_bar, mods_list = self.setup_direct_management_ui_cards(profile_name)
            add_callback = lambda: self.import_direct_mod(profile_name)
            
        search_layout = QHBoxLayout()
        search_layout.addWidget(search_bar)
        layout.addLayout(search_layout)
        mods_container = QFrame()
        mods_container.setFrameShape(QFrame.Shape.NoFrame)
        mods_container_layout = QVBoxLayout(mods_container)
        mods_container_layout.setContentsMargins(0, 0, 0, 0)
        mods_container_layout.addWidget(mods_list)
        layout.addWidget(mods_container)
        self._setup_floating_buttons(mods_container, add_callback, scan_callback)

    def _install_direct_mod_from_api(self, profile_name, mod_data, archive_path):
        mod_folder_name = self._sanitize_filename(mod_data.get('_sName'))
        mods_path = self.get_game_mods_path(self.current_game)
        mod_dest_path = os.path.join(mods_path, mod_folder_name)

        if os.path.exists(mod_dest_path):
            self.show_message(
                self.translator.translate("title_conflict"), 
                self.translator.translate("msg_mod_exists", name=mod_folder_name), 
                "warning"
            )
            return

        self._extract_and_copy_mod(archive_path, mod_dest_path)
        
        profile = self.profiles[self.current_game][self.current_category][profile_name]
        
        icon_path = self._download_and_save_mod_icon(mod_data, profile_name, mod_folder_name)

        new_mod_info = {
            "name": mod_folder_name, "folder_name": mod_folder_name,
            "display_name": mod_data.get('_sName'),
            "creator": mod_data.get('_aSubmitter', {}).get('_sName'),
            "url": mod_data.get('_sProfileUrl'),
            "profile_url": mod_data.get('_sProfileUrl'),
            "icon": icon_path
        }
        profile["mods"].append(new_mod_info)
        self.save_profiles()
        self.update_direct_mods_list_cards(profile_name)
        self._simulate_f10_press() 
        self.show_message(
            self.translator.translate("success_title"), 
            self.translator.translate("success_mod_installed", name=mod_folder_name)
        )

    def _copy_icon_to_cache(self, source_path, base_filename):
        if not source_path or not os.path.exists(source_path):
            return None
        try:
            if self.icons_cache_path in os.path.normpath(source_path):
                return source_path
            ext = os.path.splitext(source_path)[1] or ".png"
            final_name = self._sanitize_filename(f"{base_filename}_{int(time.time())}{ext}")
            final_path = os.path.join(self.icons_cache_path, final_name)
            shutil.copy(source_path, final_path)
            return final_path
        except Exception as e:
            print(f"No se pudo copiar el icono a la caché: {e}")
            return None

    def _install_managed_mod_from_api(self, profile_name, mod_data, archive_path, forced_slot_id=None):
        mod_name = self._sanitize_filename(mod_data.get('_sName'))
        profile = self.profiles[self.current_game][self.current_category][profile_name]

        profile_folder_name = profile['folder_name']
        if forced_slot_id is not None:
            slot_id = forced_slot_id
        else:
            slot_id = len(profile.get("mods", [])) + 1
            
        mod_dest_path = os.path.join(self.get_management_path(self.current_game), profile_folder_name, mod_name)

        self._extract_and_copy_mod(archive_path, mod_dest_path)
        for root, _, files in os.walk(mod_dest_path):
            for file in files:
                if file.lower().endswith('.ini'):
                    self._rewrite_ini_file(os.path.join(root, file), slot_id, profile_folder_name, mod_name)
        
        icon_path = self._download_and_save_mod_icon(mod_data, profile_name, mod_name)
        
        new_mod_info = {
            "name": mod_name, "path": mod_dest_path, "slot_id": slot_id,
            "display_name": mod_data.get('_sName'),
            "creator": mod_data.get('_aSubmitter', {}).get('_sName'),
            "url": mod_data.get('_sProfileUrl'),
            "profile_url": mod_data.get('_sProfileUrl'),
            "icon": icon_path
        }
        
        profile["mods"].append(new_mod_info)
        self._rewrite_profile_ini(profile_name, profile)
        self.save_profiles()
        self.update_managed_mods_list(profile_name)
        self._simulate_f10_press()
        self.show_message(
            self.translator.translate("success_title"), 
            self.translator.translate("success_mod_installed", name=mod_name)
        )
        
    def _download_and_save_mod_icon(self, mod_data, profile_name, mod_name):
        previews_data = mod_data.get('_aPreviewMedia')
        images_list = []
        if isinstance(previews_data, dict):
            images_list = previews_data.get('_aImages', [])
        elif isinstance(previews_data, list):
            images_list = previews_data
        
        if not images_list:
            print(f"No se encontró lista de imágenes para el mod '{mod_name}'")
            return None

        valid_image_info = None
        for img in images_list:
            if isinstance(img, dict) and img.get('_sBaseUrl') and (img.get('_sFile') or img.get('_sFile670')):
                valid_image_info = img
                break

        if not valid_image_info:
            print(f"No se encontró una imagen con URL descargable para el mod '{mod_name}'")
            return None
        
        file_key = '_sFile670' if '_sFile670' in valid_image_info else '_sFile'
        img_url = valid_image_info['_sBaseUrl'] + '/' + valid_image_info[file_key]
        
        try:
            response = requests.get(img_url, timeout=15, headers={'User-Agent': 'MIMM/1.0'})
            response.raise_for_status()
            image_content = response.content

            pixmap_validator = QPixmap()
            if not pixmap_validator.loadFromData(image_content):
                print(f"Error: Los datos de {img_url} no son una imagen válida.")
                return None

            ext = os.path.splitext(img_url)[1] or ".jpg" 
            if '?' in ext: ext = ext.split('?')[0] 
            
            final_name = self._sanitize_filename(f"mod_{profile_name}_{mod_name}_{int(time.time())}{ext}")
            final_path = os.path.join(self.icons_cache_path, final_name)
            
            with open(final_path, 'wb') as f:
                f.write(image_content)

            if os.path.exists(final_path) and os.path.getsize(final_path) > 0:
                return final_path
            else:
                print(f"Error: El guardado del icono falló para {final_path}")
                return None

        except requests.RequestException as e:
            print(f"No se pudo descargar el icono del mod: {e}")
            return None
        except Exception as e:
            print(f"Error inesperado al procesar el icono: {e}")
            return None

    def install_mod_from_api(self, profile_name, mod_data, file_data, forced_slot_id=None):
        if not patoolib:
            self.show_message(self.translator.translate("title_error"), self.translator.translate("msg_patool_required"), "critical")
            return
        download_url = file_data.get('_sDownloadUrl')
        if not download_url:
            self.show_message(self.translator.translate("title_error"), self.translator.translate("error_no_download_url"), "critical")
            return
        
        mod_name = mod_data.get('_sName', "Mod")
        self.download_queue_manager.add_job(download_url, mod_name, profile_name, mod_data, file_data)
        
    def _extract_and_copy_mod(self, archive_path, dest_path):
        from PyQt6.QtWidgets import QDialog, QVBoxLayout, QLabel, QProgressBar
        dialog = QDialog(self)
        dialog.setWindowTitle(self.translator.translate("title_extracting") if self.translator else "Extracting...")
        dialog.setMinimumWidth(300)
        dialog.setModal(True)
        dialog.setWindowFlags(dialog.windowFlags() & ~Qt.WindowType.WindowCloseButtonHint)
        
        layout = QVBoxLayout(dialog)
        label = QLabel("Extracting and installing mod files, please wait...")
        label.setStyleSheet("color: #FFFFFF; font-size: 10pt;")
        layout.addWidget(label)
        
        progress = QProgressBar()
        progress.setRange(0, 0)
        progress.setStyleSheet(
            "QProgressBar { background-color: rgba(255, 255, 255, 0.1); border: none; border-radius: 3px; } "
            "QProgressBar::chunk { background-color: #3b82f6; border-radius: 3px; }"
        )
        layout.addWidget(progress)
        
        thread = ExtractionThread(archive_path, dest_path, self)
        
        success = [True]
        error_msg = [""]
        
        def on_finished(ok, err):
            success[0] = ok
            error_msg[0] = err
            dialog.accept()
            
        thread.finished.connect(on_finished)
        thread.start()
        
        dialog.exec()
        
        if not success[0]:
            raise Exception(error_msg[0])

    def _download_mod_icon(self, mod_data, profile_name, mod_name):
        previews = mod_data.get('_aPreviewMedia', [])
        if not (isinstance(previews, list) and previews):
            return None

        img_info = previews[0]
        file_key = '_sFile670'
        if not (isinstance(img_info, dict) and img_info.get('_sBaseUrl') and img_info.get(file_key)):
            return None

        img_url = img_info['_sBaseUrl'] + '/' + img_info[file_key]
        
        try:
            response = requests.get(img_url, timeout=15, headers={'User-Agent': 'MIMM/1.0'})
            response.raise_for_status()
            image_content = response.content
            pixmap_validator = QPixmap()
            if not pixmap_validator.loadFromData(image_content):
                print(f"Error: Los datos de {img_url} no son una imagen válida.")
                return None
            return self._save_image_content_to_cache(image_content, profile_name, mod_name)

        except requests.RequestException as e:
            print(f"No se pudo descargar el icono del mod: {e}")
            return None

    def _get_contrasting_icon_color(self, color):
        luminance = (0.2126 * color.redF() + 0.7152 * color.greenF() + 0.0722 * color.blueF())
        if luminance > 0.5:
            return QColor(Qt.GlobalColor.black)
        else:
            return QColor(Qt.GlobalColor.white)

    def _setup_floating_buttons(self, parent_widget, add_callback, scan_callback=None):
        highlight_color = self.palette().color(QPalette.ColorRole.Highlight)
        icon_color = self._get_contrasting_icon_color(highlight_color)
        btn_size, icon_size = 75, 42
        scan_btn_size, scan_icon_size = 55, 30
        stylesheet = f"""
            QPushButton {{
                background-color: {highlight_color.name()}; border: none;
                border-radius: {btn_size // 2}px; outline: none;
            }}
            QPushButton:hover {{ background-color: {highlight_color.lighter(115).name()}; }}
            QPushButton:pressed {{ background-color: {highlight_color.darker(115).name()}; }}
        """
        scan_stylesheet = f"""
            QPushButton {{
                background-color: {highlight_color.name()}; border: none;
                border-radius: {scan_btn_size // 2}px; outline: none;
            }}
            QPushButton:hover {{ background-color: {highlight_color.lighter(115).name()}; }}
            QPushButton:pressed {{ background-color: {highlight_color.darker(115).name()}; }}
        """
        self.add_mod_button = QPushButton(parent=parent_widget)
        self.add_mod_button.setToolTip(self.translator.translate("tooltip_import_new_mod"))
        self.add_mod_button.setFixedSize(btn_size, btn_size)
        self.add_mod_button.setIcon(self._create_colored_icon(self.ICON_ADD, icon_color))
        self.add_mod_button.setIconSize(QSize(icon_size, icon_size))
        self.add_mod_button.setStyleSheet(stylesheet)
        self.add_mod_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_mod_button.clicked.connect(add_callback)
        self.add_mod_button.show()

        if hasattr(self, 'scan_mods_button'):
            delattr(self, 'scan_mods_button')

        if scan_callback:
            self.scan_mods_button = QPushButton(parent=parent_widget)
            self.scan_mods_button.setToolTip(self.translator.translate("tooltip_scan_unregistered_mods"))
            self.scan_mods_button.setFixedSize(scan_btn_size, scan_btn_size)
            self.scan_mods_button.setIcon(self._create_colored_icon(self.ICON_UPDATE, icon_color))
            self.scan_mods_button.setIconSize(QSize(scan_icon_size, scan_icon_size))
            self.scan_mods_button.setStyleSheet(scan_stylesheet)
            self.scan_mods_button.setCursor(Qt.CursorShape.PointingHandCursor)
            self.scan_mods_button.clicked.connect(scan_callback)
            self.scan_mods_button.show()

        QTimer.singleShot(5, self._reposition_floating_buttons)

    def update_mod(self, profile_name, mod_info):
        original_mod_name = mod_info.get("name")
        if not original_mod_name:
            self.show_message(self.translator.translate("title_error"), self.translator.translate("msg_update_no_original_name"), "critical")
            return

        game_id = self.game_data[self.current_game].get("game_id")
        if not game_id:
            self.show_message(self.translator.translate("title_error"), self.translator.translate("msg_update_no_api_search"), "critical")
            return

        existing_icon_path = mod_info.get("icon")
        old_mod_path = mod_info.get("path")
        old_folder_name = mod_info.get("folder_name")

        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        
        API_BYTE_MAX_LENGTH = 50
        search_name = original_mod_name
        
        if len(original_mod_name.encode('utf-8')) > API_BYTE_MAX_LENGTH:
            truncated_chars = []
            current_byte_length = 0
            for char in original_mod_name:
                char_bytes = char.encode('utf-8')
                if current_byte_length + len(char_bytes) > API_BYTE_MAX_LENGTH:
                    break
                truncated_chars.append(char)
                current_byte_length += len(char_bytes)
            search_name = "".join(truncated_chars)
        
        try:
            search_url = f"https://gamebanana.com/apiv11/Game/{game_id}/Subfeed"
            params = {"_nPage": 1, "_sSort": "new", "_sName": search_name}
            response = requests.get(search_url, params=params, timeout=20, headers={'User-Agent': 'MIMM/1.0'})
            response.raise_for_status()
            search_data = response.json()

            mod_id, remote_mod_data = None, None
            for record in search_data.get("_aRecords", []):
                if record.get("_sModelName") == "Mod" and record.get("_sName") == original_mod_name:
                    mod_id, remote_mod_data = record.get("_idRow"), record
                    break

            if not mod_id:
                self.show_message(self.translator.translate("title_not_found"), self.translator.translate("msg_update_no_exact_match", name=original_mod_name))
                return

            files_url = f"https://gamebanana.com/apiv11/Mod/{mod_id}"
            params = {"_csvProperties": "_aFiles"}
            response = requests.get(files_url, params=params, timeout=20, headers={'User-Agent': 'MIMM/1.0'})
            response.raise_for_status()
            files_list = response.json().get("_aFiles", [])

            if not files_list:
                self.show_message(self.translator.translate("title_no_files"), self.translator.translate("msg_update_no_downloadable_files"))
                return

        except requests.RequestException as e:
            self.show_message(self.translator.translate("title_network_error"), self.translator.translate("msg_update_search_failed", e=e), "critical")
            return
        finally:
            if QApplication.overrideCursor():
                QApplication.restoreOverrideCursor()

        file_to_install = files_list[0]
        if len(files_list) > 1:
            dialog = FileSelectionDialog(files_list, self)
            if dialog.exec(): file_to_install = dialog.selected_file
            else: return
        if not file_to_install: return

        question_text = self.translator.translate("msg_confirm_update_replace",
                                                display_name=mod_info.get('display_name'),
                                                file_name=file_to_install.get('_sFile'))
        reply = QMessageBox.question(self, self.translator.translate("title_confirm_update"),
                                    question_text,
                                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)

        if reply == QMessageBox.StandardButton.Yes:
            download_url = file_to_install.get('_sDownloadUrl')
            if not download_url:
                self.show_message(self.translator.translate("title_error"), self.translator.translate("error_no_download_url"), "critical")
                return

            self.download_queue_manager.add_job(
                download_url,
                original_mod_name,
                profile_name,
                remote_mod_data,
                file_to_install,
                is_upgrade=True,
                old_folder_name=old_folder_name,
                old_mod_path=old_mod_path,
                existing_icon_path=existing_icon_path,
                slot_to_preserve=slot_to_preserve
            )

    def complete_background_job(self, job):
        profile_name = job.profile_name
        mod_data = job.mod_data
        archive_path = job.temp_file_path

        if job.is_upgrade:
            profile = self.profiles[self.current_game][self.current_category][profile_name]
            category_type = self.category_widgets[self.current_category]['type']

            if category_type == 'direct_management':
                full_old_path = os.path.join(self.get_game_mods_path(self.current_game), job.old_folder_name)
                self._safe_remove_directory(full_old_path)
                profile['mods'] = [m for m in profile['mods'] if m.get('folder_name') != job.old_folder_name]
            else:
                self._safe_remove_directory(job.old_mod_path)
                profile['mods'] = [m for m in profile['mods'] if m.get('path') != job.old_mod_path]

            sanitized_mod_name = self._sanitize_filename(mod_data.get('_sName'))
            
            if category_type == 'direct_management':
                mod_dest_path = os.path.join(self.get_game_mods_path(self.current_game), sanitized_mod_name)
                self._extract_and_copy_mod(archive_path, mod_dest_path)
                new_mod_info = {
                    "name": job.name, "folder_name": sanitized_mod_name,
                    "display_name": mod_data.get('_sName'),
                    "creator": mod_data.get('_aSubmitter', {}).get('_sName'),
                    "url": mod_data.get('_sProfileUrl'),
                    "profile_url": mod_data.get('_sProfileUrl'),
                    "icon": job.existing_icon_path
                }
                profile["mods"].append(new_mod_info)
            else:
                profile_folder_name = profile['folder_name']
                mod_dest_path = os.path.join(self.get_management_path(self.current_game), profile_folder_name, sanitized_mod_name)
                self._extract_and_copy_mod(archive_path, mod_dest_path)
                for root, _, files in os.walk(mod_dest_path):
                    for file in files:
                        if file.lower().endswith('.ini'):
                            self._rewrite_ini_file(os.path.join(root, file), job.slot_to_preserve, profile_folder_name, sanitized_mod_name)
                new_mod_info = {
                    "name": job.name, "path": mod_dest_path, "slot_id": job.slot_to_preserve,
                    "display_name": mod_data.get('_sName'),
                    "creator": mod_data.get('_aSubmitter', {}).get('_sName'),
                    "url": mod_data.get('_sProfileUrl'),
                    "profile_url": mod_data.get('_sProfileUrl'),
                    "icon": job.existing_icon_path
                }
                profile["mods"].append(new_mod_info)
                profile['mods'].sort(key=lambda m: m.get('slot_id', 999))
            
            self.save_profiles()
            
            if (self.profile_list and 
                self.profile_list.currentItem() and 
                self.profile_list.currentItem().data(Qt.ItemDataRole.UserRole) == profile_name):
                if category_type == 'direct_management':
                    self.update_direct_mods_list_cards(profile_name)
                else:
                    self.update_managed_mods_list(profile_name)
                    
            self._simulate_f10_press()
            self.show_message(self.translator.translate("success_title"), self.translator.translate("msg_mod_updated_successfully"))
        else:
            category_type = self.category_widgets[self.current_category]['type']
            installer_func = self._install_direct_mod_from_api if category_type == 'direct_management' else self._install_managed_mod_from_api
            installer_func(profile_name, mod_data, archive_path)

    def scan_and_register_untracked_mods(self, profile_name):
        profile = self.profiles[self.current_game][self.current_category][profile_name]
        category_type = self.category_widgets[self.current_category]['type']

        if category_type == 'direct_management':
            self.show_message("Función no aplicable", "Esta función solo está disponible para perfiles de gestión de mods (no gestión directa).")
            return

        profile_folder_name = profile['folder_name']
        management_path = self.get_management_path(self.current_game)
        scan_path = os.path.join(management_path, profile_folder_name)
        
        registered_folders = {mod.get('name') for mod in profile.get("mods", [])}

        if not os.path.isdir(scan_path):
            return
            
        untracked_folders = []
        for item in os.listdir(scan_path):
            item_path = os.path.join(scan_path, item)
            if os.path.isdir(item_path) and item not in registered_folders:
                untracked_folders.append(item)

        if not untracked_folders:
            self.show_message(self.translator.translate("sync_title"), self.translator.translate("sync_no_unregistered_mods"))
            return

        added_mods_count = 0
        for mod_folder in untracked_folders:
            info_dialog = ModInfoDialog(mod_info={"display_name": mod_folder.replace("_", " ")}, parent=self)
            if not info_dialog.exec():
                continue

            details = info_dialog.get_details()
            if not details["display_name"]:
                details["display_name"] = mod_folder
                
            slot_id = len(profile.get("mods", [])) + 1
            mod_dest_path = os.path.join(scan_path, mod_folder)
            
            for root, _, files in os.walk(mod_dest_path):
                for file in files:
                    if file.lower().endswith('.ini'):
                        self._rewrite_ini_file(os.path.join(root, file), slot_id, profile_folder_name, mod_folder)

            icon_path = self._copy_icon_to_cache(details['icon_source_path'], f"mod_{profile_name}_{mod_folder}")
            
            new_mod_info = {
                "name": mod_folder,
                "path": mod_dest_path,
                "slot_id": slot_id,
                "display_name": details["display_name"],
                "creator": details["creator"],
                "url": details["url"],
                "icon": icon_path
            }
            profile["mods"].append(new_mod_info)
            added_mods_count += 1
            
        if added_mods_count > 0:
            self._rewrite_profile_ini(profile_name, profile)
            self.save_profiles()
            self.update_managed_mods_list(profile_name)
            self._simulate_f10_press()
            self.show_message(self.translator.translate("success_title"), self.translator.translate("sync_success_message", count=added_mods_count))
        
    def on_mod_state_changed_from_overlay(self, game, category, profile_name, mod_data):
        print(f"ModManager: Recibida señal de actualización desde el overlay para {profile_name}")
        self.profiles = self.load_profiles()
        
        if (self.current_game == game and
            self.current_category == category and
            self.profile_list.currentItem() and
            self.profile_list.currentItem().data(Qt.ItemDataRole.UserRole) == profile_name):
            print("La vista actual coincide. Refrescando la lista de mods...")
            category_type = self.category_widgets[self.current_category]['type']
            if category_type == 'direct_management':
                self.update_direct_mods_list_cards(profile_name)
            else:
                self.update_managed_mods_list(profile_name)
        else:
            print("La vista actual no coincide, no se requiere refresco de UI.")

    def get_management_path(self, game):
        if not self.xxmi_path or game not in self.game_data: return None
        return os.path.join(self.get_game_mods_path(game), self.management_folder_name)
        
    def setup_global_structure(self, game):
        self.migoto_config.setup_global_structure(self.get_management_path(game))
        self._ensure_foreground_check_disabled(game)

    def _ensure_foreground_check_disabled(self, game):
        self.migoto_config.ensure_foreground_check_disabled(game, self.xxmi_path, self.game_data)

    def _repair_global_ini(self, game):
        self.migoto_config.repair_global_ini(self.get_management_path(game))
            
    def load_config(self):
        path = os.path.join(self.app_data_path, "config.json") 
        if os.path.exists(path):
            try:
                with open(path, 'r') as f: return json.load(f)
            except json.JSONDecodeError: return {}
        return {}
        
    def save_config(self):
        path = os.path.join(self.app_data_path, "config.json") 
        with open(path, 'w') as f: json.dump(self.config, f, indent=4)
        
    def load_profiles(self):
        path = os.path.join(self.app_data_path, "mod_manager_profiles.json")
        if os.path.exists(path):
            try:
                with open(path, 'r') as f: return json.load(f)
            except json.JSONDecodeError: return {}
        return {}
    
    def _setup_tray_icon(self):
        icon_path = resource_path("app_icon.ico")
        app_icon = QIcon(icon_path)
        
        if app_icon.isNull():
            print("ADVERTENCIA: No se pudo cargar 'app_icon.ico'. Usando icono por defecto.")
            app_icon = QIcon(self.style().standardPixmap(QStyle.StandardPixmap.SP_ComputerIcon))
        
        self.setWindowIcon(app_icon)
        self.tray_icon = QSystemTrayIcon(app_icon, self)

        self.tray_icon.setToolTip("Model Importer Mod Manager")

        tray_menu = QMenu()
        self.tray_menu_actions = {
            "tray_open": QAction(self.translator.translate("tray_open"), self),
            "tray_overlay": QAction(self.translator.translate("tray_overlay"), self),
            "tray_quit": QAction(self.translator.translate("tray_quit"), self)
        }
        
        self.tray_menu_actions["tray_open"].triggered.connect(self.show_window_from_tray)
        self.tray_menu_actions["tray_overlay"].setCheckable(True)
        self.tray_menu_actions["tray_overlay"].setChecked(True)
        self.tray_menu_actions["tray_overlay"].toggled.connect(self.toggle_overlay_functionality)
        self.tray_menu_actions["tray_quit"].triggered.connect(self.quit_application)
        
        tray_menu.addAction(self.tray_menu_actions["tray_open"])
        tray_menu.addSeparator()
        tray_menu.addAction(self.tray_menu_actions["tray_overlay"])
        tray_menu.addSeparator()
        tray_menu.addAction(self.tray_menu_actions["tray_quit"])
        
        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.activated.connect(self.on_tray_icon_activated)
        self.tray_icon.show()

    def save_profiles(self):
        path = os.path.join(self.app_data_path, "mod_manager_profiles.json") 
        with open(path, 'w') as f:
            json.dump(self.profiles, f, indent=4)
        if hasattr(self, 'overlay_controller'):
            self.overlay_controller.reload_profiles()

    def show_window_from_tray(self):
        self.setVisible(True)
        self.activateWindow()
        self.raise_()

    def on_tray_icon_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.show_window_from_tray()

    def toggle_overlay_functionality(self, checked):
        if not hasattr(self, 'overlay_controller') or self.overlay_controller is None:
            self.overlay_controller = OverlayController(self, self.translator)
            self.overlay_controller.mod_state_changed_from_overlay.connect(self.on_mod_state_changed_from_overlay)
        if checked:
            self.overlay_controller.resume_listeners() 
        else:
            self.overlay_controller.pause_listeners()

    def quit_application(self):
        print("Saliendo de la aplicación...")
        if hasattr(self, 'icon_sync_thread') and self.icon_sync_thread.isRunning():
            print("Deteniendo el hilo de sincronización de iconos...")
            self.icon_sync_thread.quit()
            self.icon_sync_thread.wait()
            print("Hilo detenido.")
        self.is_quitting = True
        self.close() 


    def on_category_changed(self, category_key):
        if category_key == "Personajes":
            self.cat_char_btn.setChecked(True)
            self.cat_misc_btn.setChecked(False)
        else:
            self.cat_char_btn.setChecked(False)
            self.cat_misc_btn.setChecked(True)
            
        # Map our V2 categories to MIMM's internal categories
        # WW has Personajes and Otros
        # GI has Personajes, Armas, Otros
        # HSR has Personajes, Armas, Otros
        # ZZZ has Personajes, Bangboos, Otros
        
        categories = self.game_data[self.current_game]["categories"]
        if category_key not in categories:
            # Fallback to whatever category exists
            actual_key = next((k for k in categories if k == "Otros" or k != "Personajes"), list(categories.keys())[0])
            self.current_category = actual_key
        else:
            self.current_category = category_key
            
        self.update_profile_list()

    def on_game_changed(self, game_name):
        self.current_game = game_name
        self.game_title_label.setText(game_name)
        self.setup_global_structure(game_name)
        
        # Save last game in config
        self.config["last_game"] = game_name
        self.save_config()
        
        # Sync the segmented control visibility and translation
        categories = self.game_data[game_name]["categories"]
        if "Personajes" in categories:
            self.cat_char_btn.show()
        else:
            self.cat_char_btn.hide()
            
        # Select first category
        self.update_category_ui(game_name)
        
        # If browser tab is active, reload it for the new game
        if self.workspace.currentIndex() == 1:
            self.open_browser_for_all()

    def on_nav_clicked(self):
        sender = self.sender()
        active_tab_id = None
        for tab_id, btn in self.nav_buttons.items():
            if btn == sender:
                btn.setChecked(True)
                active_tab_id = tab_id
            else:
                btn.setChecked(False)
                
        # Switch workspace
        if active_tab_id == "manager":
            self.workspace.setCurrentIndex(0)
        elif active_tab_id == "browser":
            self.open_browser_for_all()
            self.workspace.setCurrentIndex(1)
            
        elif active_tab_id == "settings":
            # Load SettingsTab dynamically
            while self.settings_layout.count() > 0:
                child = self.settings_layout.takeAt(0)
                if child.widget():
                    child.widget().deleteLater()
            list_widget = self.profile_list
            current_item = list_widget.currentItem()
            profile_name = current_item.data(Qt.ItemDataRole.UserRole) if current_item else ""
            try:
                from lib.settings_tab import SettingsTab
                settings_widget = SettingsTab(profile_name, self)
                self.settings_layout.addWidget(settings_widget)
            except Exception as e:
                print(f"Error loading SettingsTab: {e}")
            self.workspace.setCurrentIndex(2)
            
        elif active_tab_id == "info":
            # Load InfoTab dynamically
            while self.info_layout.count() > 0:
                child = self.info_layout.takeAt(0)
                if child.widget():
                    child.widget().deleteLater()
            list_widget = self.profile_list
            current_item = list_widget.currentItem()
            profile_name = current_item.data(Qt.ItemDataRole.UserRole) if current_item else ""
            try:
                from lib.info_tab import InfoTab
                info_widget = InfoTab(profile_name, self)
                self.info_layout.addWidget(info_widget)
            except Exception as e:
                print(f"Error loading InfoTab: {e}")
            self.workspace.setCurrentIndex(3)

    def launch_game(self):
        # Execute XXMI launcher
        # We find the executable based on game folder name
        game_folder = self.game_data[self.current_game]["folder"]
        launcher_name = f"{game_folder} Launcher.exe"
        launcher_path = os.path.join(self.xxmi_path, game_folder, launcher_name)
        
        # Also check general 3DMigoto Loader
        migoto_loader = os.path.join(self.xxmi_path, game_folder, "3DMigoto Loader.exe")
        
        executable = launcher_path if os.path.exists(launcher_path) else migoto_loader
        
        if os.path.exists(executable):
            import subprocess
            try:
                subprocess.Popen(executable, cwd=os.path.dirname(executable))
                print(f"Launched loader: {executable}")
            except Exception as e:
                QMessageBox.critical(self, "Launch Error", f"Failed to launch XXMI loader: {e}")
        else:
            QMessageBox.critical(self, "Launcher Not Found", f"Could not find loader at:\n{executable}")

    def filter_profile_list(self, text):
        # Search filter profiles
        for i in range(self.profile_list.count()):
            item = self.profile_list.item(i)
            profile_name = item.data(Qt.ItemDataRole.UserRole)
            item.setHidden(text.lower() not in profile_name.lower())

    def open_browser_for_all(self):
        while self.browser_layout.count() > 0:
            child = self.browser_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
        try:
            from lib.download_tab import DownloadTab
            download_widget = DownloadTab(None, "all", self)
            self.browser_layout.addWidget(download_widget)
        except Exception as e:
            print(f"Error loading DownloadTab: {e}")

    def open_browser_for_profile(self, profile_name, api_category_id):
        # Focus on the browser tab button visually
        for tab_id, btn in self.nav_buttons.items():
            btn.setChecked(tab_id == "browser")
            
        # Clear old browser tab
        while self.browser_layout.count() > 0:
            child = self.browser_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
                
        try:
            from lib.download_tab import DownloadTab
            download_widget = DownloadTab(profile_name, api_category_id, self)
            self.browser_layout.addWidget(download_widget)
        except Exception as e:
            print(f"Error loading DownloadTab: {e}")
            
        self.workspace.setCurrentIndex(1)

    def closeEvent(self, event):
        if self.is_quitting:
            self.config = self.load_config() 
            self.config['window_maximized'] = self.isMaximized()
            self.config['window_geometry'] = self.saveGeometry().toBase64().data().decode('utf-8')
            self.save_config() 
            self.tray_icon.hide()
            if hasattr(self, 'overlay_controller') and self.overlay_controller is not None:
                if hasattr(self.overlay_controller, 'key_listener'):
                    self.overlay_controller.key_listener.stop()
            QApplication.instance().quit()
            event.accept()
        else:
            self.hide()
            self.tray_icon.showMessage(
                self.translator.translate("tray_running_title"),
                self.translator.translate("tray_running_message"),
                QSystemTrayIcon.MessageIcon.Information,
                2000
            )
            event.ignore()

def start_application():
    app_data_path = os.path.join(os.getenv('APPDATA'), "MIMM")
    os.makedirs(app_data_path, exist_ok=True)
    command_file_path = os.path.join(app_data_path, "mimm_command.lock")
    startup_url = None
    if len(sys.argv) > 1 and sys.argv[1].strip().lower().startswith("mimm:"):
        startup_url = sys.argv[1].strip()
    
    mutex_name = "MIMM_Global_Mutex_XxR09xX"
    instance = SingleInstance(name=mutex_name)

    if instance.is_running:
        if startup_url:
            try:
                with open(command_file_path, 'w') as f: f.write(startup_url)
                window_title = "Model Importer Mod Manager" 
                hwnd = win32gui.FindWindow(None, window_title)
                if hwnd:
                    win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
                    win32gui.SetForegroundWindow(hwnd)
            except Exception as e: print(f"Error en la instancia mensajera: {e}")
        return None, None

    missing_deps = []
    if not win32api: missing_deps.append("'pywin32'")
    if not patoolib: missing_deps.append("'patool' y 'py7zr'")
    if not requests: missing_deps.append("'requests'")
    
    if missing_deps:
        QMessageBox.critical(None, "Faltan Dependencias", f"Faltan las siguientes librerías: {', '.join(missing_deps)}.")
        sys.exit(1)

    QApplication.setQuitOnLastWindowClosed(False)
    manager = ModManager(startup_url=startup_url)
    return manager, instance
