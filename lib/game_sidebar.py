import os
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel, QPushButton
from PyQt6.QtCore import Qt, QSize, pyqtSignal
from PyQt6.QtGui import QIcon, QPixmap, QPainter, QPainterPath

class CollapsibleGameSidebar(QWidget):
    game_changed = pyqtSignal(str)  # Emits game name on selection

    def __init__(self, game_data, initial_game, app_icon_path, games_icons_dir, parent=None):
        super().__init__(parent)
        self.game_data = game_data
        self.setFixedWidth(70)
        self.setObjectName("GameSidebar")

        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(10, 20, 10, 20)
        self.layout.setSpacing(15)
        self.layout.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)

        # Style Definitions - Statically rounded squares (border-radius: 12px)
        self.style_btn = """
            QPushButton {
                background-color: #15161d;
                border: 2px solid #2d3748;
                border-radius: 12px;
                outline: none;
            }
            QPushButton:hover {
                border-color: #cbd5e1;
            }
            QPushButton:checked {
                background-color: #27272a;
                border-color: #cbd5e1;
                border-radius: 12px;
            }
        """

        # App Icon Logo - Sharp using QIcon.pixmap
        self.logo_label = QLabel()
        self.logo_label.setFixedSize(40, 40)
        self.logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if app_icon_path and os.path.exists(app_icon_path):
            icon = QIcon(app_icon_path)
            pixmap = icon.pixmap(40, 40)
            self.logo_label.setPixmap(pixmap)
        else:
            self.logo_label.setText("M")
            self.logo_label.setStyleSheet("font-size: 20pt; font-weight: 900; color: #cbd5e1;")
        self.layout.addWidget(self.logo_label)

        # Game Buttons
        self.game_buttons = {}
        for name, data in self.game_data.items():
            short = data["short_name"]
            
            btn = QPushButton()
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setCheckable(True)
            btn.setFixedSize(50, 50)
            btn.setProperty("name", name)
            btn.setStyleSheet(self.style_btn)
            
            # Find game icon
            icon_path = None
            if games_icons_dir and os.path.exists(games_icons_dir):
                for ext in ['.png', '.jpg', '.jpeg']:
                    p = os.path.join(games_icons_dir, f"{short}{ext}")
                    if os.path.exists(p):
                        icon_path = p
                        break
            
            if icon_path:
                # Crop and round the icon to match the 12px rounded square button
                rounded_icon = self.get_rounded_icon(icon_path, size=44, radius=10)
                btn.setIcon(rounded_icon)
                btn.setIconSize(QSize(44, 44))
            else:
                btn.setText(short)
                btn.setStyleSheet(self.style_btn + " QPushButton { color: #94a3b8; font-weight: bold; font-size: 11pt; }")
                
            btn.clicked.connect(self.on_game_btn_clicked)
            self.layout.addWidget(btn)
            self.game_buttons[name] = btn

        # Select initial game
        if initial_game in self.game_buttons:
            self.game_buttons[initial_game].setChecked(True)
            self.active_game = initial_game
        else:
            self.active_game = list(self.game_buttons.keys())[0] if self.game_buttons else ""
            if self.active_game:
                self.game_buttons[self.active_game].setChecked(True)

    def get_rounded_icon(self, icon_path, size=44, radius=10):
        try:
            pixmap = QPixmap(icon_path)
            if pixmap.isNull():
                return QIcon()
            
            # Scale to fit icon size
            scaled = pixmap.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
            
            # Target transparent pixmap
            target = QPixmap(size, size)
            target.fill(Qt.GlobalColor.transparent)
            
            painter = QPainter(target)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            
            # Round clip path
            path = QPainterPath()
            path.addRoundedRect(0, 0, size, size, radius, radius)
            painter.setClipPath(path)
            
            # Draw
            x = (size - scaled.width()) // 2
            y = (size - scaled.height()) // 2
            painter.drawPixmap(x, y, scaled)
            painter.end()
            
            return QIcon(target)
        except Exception as e:
            print(f"Error rounding icon {icon_path}: {e}")
            return QIcon(icon_path)

    def on_game_btn_clicked(self):
        sender = self.sender()
        for name, btn in self.game_buttons.items():
            if btn != sender:
                btn.setChecked(False)
        self.active_game = sender.property("name")
        self.game_changed.emit(self.active_game)
