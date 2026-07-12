import os
import re
import base64
from PyQt6.QtWidgets import QWidget, QLabel, QVBoxLayout, QHBoxLayout, QPushButton, QSpacerItem, QSizePolicy
from PyQt6.QtCore import Qt, QSize, QRectF, QByteArray, pyqtSignal, QTimer, QPointF
from PyQt6.QtGui import QPixmap, QPainter, QBrush, QColor, QPalette, QPainterPath, QPen, QFontMetrics, QIcon
from PyQt6.QtSvg import QSvgRenderer

class MarqueeLabel(QLabel):
    def __init__(self, text, parent=None):
        super().__init__(text, parent)
        self.offset = 0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._scroll)
        self.padding = 30

    def is_overflowing(self):
        return len(self.text()) > 20

    def start_marquee(self):
        if self.is_overflowing():
            self.offset = 0
            self.timer.start(30)

    def stop_marquee(self):
        self.timer.stop()
        self.offset = 0
        self.update()

    def _scroll(self):
        self.offset += 1
        text_width = QFontMetrics(self.font()).horizontalAdvance(self.text())
        if self.offset > text_width + self.padding:
            self.offset = 0
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        if self.is_overflowing() and self.timer.isActive():
            fm = QFontMetrics(self.font())
            text_width = fm.horizontalAdvance(self.text())
            y_pos = (self.height() - fm.height()) / 2 + fm.ascent()

            painter.drawText(QPointF(0 - self.offset, y_pos), self.text())
            if self.offset > 0:
                 painter.drawText(QPointF(0 - self.offset + text_width + self.padding, y_pos), self.text())
        else:
            text_to_draw = self.text()
            alignment = self.alignment() 
            if self.is_overflowing():
                text_to_draw = self.text()[:20] + "..."
                alignment = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
            painter.drawText(self.rect(), alignment, text_to_draw)

    def setText(self, text):
        super().setText(text)
        self.stop_marquee()


