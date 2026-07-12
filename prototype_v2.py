import os
import sys
import base64
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QStackedWidget, QLineEdit, QListWidget,
    QListWidgetItem, QFrame, QGraphicsDropShadowEffect, QComboBox,
    QCheckBox, QProgressBar, QMessageBox
)
from PyQt6.QtCore import Qt, QSize, QPropertyAnimation, QEasingCurve, QPoint, QTimer, pyqtSignal, QRectF
from PyQt6.QtGui import QColor, QIcon, QPixmap, QPainter, QBrush, QPainterPath, QPen, QFont

class HoverButton(QPushButton):
    def __init__(self, text="", icon_path="", parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        if icon_path and os.path.exists(icon_path):
            self.setIcon(QIcon(icon_path))
            self.setIconSize(QSize(24, 24))

class CollapsibleGameSidebar(QWidget):
    game_changed = pyqtSignal(str)  # Emits game name on selection

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(70)
        self.is_expanded = False
        self.setObjectName("GameSidebar")

        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(10, 20, 10, 20)
        self.layout.setSpacing(15)
        self.layout.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)

        # Title/Logo
        self.logo_label = QLabel("M")
        self.logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.logo_label.setStyleSheet("font-size: 20pt; font-weight: 900; color: #3b82f6; margin-bottom: 20px;")
        self.layout.addWidget(self.logo_label)

        # Game Buttons
        self.game_buttons = {}
        games = [
            ("Genshin Impact", "GI", "#3b82f6"),
            ("Wuthering Waves", "WW", "#a855f7")
        ]

        for name, short, color in games:
            btn = HoverButton(short)
            btn.setCheckable(True)
            btn.setFixedSize(50, 50)
            btn.setProperty("color", color)
            btn.setProperty("short", short)
            btn.setProperty("name", name)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: #15161d;
                    color: #94a3b8;
                    border: 2px solid #1e293b;
                    border-radius: 25px;
                    font-weight: bold;
                    font-size: 11pt;
                }}
                QPushButton:hover {{
                    border-color: {color};
                    color: #ffffff;
                }}
                QPushButton:checked {{
                    background-color: {color};
                    border-color: {color};
                    color: #ffffff;
                    border-radius: 15px;
                }}
            """)
            btn.clicked.connect(self.on_game_btn_clicked)
            self.layout.addWidget(btn)
            self.game_buttons[name] = btn

        # Select first game by default
        self.game_buttons["Wuthering Waves"].setChecked(True)
        self.active_game = "Wuthering Waves"

        # Width Animation
        self.animation = QPropertyAnimation(self, b"minimumWidth")
        self.animation.setDuration(200)
        self.animation.setEasingCurve(QEasingCurve.Type.InOutQuad)

        self.animation_max = QPropertyAnimation(self, b"maximumWidth")
        self.animation_max.setDuration(200)
        self.animation_max.setEasingCurve(QEasingCurve.Type.InOutQuad)

    def enterEvent(self, event):
        self.is_expanded = True
        self.animation.stop()
        self.animation_max.stop()
        self.animation.setStartValue(self.width())
        self.animation.setEndValue(220)
        self.animation_max.setStartValue(self.width())
        self.animation_max.setEndValue(220)
        self.animation.start()
        self.animation_max.start()
        
        # Expand buttons text
        for name, btn in self.game_buttons.items():
            btn.setText(f"  {name}")
            btn.setFixedSize(200, 50)
            btn.setStyleSheet(btn.styleSheet().replace("border-radius: 25px;", "border-radius: 12px;").replace("border-radius: 15px;", "border-radius: 12px;"))
            btn.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.logo_label.setText("MIMM V2")

    def leaveEvent(self, event):
        self.is_expanded = False
        self.animation.stop()
        self.animation_max.stop()
        self.animation.setStartValue(self.width())
        self.animation.setEndValue(70)
        self.animation_max.setStartValue(self.width())
        self.animation_max.setEndValue(70)
        self.animation.start()
        self.animation_max.start()
        
        # Shrink buttons text back to initials
        for name, btn in self.game_buttons.items():
            btn.setText(btn.property("short"))
            btn.setFixedSize(50, 50)
            btn.setStyleSheet(btn.styleSheet().replace("border-radius: 12px;", "border-radius: 25px;"))
            btn.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.logo_label.setText("M")

    def on_game_btn_clicked(self):
        sender = self.sender()
        for name, btn in self.game_buttons.items():
            if btn != sender:
                btn.setChecked(False)
        self.active_game = sender.property("name")
        self.game_changed.emit(self.active_game)


class V2ModCard(QFrame):
    clicked = pyqtSignal()
    edit_clicked = pyqtSignal()
    url_clicked = pyqtSignal()
    update_clicked = pyqtSignal()
    delete_clicked = pyqtSignal()

    def __init__(self, title, creator, thumbnail_color, is_active=False, is_api=False, parent=None):
        super().__init__(parent)
        self.title = title
        self.creator = creator
        self.thumbnail_color = QColor(thumbnail_color)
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
        self.img_label.setStyleSheet(f"background-color: {thumbnail_color}; border-radius: 8px;")
        
        # Optional Icon overlay for API/GameBanana
        if self.is_api:
            self.img_label.setText("🔗 API Mod")
            self.img_label.setStyleSheet(f"background-color: {thumbnail_color}; border-radius: 8px; font-weight: bold; color: #ffffff;")
            self.img_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            
        self.layout.addWidget(self.img_label)

        # Text labels
        self.title_label = QLabel(self.title)
        self.title_label.setStyleSheet("font-size: 11pt; font-weight: bold; color: #f8fafc;")
        self.creator_label = QLabel(f"by {self.creator}")
        self.creator_label.setStyleSheet("font-size: 9pt; color: #94a3b8;")

        self.layout.addWidget(self.title_label)
        self.layout.addWidget(self.creator_label)
        self.layout.addStretch()

        # Sliding Action Overlay (Glassmorphism overlay on hover)
        self.overlay = QFrame(self)
        self.overlay.setGeometry(8, 146, 264, 66)
        self.overlay.setStyleSheet("""
            QFrame {
                background-color: rgba(15, 16, 21, 0.9);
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

        # Action Buttons inside Overlay
        self.edit_btn = HoverButton("📝")
        self.edit_btn.setToolTip("Edit Info")
        self.edit_btn.setFixedSize(32, 32)
        self.edit_btn.clicked.connect(self.edit_clicked.emit)

        self.url_btn = HoverButton("🌐")
        self.url_btn.setToolTip("Open Mod Webpage")
        self.url_btn.setFixedSize(32, 32)
        self.url_btn.clicked.connect(self.url_clicked.emit)

        self.update_btn = HoverButton("🔄")
        self.update_btn.setToolTip("Check Update")
        self.update_btn.setFixedSize(32, 32)
        self.update_btn.setEnabled(self.is_api)
        self.update_btn.clicked.connect(self.update_clicked.emit)

        self.delete_btn = HoverButton("🗑️")
        self.delete_btn.setToolTip("Delete Mod")
        self.delete_btn.setFixedSize(32, 32)
        self.delete_btn.clicked.connect(self.delete_clicked.emit)

        for btn in [self.edit_btn, self.url_btn, self.update_btn, self.delete_btn]:
            overlay_layout.addWidget(btn)

        self.overlay.hide()

    def set_active(self, is_active):
        self.is_active = is_active
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            # If they didn't click inside the overlay buttons, toggle selection
            pos = event.position().toPoint()
            if not self.overlay.geometry().contains(pos) or not self.overlay.isVisible():
                self.clicked.emit()
        super().mousePressEvent(event)

    def enterEvent(self, event):
        self.is_hovered = True
        self.overlay.show()
        # Slide animation for overlay
        self.anim = QPropertyAnimation(self.overlay, b"pos")
        self.anim.setDuration(150)
        self.anim.setStartValue(QPoint(8, 220))
        self.anim.setEndValue(QPoint(8, 146))
        self.anim.start()
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.is_hovered = False
        self.overlay.hide()
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        # Border box path
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 12, 12)
        
        # Dynamic active border color matching game selection
        accent_color = "#3b82f6" if self.window().active_game == "Genshin Impact" else "#a855f7"
        
        if self.is_active:
            # Active glowing box border
            pen = QPen(QColor(accent_color), 3)
            painter.setPen(pen)
            painter.drawPath(path)
            
            # Glowing backdrop aura
            painter.fillPath(path, QBrush(QColor(accent_color).lighter(120)))
        else:
            # Regular box background and border
            bg_color = QColor("#1e1e24") if self.is_hovered else QColor("#15161d")
            painter.fillPath(path, QBrush(bg_color))
            
            border_color = QColor(accent_color).darker(150) if self.is_hovered else QColor("#2d3748")
            pen = QPen(border_color, 1.5)
            painter.setPen(pen)
            painter.drawPath(path)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.active_game = "Wuthering Waves"
        self.setWindowTitle("MIMM V2 - Unified Launcher & Mod Manager")
        self.setGeometry(100, 100, 1380, 780)
        
        # Setup Core QSS Theme
        self.setStyleSheet("""
            QMainWindow {
                background-color: #0a0b0d;
            }
            QWidget {
                color: #f8fafc;
                font-family: 'Segoe UI', 'Outfit', sans-serif;
            }
            QFrame#SidebarMenu {
                background-color: #0f1015;
                border-right: 1px solid #1e293b;
            }
            QLineEdit {
                background-color: #15161d;
                border: 1px solid #2d3748;
                border-radius: 8px;
                padding: 6px 12px;
                color: #ffffff;
            }
            QLineEdit:focus {
                border-color: #3b82f6;
            }
            QListWidget {
                background-color: transparent;
                border: none;
                outline: none;
            }
            QListWidget::item {
                background-color: #15161d;
                border: 1px solid #2d3748;
                border-radius: 8px;
                padding: 10px;
                margin-bottom: 8px;
            }
            QListWidget::item:hover {
                background-color: #1e1e24;
                border-color: #4a5568;
            }
            QListWidget::item:selected {
                background-color: #3b82f6;
                color: #ffffff;
                border-color: #3b82f6;
            }
            QComboBox {
                background-color: #15161d;
                border: 1px solid #2d3748;
                border-radius: 8px;
                padding: 6px;
                color: #ffffff;
            }
        """)

        # Main Layout container
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        main_layout = QHBoxLayout(main_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # 1. Collapsible Game Selection Sidebar
        self.game_sidebar = CollapsibleGameSidebar(self)
        self.game_sidebar.game_changed.connect(self.on_game_changed)
        main_layout.addWidget(self.game_sidebar)

        # 2. Game-Specific Navigation Menu Sidebar
        self.nav_sidebar = QFrame()
        self.nav_sidebar.setObjectName("SidebarMenu")
        self.nav_sidebar.setFixedWidth(220)
        nav_layout = QVBoxLayout(self.nav_sidebar)
        nav_layout.setContentsMargins(15, 20, 15, 20)
        nav_layout.setSpacing(10)

        # Game Title Header
        self.game_title = QLabel("Wuthering Waves")
        self.game_title.setStyleSheet("font-size: 14pt; font-weight: bold; color: #ffffff; margin-bottom: 15px;")
        nav_layout.addWidget(self.game_title)

        # Nav Buttons
        self.nav_buttons = {}
        menus = [
            ("📁 Mod Manager", "manager"),
            ("🌐 Mod Browser", "browser"),
            ("⚙️ Settings", "settings"),
            ("ℹ️ Info", "info")
        ]

        for label, view_id in menus:
            btn = HoverButton(label)
            btn.setCheckable(True)
            btn.setFixedHeight(40)
            btn.setStyleSheet("""
                QPushButton {
                    background-color: transparent;
                    color: #94a3b8;
                    border: none;
                    border-radius: 6px;
                    text-align: left;
                    padding-left: 10px;
                    font-size: 10.5pt;
                }
                QPushButton:hover {
                    background-color: rgba(255, 255, 255, 0.05);
                    color: #ffffff;
                }
                QPushButton:checked {
                    background-color: rgba(59, 130, 246, 0.15);
                    color: #3b82f6;
                    font-weight: bold;
                }
            """)
            btn.clicked.connect(self.on_nav_clicked)
            nav_layout.addWidget(btn)
            self.nav_buttons[view_id] = btn

        self.nav_buttons["manager"].setChecked(True)

        nav_layout.addStretch()

        # Launch Game Button
        self.launch_btn = HoverButton("🚀 LAUNCH GAME")
        self.launch_btn.setFixedHeight(50)
        self.launch_btn.setStyleSheet("""
            QPushButton {
                background-color: #22c55e;
                color: #ffffff;
                border-radius: 8px;
                font-weight: bold;
                font-size: 11pt;
            }
            QPushButton:hover {
                background-color: #16a34a;
            }
            QPushButton:pressed {
                background-color: #15803d;
            }
        """)
        self.launch_btn.clicked.connect(self.launch_game)
        nav_layout.addWidget(self.launch_btn)

        main_layout.addWidget(self.nav_sidebar)

        # 3. Main Workspace Stacked Layout
        self.workspace = QStackedWidget()
        main_layout.addWidget(self.workspace)

        # Initialize views
        self.setup_manager_view()
        self.setup_browser_view()
        self.setup_settings_view()
        self.setup_info_view()

        self.workspace.setCurrentIndex(0)
        
        # Apply WW active highlight color initially
        self.update_accent_color("#a855f7")

    def update_accent_color(self, color_hex):
        self.nav_buttons["manager"].setStyleSheet(self.nav_buttons["manager"].styleSheet().replace("#3b82f6", color_hex).replace("rgba(59, 130, 246, 0.15)", f"rgba({QColor(color_hex).red()}, {QColor(color_hex).green()}, {QColor(color_hex).blue()}, 0.15)"))
        self.nav_buttons["browser"].setStyleSheet(self.nav_buttons["browser"].styleSheet().replace("#3b82f6", color_hex).replace("rgba(59, 130, 246, 0.15)", f"rgba({QColor(color_hex).red()}, {QColor(color_hex).green()}, {QColor(color_hex).blue()}, 0.15)"))
        self.nav_buttons["settings"].setStyleSheet(self.nav_buttons["settings"].styleSheet().replace("#3b82f6", color_hex).replace("rgba(59, 130, 246, 0.15)", f"rgba({QColor(color_hex).red()}, {QColor(color_hex).green()}, {QColor(color_hex).blue()}, 0.15)"))
        self.nav_buttons["info"].setStyleSheet(self.nav_buttons["info"].styleSheet().replace("#3b82f6", color_hex).replace("rgba(59, 130, 246, 0.15)", f"rgba({QColor(color_hex).red()}, {QColor(color_hex).green()}, {QColor(color_hex).blue()}, 0.15)"))
        
    def on_game_changed(self, game_name):
        self.active_game = game_name
        self.game_title.setText(game_name)
        accent = "#3b82f6" if game_name == "Genshin Impact" else "#a855f7"
        self.update_accent_color(accent)
        
        # Refresh Manager Profiles
        self.refresh_profiles()
        
        # Trigger UI update repaint
        self.update()

    def on_nav_clicked(self):
        sender = self.sender()
        for view_id, btn in self.nav_buttons.items():
            if btn != sender:
                btn.setChecked(False)
            else:
                target_idx = list(self.nav_buttons.keys()).index(view_id)
                self.workspace.setCurrentIndex(target_idx)

    def launch_game(self):
        QMessageBox.information(self, "XXMI Launcher Trigger", f"Simulating launch: opening XXMI Launcher.exe for {self.active_game}...")

    # --- VIEW SETUP METHODS ---
    
    def setup_manager_view(self):
        widget = QWidget()
        layout = QHBoxLayout(widget)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(20)

        # Left Panel (Profiles)
        left_panel = QFrame()
        left_panel.setFixedWidth(280)
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(15)

        self.profile_search = QLineEdit()
        self.profile_search.setPlaceholderText("🔎 Search character profiles...")
        self.profile_search.textChanged.connect(self.filter_profiles)
        left_layout.addWidget(self.profile_search)

        self.profile_list = QListWidget()
        self.profile_list.currentItemChanged.connect(self.on_profile_selection_changed)
        left_layout.addWidget(self.profile_list)
        
        # Actions for profiles
        actions_layout = QHBoxLayout()
        add_prof_btn = HoverButton("➕ Add")
        add_prof_btn.clicked.connect(self.add_profile_dialog)
        edit_prof_btn = HoverButton("✏️ Edit")
        del_prof_btn = HoverButton("❌ Delete")
        actions_layout.addWidget(add_prof_btn)
        actions_layout.addWidget(edit_prof_btn)
        actions_layout.addWidget(del_prof_btn)
        left_layout.addLayout(actions_layout)

        layout.addWidget(left_panel)

        # Right Panel (Mods Grid)
        right_panel = QFrame()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(15)

        # Top Bar inside right panel
        right_top = QHBoxLayout()
        self.active_profile_label = QLabel("No Character Selected")
        self.active_profile_label.setStyleSheet("font-size: 14pt; font-weight: bold; color: #ffffff;")
        right_top.addWidget(self.active_profile_label)
        
        right_top.addStretch()
        
        find_more_btn = HoverButton("🔗 Browse Mods on GameBanana")
        find_more_btn.setStyleSheet("""
            QPushButton {
                background-color: rgba(255, 255, 255, 0.05);
                border: 1px solid #2d3748;
                border-radius: 6px;
                padding: 6px 12px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: rgba(255, 255, 255, 0.1);
            }
        """)
        find_more_btn.clicked.connect(self.go_to_browser_for_character)
        right_top.addWidget(find_more_btn)

        right_layout.addLayout(right_top)

        # Mods Grid Container
        self.mods_scroll = QFrame()
        self.mods_scroll.setStyleSheet("background-color: #0b0c10; border-radius: 12px; border: 1px solid #1e293b;")
        self.mods_grid_layout = QHBoxLayout(self.mods_scroll)
        self.mods_grid_layout.setContentsMargins(15, 15, 15, 15)
        self.mods_grid_layout.setSpacing(15)
        self.mods_grid_layout.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        
        right_layout.addWidget(self.mods_scroll)

        layout.addWidget(right_panel)
        self.workspace.addWidget(widget)
        
        # Initial populate
        self.refresh_profiles()

    def go_to_browser_for_character(self):
        current = self.profile_list.currentItem()
        if current:
            name = current.text()
            self.browser_char_filter.setCurrentText(name)
        self.nav_buttons["browser"].setChecked(True)
        self.workspace.setCurrentIndex(1)

    def add_profile_dialog(self):
        QMessageBox.information(self, "Add Profile", "Simulating 'Add Character Profile' flow. In the real app, this creates a new 3DMigoto folder mapping.")

    def refresh_profiles(self):
        self.profile_list.clear()
        
        # Load mock profiles
        if self.active_game == "Wuthering Waves":
            profiles = ["Yangyang", "Yinlin", "Chisa", "Jinhsi", "Rover", "Mortefi"]
        else:
            profiles = ["Amber", "Ayaka", "Raiden Shogun", "Ganyu", "Hu Tao", "Keqing"]
            
        for name in profiles:
            item = QListWidgetItem(name)
            self.profile_list.addItem(item)
            
        self.profile_list.setCurrentRow(0)

    def filter_profiles(self):
        query = self.profile_search.text().lower()
        for i in range(self.profile_list.count()):
            item = self.profile_list.item(i)
            item.setHidden(query not in item.text().lower())

    def on_profile_selection_changed(self, current, previous):
        if not current:
            self.active_profile_label.setText("No Character Selected")
            return
            
        profile_name = current.text()
        self.active_profile_label.setText(f"Active Mods for: {profile_name}")
        
        # Recreate mock mod grid cards
        # Clear layout
        while self.mods_grid_layout.count() > 0:
            child = self.mods_grid_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
                
        # Generate mock mod list
        mods = [
            ("None (Deactivated)", "System Default", "#1e293b", False),
            (f"{profile_name} Custom Outfit V1", "ModderPro", "#047857", True),
            (f"{profile_name} Fantasy recolor", "ArtistGuy", "#7c3aed", False)
        ]
        
        for name, creator, color, is_active in mods:
            card = V2ModCard(name, creator, color, is_active, is_api=(creator == "GameBanana"))
            card.clicked.connect(lambda c=card: self.on_mod_card_clicked(c))
            self.mods_grid_layout.addWidget(card)

    def on_mod_card_clicked(self, clicked_card):
        # Deselect others
        for i in range(self.mods_grid_layout.count()):
            widget = self.mods_grid_layout.itemAt(i).widget()
            if isinstance(widget, V2ModCard):
                widget.set_active(widget == clicked_card)

    def setup_browser_view(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(20)

        # Filters Bar at Top
        filters_bar = QFrame()
        filters_bar.setStyleSheet("background-color: #101115; border-radius: 8px; padding: 8px; border: 1px solid #1e293b;")
        filters_layout = QHBoxLayout(filters_bar)
        filters_layout.setContentsMargins(10, 10, 10, 10)
        filters_layout.setSpacing(15)

        # Search
        self.browser_search = QLineEdit()
        self.browser_search.setPlaceholderText("🔍 Search GameBanana mods...")
        filters_layout.addWidget(self.browser_search)

        # Character/Profile filter
        self.browser_char_filter = QComboBox()
        self.browser_char_filter.addItem("All Characters")
        self.browser_char_filter.addItem("Yangyang")
        self.browser_char_filter.addItem("Yinlin")
        self.browser_char_filter.addItem("Chisa")
        self.browser_char_filter.addItem("Jinhsi")
        filters_layout.addWidget(self.browser_char_filter)

        # Sorting
        self.browser_sort = QComboBox()
        self.browser_sort.addItem("Most Liked")
        self.browser_sort.addItem("Most Downloaded")
        self.browser_sort.addItem("Newest")
        filters_layout.addWidget(self.browser_sort)

        # NSFW Toggle
        nsfw_checkbox = QCheckBox("Show NSFW")
        nsfw_checkbox.setCursor(Qt.CursorShape.PointingHandCursor)
        filters_layout.addWidget(nsfw_checkbox)

        layout.addWidget(filters_bar)

        # Browser Results Grid
        results_panel = QFrame()
        results_panel.setStyleSheet("background-color: #0b0c10; border-radius: 12px; border: 1px solid #1e293b;")
        self.browser_grid = QHBoxLayout(results_panel)
        self.browser_grid.setContentsMargins(15, 15, 15, 15)
        self.browser_grid.setSpacing(15)
        self.browser_grid.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)

        # Add some mock GameBanana download cards
        mock_api_mods = [
            ("Cyberpunk Yinlin Suit", "GamerX", "#b91c1c"),
            ("Swimsuit Yangyang Mod", "ModFan", "#0369a1"),
            ("Chisa Goth Dress Redesign", "Vampy", "#4d7c0f")
        ]

        for title, author, color in mock_api_mods:
            card = V2ModCard(title, f"GameBanana ({author})", color, is_active=False, is_api=True)
            
            # Setup interactive simulation of downloads
            card.clicked.connect(lambda t=title, a=author, c=color: self.simulate_mod_download(t, a, c))
            self.browser_grid.addWidget(card)

        layout.addWidget(results_panel)
        self.workspace.addWidget(widget)

    def simulate_mod_download(self, title, author, color):
        # Trigger dynamic download progress
        dialog = QMessageBox(self)
        dialog.setWindowTitle("Downloading Mod")
        dialog.setText(f"Preparing download for '{title}'...")
        dialog.setStandardButtons(QMessageBox.StandardButton.NoButton)
        
        progress = QProgressBar(dialog)
        progress.setGeometry(10, 40, 260, 25)
        progress.setStyleSheet("""
            QProgressBar { background-color: rgba(255, 255, 255, 0.1); border: none; border-radius: 3px; text-align: center; } 
            QProgressBar::chunk { background-color: #22c55e; border-radius: 3px; }
        """)
        
        dialog.show()
        
        self.dl_val = 0
        def tick():
            self.dl_val += 10
            progress.setValue(self.dl_val)
            if self.dl_val >= 100:
                self.dl_timer.stop()
                dialog.accept()
                QMessageBox.information(self, "Success", f"Mod '{title}' successfully downloaded, extracted silently, and added to your Mod Manager!")
            
        self.dl_timer = QTimer(self)
        self.dl_timer.timeout.connect(tick)
        self.dl_timer.start(100)

    def setup_settings_view(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(20)

        title = QLabel("Settings")
        title.setStyleSheet("font-size: 18pt; font-weight: bold; color: #ffffff;")
        layout.addWidget(title)

        xxmi_lbl = QLabel("XXMI Launcher Executable Path:")
        xxmi_lbl.setStyleSheet("font-size: 11pt; font-weight: bold;")
        layout.addWidget(xxmi_lbl)

        xxmi_input = QLineEdit("D:/Modding/XXMI Launcher/XXMI Launcher.exe")
        layout.addWidget(xxmi_input)

        lang_lbl = QLabel("Language:")
        layout.addWidget(lang_lbl)
        lang_combo = QComboBox()
        lang_combo.addItem("English")
        lang_combo.addItem("Tiếng Việt (Vietnamese)")
        lang_combo.addItem("Español (Spanish)")
        layout.addWidget(lang_combo)

        min_checkbox = QCheckBox("Start Minimized in System Tray")
        layout.addWidget(min_checkbox)

        save_btn = HoverButton("💾 Save Configuration")
        save_btn.setFixedHeight(40)
        save_btn.setFixedWidth(200)
        save_btn.setStyleSheet("""
            QPushButton { background-color: #3b82f6; border-radius: 6px; font-weight: bold; }
            QPushButton:hover { background-color: #2563eb; }
        """)
        layout.addWidget(save_btn)

        layout.addStretch()
        self.workspace.addWidget(widget)

    def setup_info_view(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.setSpacing(20)

        title = QLabel("Info & About")
        title.setStyleSheet("font-size: 18pt; font-weight: bold; color: #ffffff;")
        layout.addWidget(title)

        desc = QLabel(
            "<b>MIMM (Wuthering Waves / Genshin Impact Mod Manager)</b><br>"
            "Version 2.0.0-Prototype<br><br>"
            "A high-performance mod manager utilizing 3DMigoto, featuring dynamic mod card visual state controls, "
            "automated GameBanana integration, background extraction queueing, and overlay support."
        )
        desc.setStyleSheet("font-size: 11pt; line-height: 1.5; color: #94a3b8;")
        layout.addWidget(desc)

        support_btn = HoverButton("❤️ Support on Patreon")
        support_btn.setFixedHeight(40)
        support_btn.setFixedWidth(200)
        support_btn.setStyleSheet("""
            QPushButton { background-color: #f96854; border-radius: 6px; font-weight: bold; color: #ffffff; }
            QPushButton:hover { background-color: #e85b46; }
        """)
        layout.addWidget(support_btn)

        layout.addStretch()
        self.workspace.addWidget(widget)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
