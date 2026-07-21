import os
import base64
from PyQt6.QtWidgets import QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton
from PyQt6.QtCore import Qt, QSize, QPropertyAnimation, QPoint, pyqtSignal, QRectF, QByteArray
from PyQt6.QtGui import QColor, QIcon, QPixmap, QPainter, QBrush, QPainterPath, QPen
from PyQt6.QtSvg import QSvgRenderer

# SVG Icon Base64 Constants
ICON_ADD = "PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNCIgaGVpZ2h0PSIyNCIgdmlld0JveD0iMCAwIDI0IDI0IiBmaWxsPSJub25lIiBzdHJva2U9ImN1cnJlbnRDb2xvciIgc3Ryb2tlLXdpZHRoPSIyIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiPjxsaW5lIHgxPSIxMiIgeTE9IjUiIHgyPSIxMiIgeTI9IjE5Ii8+PGxpbmUgeDE9IjUiIHkxPSIxMiIgeDI9IjE5IiB5Mj0iMTIiLz48L3N2Zz4="
ICON_EDIT = "PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNCIgaGVpZ2h0PSIyNCIgdmlld0JveD0iMCAwIDI0IDI0IiBmaWxsPSJub25lIiBzdHJva2U9ImN1cnJlbnRDb2xvciIgc3Ryb2tlLXdpZHRoPSIyIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiPjxwYXRoIGQ9Ik0xMiAzSDVhMiAyIDAgMCAwLTIgMnYxNGEyIDIgMCAwIDAgMiAyaDE0YTIgMiAwIDAgMCAyLTJ2LTciLz48cGF0aCBkPSJNMTguMzcgMi42M2EyLjEyMSAyLjEyMSAwIDAgMSAzIDNMMTIgMTVsLTQgMSAxLTQgOS4zNy05LjM3eiIvPjwvc3ZnPg=="
ICON_REMOVE = "PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNCIgaGVpZ2h0PSIyNCIgdmlld0JveD0iMCAwIDI0IDI0IiBmaWxsPSJub25lIiBzdHJva2U9ImN1cnJlbnRDb2xvciIgc3Ryb2tlLXdpZHRoPSIyIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiPjxwYXRoIGQ9Ik0zIDZoMTgiLz48cGF0aCBkPSJNMTkgNnYxNGEyIDIgMCAwIDEtMiAySDdhMiAyIDAgMCAxLTItMlY2aDE0WiIvPjxwYXRoIGQ9Ik0xMCAxMXY2Ii8+PHBhdGggZD0iTTE0IDExdjYiLz48L3N2Zz4="
ICON_URL = "PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNCIgaGVpZ2h0PSIyNCIgdmlld0JveD0iMCAwIDI0IDI0IiBmaWxsPSJub25lIiBzdHJva2U9ImN1cnJlbnRDb2xvciIgc3Ryb2tlLXdpZHRoPSIyIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiPjxjaXJjbGUgY3g9IjEyIiBjeT0iMTIiIHI9IjEwIj48L2NpcmNsZT48bGluZSB4MT0iMiIgeTE9IjEyIiB4Mj0iMjIiIHkyPSIxMiI+PC9saW5lPjxwYXRoIGQ9Ik0xMiAyYTE1LjMgMTUuMyAwIDAgMSA0IDEwIDE1LjMgMTUuMyAwIDAgMS00IDEwIDE1LjMgMTUuMyAwIDAgMS00LTEwIDE1LjMgMTUuMyAwIDAgMSA0LTEweiI+PC9wYXRoPjwvc3ZnPg=="
ICON_UPDATE = "PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNCIgaGVpZ2h0PSIyNCIgdmlld0JveD0iMCAwIDI0IDI0IiBmaWxsPSJub25lIiBzdHJva2U9ImN1cnJlbnRDb2xvciIgc3Ryb2tlLXdpZHRoPSIyIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiPjxwb2x5bGluZSBwb2ludHM9IjIzIDQgMjMgMTAgMTcgMTAiPjwvcG9seWxpbmU+PHBvbHlsaW5lIHBvaW50cz0iMSAyMCAxIDE0IDcgMTQiPjwvcG9seWxpbmU+PHBhdGggZD0iTTMuNTEgOWE5IDkgMCAwIDEgMTQuODUtMy4zNkwyMyAxME0xIDE0bDQuNjQgNC4zNkE5IDkgMCAwIDAgMjAuNDkgMTUiPjwvcGF0aD48L3N2Zz4="
ICON_NONE = "PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNCIgaGVpZ2h0PSIyNCIgdmlld0JveD0iMCAwIDI0IDI0IiBmaWxsPSJub25lIiBzdHJva2U9ImN1cnJlbnRDb2xvciIgc3Ryb2tlLXdpZHRoPSIyIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiPjxjaXJjbGUgY3g9IjEyIiBjeT0iMTIiIHI9IjEwIj48L2NpcmNsZT48bGluZSB4MT0iMTUiIHkxPSI5IiB4Mj0iOSIgeTI9IjE1Ij48L2xpbmU+PGxpbmUgeDE9IjkiIHkxPSI5IiB4Mj0iMTUiIHkyPSIxNSI+PC9saW5lPjwvc3ZnPg=="
ICON_SEARCH = "PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNCIgaGVpZ2h0PSIyNCIgdmlld0JveD0iMCAwIDI0IDI0IiBmaWxsPSJub25lIiBzdHJva2U9ImN1cnJlbnRDb2xvciIgc3Ryb2tlLXdpZHRoPSIyIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiPjxjaXJjbGUgY3g9IjExIiBjeT0iMTEiIHI9IjgiPjwvY2lyY2xlPjxsaW5lIHgxPSIyMSIgeTE9IjIxIiB4Mj0iMTYuNjUiIHkyPSIxNi42NSI+PC9saW5lPjwvc3ZnPg=="
ICON_DOWNLOAD = "PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNCIgaGVpZHRoPSIyNCIgdmlld0JveD0iMCAwIDI0IDI0IiBmaWxsPSJub25lIiBzdHJva2U9ImN1cnJlbnRDb2xvciIgc3Ryb2tlLXdpZHRoPSIyIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiPjxwYXRoIGQ9Ik0yMSAxNXY0YTIgMiAwIDAgMS0yIDJINWEyIDIgMCAwIDEtMi0ydi00Ij48L3BhdGg+PHBvbHlsaW5lIHBvaW50cz0iNyAxMCAxMiAxNSAxNyAxMCI+PC9wb2x5bGluZT48bGluZSB4MT0iMTIiIHkxPSIxNSIgeDI9IjEyIiB5Mj0iMyI+PC9saW5lPjwvc3ZnPg=="
ICON_ADD_ALL = "PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNCIgaGVpZ2h0PSIyNCIgdmlld0JveD0iMCAwIDI0IDI0IiBmaWxsPSJub25lIiBzdHJva2U9ImN1cnJlbnRDb2xvciIgc3Ryb2tlLXdpZHRoPSIyIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiPjxyZWN0IHg9IjMiIHk9IjMiIHdpZHRoPSI3IiBoZWlnaHQ9IjciPjwvcmVjdD48cmVjdCB4PSIxNCIgeT0iMyIgd2lkdGg9IjciIGhlaWdodD0iNyI+PC9yZWN0PjxyZWN0IHg9IjMiIHk9IjE0IiB3aWR0aD0iNyIgaGVpZ2h0PSI3Ij48L3JlY3Q+PGxpbmUgeDE9IjE3IiB5MT0iMTQiIHgyPSIxNyIgeTI9IjIxIj48L2xpbmU+PGxpbmUgeDE9IjE0IiB5MT0iMTcuNSIgeDI9IjIxIiB5Mj0iMTcuNSI+PC9saW5lPjwvc3ZnPg=="
ICON_SETTINGS = "PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNCIgaGVpZ2h0PSIyNCIgdmlld0JveD0iMCAwIDI0IDI0IiBmaWxsPSJub25lIiBzdHJva2U9ImN1cnJlbnRDb2xvciIgc3Ryb2tlLXdpZHRoPSIyIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiPjxjaXJjbGUgY3g9IjEyIiBjeT0iMTIiIHI9IjMiPjwvY2lyY2xlPjxwYXRoIGQ9Ik0xOS40IDE1YTEuNjUgMS42NSAwIDAgMCAuMzMgMS44MmwuMDYuMDZhMiAyIDAgMSAxLTIuODMtMi44M2wtLjA2LS4wNmExLjY1IDEuNjUgMCAwIDAtMS4yLS4zM2ExLjY1IDEuNjUgMCAwIDAtMSAxLjUxVjIxYTIgMiAwIDAgMS00IDB2LS4wOUExLjY1IDEuNjUgMCAwIDAgOSAxOS40YTEuNjUgMS42NSAwIDAgMC0xLjgyLjMzbC0uMDYuMDZhMiAyIDAgMSAxLTIuODMtMi44M2wuMDYtLjA2YTEuNjUgMS42NSAwIDAgMCAuMzMtMS44MmExLjY1IDEuNjUgMCAwIDAtMS41MS0xSDNhMiAyIDAgMCAxIDAtNGguMDlBMS42NSAxLjY1IDAgMCAwIDQuNiA5YTEuNjUgMS42NSAwIDAgMC0uMzMtMS44MmwtLjA2LS4wNmEyIDIgMCAxIDEgMi44My0yLjgzbC4wNi4wNmExLjY1IDEuNjUgMCAwIDAgMS44Mi4zM0g5YTEuNjUgMS42NSAwIDAgMCAxLTEuNTFWM2EyIDIgMCAwIDEgNCAwdi4wOWExLjY1IDEuNjUgMCAwIDAgMSAxLjUxIDEuNjUgMS42NSAwIDAgMCAxLjgyLS4zM2wuMDYtLjA2YTIgMiAwIDEgMSAyLjgzIDIuODNsLS4wNi4wNmExLjY1IDEuNjUgMCAwIDAtLjMzIDEuODJWOWExLjY1IDEuNjUgMCAwIDAgMS41MSAxaC4wOWEyIDIgMCAwIDEgMCA0aC0uMDlhMS42NSAxLjY1IDAgMCAwLTEuNTEgMXoiPjwvcGF0aD48L3N2Zz4="
ICON_INFO = "PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNCIgaGVpZ2h0PSIyNCIgdmlld0JveD0iMCAwIDI0IDI0IiBmaWxsPSJub25lIiBzdHJva2U9ImN1cnJlbnRDb2xvciIgc3Ryb2tlLXdpZHRoPSIyIiBzdHJva2UtbGluZWNhcD0icm91bmQiIHN0cm9rZS1saW5lam9pbj0icm91bmQiPjxjaXJjbGUgY3g9IjEyIiBjeT0iMTIiIHI9IjEwIj48L2NpcmNsZT48bGluZSB4MT0iMTIiIHkxPSIxNiIgeDI9IjEyIiB5Mj0iMTIiPjwvbGluZT48bGluZSB4MT0iMTIiIHkxPSI4IiB4Mj0iMTIuMDEiIHkyPSI4Ij48L2xpbmU+PC9zdmc="