class ModCardWidget(QWidget):
    edit_requested = pyqtSignal()
    delete_requested = pyqtSignal()
    url_requested = pyqtSignal(str)
    update_requested = pyqtSignal()

    def __init__(self, mod_info, parent=None):
        super().__init__(parent)
        self.mod_manager = parent
        self.translator = self.mod_manager.translator
        self.mod_info = mod_info
        self.is_active = False
        self.is_hovered = False

        self.setFixedSize(280, 220)
        self.setMouseTracking(True) 

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(8, 8, 8, 8)
        main_layout.setSpacing(5)
        main_layout.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        self.icon_label = QLabel()
        self.icon_label.setFixedSize(215, 120)
        self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.icon_label.setStyleSheet("border: 1px solid #ddd; border-radius: 4px; background-color: rgba(0,0,0,0.05);")
        icon_path = self.mod_info.get("icon")
        if icon_path and os.path.exists(icon_path):
            pixmap = QPixmap(icon_path)
            self.icon_label.setPixmap(pixmap.scaled(220, 120, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        else:
            self.icon_label.setText(self.translator.translate("text_no_icon"))
        main_layout.addWidget(self.icon_label, alignment=Qt.AlignmentFlag.AlignHCenter)

        display_name = self.mod_info.get("display_name") or self.mod_info.get("name", self.translator.translate("text_unknown_name"))
        self.name_label = MarqueeLabel(display_name, self)
        self.name_label.setStyleSheet("font-size: 11pt; font-weight: bold;")
        self.name_label.setWordWrap(False)
        self.name_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        font_metrics = QFontMetrics(self.name_label.font())
        max_width = font_metrics.horizontalAdvance("W" * 15) + 5 
        self.name_label.setMaximumWidth(max_width)

        creator = self.mod_info.get("creator")
        creator_text = f"<i>{self.translator.translate('text_creator_prefix', creator=creator)}</i>" if creator else f"<i>{self.translator.translate('text_unknown_creator')}</i>"
        creator_label = QLabel(creator_text)
        creator_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        creator_label.setWordWrap(True)
        
        name_layout = QHBoxLayout()
        name_layout.addSpacerItem(QSpacerItem(0, 0, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum))
        name_layout.addWidget(self.name_label)
        name_layout.addSpacerItem(QSpacerItem(0, 0, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum))

        main_layout.addLayout(name_layout)
        main_layout.addWidget(creator_label)
        main_layout.addStretch()

        button_layout = QHBoxLayout()
        button_layout.setSpacing(4)
        highlight_color = self.palette().color(QPalette.ColorRole.Highlight)
        btn_size, icon_size = 32, 18
        stylesheet = f"QPushButton {{ background-color: transparent; border-radius: {btn_size//2}px; }} QPushButton:hover {{ background-color: rgba({highlight_color.red()}, {highlight_color.green()}, {highlight_color.blue()}, 40); }} QPushButton:pressed {{ background-color: rgba({highlight_color.red()}, {highlight_color.green()}, {highlight_color.blue()}, 80); }}"

        edit_button = QPushButton()
        edit_button.setIcon(self.mod_manager._create_colored_icon(self.mod_manager.ICON_EDIT, highlight_color))
        edit_button.setToolTip(self.translator.translate("tooltip_edit_mod_info")) 
        edit_button.clicked.connect(self.edit_requested.emit)

        url_button = QPushButton()
        url_button.setIcon(self.mod_manager._create_colored_icon(self.mod_manager.ICON_URL, highlight_color))
        url_button.setToolTip(self.translator.translate("tooltip_open_mod_page")) 
        url_button.clicked.connect(lambda: self.url_requested.emit(self.mod_info.get("url", "")))
        if not self.mod_info.get("url"): url_button.setEnabled(False)

        update_button = QPushButton()
        update_button.setIcon(self.mod_manager._create_colored_icon(self.mod_manager.ICON_UPDATE, highlight_color))
        update_button.setToolTip(self.translator.translate("tooltip_check_for_updates"))
        update_button.clicked.connect(self.update_requested.emit)
        is_api_mod = bool(self.mod_info.get("profile_url"))
        update_button.setEnabled(is_api_mod)

        delete_button = QPushButton()
        delete_button.setIcon(self.mod_manager._create_colored_icon(self.mod_manager.ICON_REMOVE, highlight_color))
        delete_button.setToolTip(self.translator.translate("tooltip_delete_this_mod")) 
        delete_button.clicked.connect(self.delete_requested.emit)
    
        for btn in [edit_button, url_button, update_button, delete_button]:
            btn.setFixedSize(btn_size, btn_size); btn.setIconSize(QSize(icon_size, icon_size)); btn.setStyleSheet(stylesheet); btn.setCursor(Qt.CursorShape.PointingHandCursor)
            button_layout.addWidget(btn)

        main_layout.addLayout(button_layout)

    def set_active(self, active):
        if self.is_active != active:
            self.is_active = active
            self.update_text_color()
            self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.is_hovered and not self.is_active:
            highlight_color = self.palette().color(QPalette.ColorRole.Highlight)
            highlight_color.setAlpha(40)
            brush_to_use = QBrush(highlight_color)
            path = QPainterPath()
            path.addRoundedRect(QRectF(self.rect()), 8, 8)
            painter.fillPath(path, brush_to_use)
        if self.is_active:
            highlight_color = self.palette().color(QPalette.ColorRole.Highlight)
            pen = QPen(highlight_color)
            pen.setWidth(3)
            painter.setPen(pen)
            rect = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
            painter.drawRoundedRect(rect, 8, 8)
    
    def enterEvent(self, event):
        self.is_hovered = True
        self.update()
        self.name_label.start_marquee()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.is_hovered = False
        self.update()
        self.name_label.stop_marquee()
        super().leaveEvent(event)
        
    def update_text_color(self):
        text_widgets = self.findChildren(QLabel)
        if self.is_active:
            highlight_color = self.palette().color(QPalette.ColorRole.Highlight)
            text_color_name = highlight_color.name()
            for widget in text_widgets:
                if not widget.pixmap(): widget.setStyleSheet(f"color: {text_color_name}; background-color: transparent;")
        else:
            for widget in text_widgets:
                if not widget.pixmap():
                    current_style = widget.styleSheet()
                    new_style = re.sub(r'color:\s*#[0-9a-fA-F]+;', '', current_style)
                    widget.setStyleSheet(new_style)


class NoneModCardWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.mod_manager = parent
        self.translator = self.mod_manager.translator 
        self.is_active = False
        self.is_hovered = False

        self.setFixedSize(280, 220)
        self.setMouseTracking(True)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(8, 8, 8, 8); main_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        main_layout.addSpacing(20)

        icon_display_size = 80
        base64_svg = self.mod_manager.ICON_NONE; svg_data = base64.b64decode(base64_svg); svg_str = svg_data.decode('utf-8')
        highlight_color = self.palette().color(QPalette.ColorRole.Highlight); color_to_use = highlight_color.darker(120)
        colored_svg_str = svg_str.replace('currentColor', color_to_use.name()); qt_svg_data = QByteArray(colored_svg_str.encode('utf-8'))
        renderer = QSvgRenderer(qt_svg_data)
        target_pixmap = QPixmap(icon_display_size, icon_display_size); target_pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(target_pixmap); renderer.render(painter); painter.end()
        icon_label = QLabel(); icon_label.setFixedSize(icon_display_size, icon_display_size); icon_label.setPixmap(target_pixmap)
        main_layout.addWidget(icon_label); main_layout.addStretch()

        self.name_label = QLabel(self.translator.translate("text_none"))
        self.name_label.setStyleSheet("font-size: 11pt; font-weight: bold;"); self.name_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label = QLabel(f"<i>({self.translator.translate('text_deactivated')})</i>") 
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        main_layout.addWidget(self.name_label); main_layout.addWidget(self.status_label); main_layout.addSpacing(40)
    
    def set_active(self, active):
        if self.is_active != active:
            self.is_active = active
            self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.is_hovered and not self.is_active:
            highlight_color = self.palette().color(QPalette.ColorRole.Highlight)
            highlight_color.setAlpha(40) 
            brush_to_use = QBrush(highlight_color)
            path = QPainterPath()
            path.addRoundedRect(QRectF(self.rect()), 8, 8)
            painter.fillPath(path, brush_to_use)
        if self.is_active:
            highlight_color = self.palette().color(QPalette.ColorRole.Highlight)
            pen = QPen(highlight_color)
            pen.setWidth(3)
            painter.setPen(pen)
            
            rect = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
            painter.drawRoundedRect(rect, 8, 8)

    def enterEvent(self, event):
        self.is_hovered = True; self.update(); super().enterEvent(event)

    def leaveEvent(self, event):
        self.is_hovered = False; self.update(); super().leaveEvent(event)
        
    def update_text_color(self):
        text_widgets = self.findChildren(QLabel)
        if self.is_active:
            highlight_color = self.palette().color(QPalette.ColorRole.Highlight)
            text_color_name = highlight_color.name()
            for widget in text_widgets: widget.setStyleSheet(f"color: {text_color_name}; background-color: transparent;")
        else:
            for widget in text_widgets:
                current_style = widget.styleSheet()
                new_style = re.sub(r'color:\s*#[0-9a-fA-F]+;', '', current_style)
                widget.setStyleSheet(new_style)