def create_colored_icon(base64_svg, color, size=24):
    try:
        svg_data = base64.b64decode(base64_svg)
        svg_str = svg_data.decode('utf-8')
        colored_svg_str = svg_str.replace('currentColor', color.name())
        qt_svg_data = QByteArray(colored_svg_str.encode('utf-8'))
        renderer = QSvgRenderer(qt_svg_data)
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        renderer.render(painter)
        painter.end()
        return QIcon(pixmap)
    except Exception as e:
        print(f"Error loading SVG icon: {e}")
        return QIcon()

class HoverButton(QPushButton):
    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

class V2ModCard(QFrame):
    clicked = pyqtSignal()
    edit_requested = pyqtSignal()
    url_requested = pyqtSignal(str)
    update_requested = pyqtSignal()
    delete_requested = pyqtSignal()

    def __init__(self, mod_info, is_active=False, is_api=False, parent=None):
        super().__init__(parent)
        self.mod_manager = parent
        self.mod_info = mod_info
        self.is_active = is_active
        self.is_api = is_api
        self.is_hovered = False

        self.setFixedSize(280, 220)
        self.setMouseTracking(True)
        self.setObjectName("ModCard")

        # Outer Layout
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(8, 8, 8, 8)
        self.layout.setSpacing(5)

        # Image Container
        self.img_label = QLabel()
        self.img_label.setFixedSize(264, 130)
        self.img_label.setStyleSheet("background-color: #17181f; border-radius: 8px;")
        self.img_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        icon_path = self.mod_info.get("icon")
        if icon_path and os.path.exists(icon_path):
            pixmap = QPixmap(icon_path)
            self.img_label.setPixmap(pixmap.scaled(264, 130, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation))
        else:
            if self.is_api:
                self.img_label.setText("🔗 API Mod")
                self.img_label.setStyleSheet("background-color: #27272a; border-radius: 8px; font-weight: bold; color: #ffffff;")
            elif self.mod_info.get("creator") == "System Default":
                # Draw prohibited icon
                none_pixmap = create_colored_icon(ICON_NONE, QColor("#e2e8f0"), 48)
                self.img_label.setPixmap(none_pixmap.pixmap(48, 48))
            else:
                self.img_label.setText(self.mod_manager.translator.translate("text_no_icon") if self.mod_manager else "No Icon")
                self.img_label.setStyleSheet("background-color: #1a1b23; border-radius: 8px; color: #64748b; font-size: 10pt;")

        self.layout.addWidget(self.img_label)

        # Text labels
        display_name = self.mod_info.get("display_name") or self.mod_info.get("name", "Unknown Name")
        self.title_label = QLabel(display_name)
        self.title_label.setStyleSheet("font-size: 11pt; font-weight: bold; color: #f8fafc;")
        
        creator = self.mod_info.get("creator", "Unknown Creator")
        creator_text = f"by {creator}" if creator != "System Default" else "Deactivated State"
        self.creator_label = QLabel(creator_text)
        self.creator_label.setStyleSheet("font-size: 9pt; color: #94a3b8;")

        self.layout.addWidget(self.title_label)
        self.layout.addWidget(self.creator_label)
        self.layout.addStretch()

        # Sliding Action Overlay (Glassmorphism overlay on hover)
        # Skip overlay for System Default "None" card
        if creator != "System Default":
            self.overlay = QFrame(self)
            self.overlay.setGeometry(8, 146, 264, 66)
            self.overlay.setStyleSheet("""
                QFrame {
                    background-color: rgba(15, 16, 21, 0.95);
                    border: 1px solid rgba(255, 255, 255, 0.08);
                    border-radius: 8px;
                }
                QPushButton {
                    background-color: transparent;
                    border: none;
                    border-radius: 16px;
                }
                QPushButton:hover {
                    background-color: rgba(255, 255, 255, 0.1);
                }
            """)
            overlay_layout = QHBoxLayout(self.overlay)
            overlay_layout.setContentsMargins(10, 5, 10, 5)
            overlay_layout.setSpacing(10)

            # SVG action buttons
            self.edit_btn = HoverButton()
            self.edit_btn.setToolTip("Edit Info")
            self.edit_btn.setFixedSize(32, 32)
            self.edit_btn.setIcon(create_colored_icon(ICON_EDIT, QColor("#94a3b8"), 18))
            self.edit_btn.clicked.connect(self.edit_requested.emit)

            self.url_btn = HoverButton()
            self.url_btn.setToolTip("Open Mod Webpage")
            self.url_btn.setFixedSize(32, 32)
            self.url_btn.setIcon(create_colored_icon(ICON_URL, QColor("#94a3b8"), 18))
            self.url_btn.clicked.connect(lambda: self.url_requested.emit(self.mod_info.get("url", "")))
            if not self.mod_info.get("url"):
                self.url_btn.setEnabled(False)

            self.update_btn = HoverButton()
            self.update_btn.setToolTip("Check Update")
            self.update_btn.setFixedSize(32, 32)
            self.update_btn.setEnabled(self.is_api or bool(self.mod_info.get("profile_url")))
            self.update_btn.setIcon(create_colored_icon(ICON_UPDATE, QColor("#94a3b8"), 18))
            self.update_btn.clicked.connect(self.update_requested.emit)

            self.delete_btn = HoverButton()
            self.delete_btn.setToolTip("Delete Mod")
            self.delete_btn.setFixedSize(32, 32)
            self.delete_btn.setIcon(create_colored_icon(ICON_REMOVE, QColor("#ef4444"), 18))
            self.delete_btn.clicked.connect(self.delete_requested.emit)

            for btn in [self.edit_btn, self.url_btn, self.update_btn, self.delete_btn]:
                overlay_layout.addWidget(btn)

            self.overlay.hide()
        else:
            self.overlay = None

    def set_active(self, is_active):
        self.is_active = is_active
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position().toPoint()
            if not self.overlay or not self.overlay.geometry().contains(pos) or not self.overlay.isVisible():
                self.clicked.emit()
        super().mousePressEvent(event)

    def enterEvent(self, event):
        self.is_hovered = True
        if self.overlay:
            self.overlay.show()
            self.anim = QPropertyAnimation(self.overlay, b"pos")
            self.anim.setDuration(150)
            self.anim.setStartValue(QPoint(8, 220))
            self.anim.setEndValue(QPoint(8, 146))
            self.anim.start()
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.is_hovered = False
        if self.overlay:
            self.overlay.hide()
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 12, 12)
        
        accent_color = "#cbd5e1"
        
        if self.is_active:
            # Active glowing box border (Monochrome Black-Gray)
            pen = QPen(QColor(accent_color), 3)
            painter.setPen(pen)
            painter.drawPath(path)
        else:
            bg_color = QColor("#22242d") if self.is_hovered else QColor("#16171d")
            painter.fillPath(path, QBrush(bg_color))
            
            border_color = QColor("#4b5563") if self.is_hovered else QColor("#2d3748")
            pen = QPen(border_color, 1.5)
            painter.setPen(pen)
            painter.drawPath(path)
