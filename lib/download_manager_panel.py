import os
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QProgressBar,
    QListWidget, QListWidgetItem, QAbstractItemView, QFrame
)
from PyQt6.QtCore import Qt, QSize, pyqtSignal
from PyQt6.QtGui import QColor, QPalette, QCursor

class DownloadJobWidget(QWidget):
    # Signals to communicate user actions back to manager
    pause_clicked = pyqtSignal(str) # mod_id
    resume_clicked = pyqtSignal(str) # mod_id
    cancel_clicked = pyqtSignal(str) # mod_id

    def __init__(self, mod_id, name, parent=None):
        super().__init__(parent)
        self.mod_id = mod_id
        self.mod_name = name
        self.status = "Queued" # Queued, Downloading, Paused, Merging, Completed
        
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        # Upper row: Name and Cancel button
        header_layout = QHBoxLayout()
        self.name_label = QLabel(self.mod_name)
        self.name_label.setStyleSheet("font-weight: bold; font-size: 10pt; color: #FFFFFF;")
        self.name_label.setWordWrap(True)
        header_layout.addWidget(self.name_label)
        
        self.status_label = QLabel("Queued")
        self.status_label.setStyleSheet("color: #AAAAAA; font-size: 8pt;")
        header_layout.addWidget(self.status_label)

        self.cancel_button = QPushButton("✕")
        self.cancel_button.setFixedSize(20, 20)
        self.cancel_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cancel_button.setStyleSheet(
            "QPushButton { background: transparent; color: #FF5555; border: none; font-weight: bold; font-size: 10pt; } "
            "QPushButton:hover { color: #FF0000; }"
        )
        self.cancel_button.clicked.connect(lambda: self.cancel_clicked.emit(self.mod_id))
        header_layout.addWidget(self.cancel_button)
        layout.addLayout(header_layout)

        # Middle row: Progress bar and Pause/Resume button
        progress_layout = QHBoxLayout()
        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedHeight(6)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setStyleSheet(
            "QProgressBar { background-color: rgba(255, 255, 255, 0.1); border: none; border-radius: 3px; } "
            "QProgressBar::chunk { background-color: #3b82f6; border-radius: 3px; }"
        )
        progress_layout.addWidget(self.progress_bar)

        self.pause_resume_button = QPushButton("Pause")
        self.pause_resume_button.setFixedSize(50, 18)
        self.pause_resume_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.pause_resume_button.setStyleSheet(
            "QPushButton { background-color: rgba(255, 255, 255, 0.1); color: #FFFFFF; border: 1px solid rgba(255, 255, 255, 0.2); border-radius: 4px; font-size: 8pt; } "
            "QPushButton:hover { background-color: rgba(255, 255, 255, 0.2); }"
        )
        self.pause_resume_button.clicked.connect(self.on_pause_resume_clicked)
        progress_layout.addWidget(self.pause_resume_button)
        layout.addLayout(progress_layout)

        # Underline separator
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("background-color: rgba(255, 255, 255, 0.05);")
        layout.addWidget(line)

    def on_pause_resume_clicked(self):
        if self.status == "Downloading":
            self.pause_clicked.emit(self.mod_id)
        elif self.status == "Paused" or self.status == "Queued":
            self.resume_clicked.emit(self.mod_id)

    def update_progress(self, percent):
        self.progress_bar.setValue(percent)
        if self.status == "Downloading":
            self.status_label.setText(f"{percent}%")

    def update_status(self, status):
        self.status = status
        self.status_label.setText(status)
        if status == "Downloading":
            self.pause_resume_button.setText("Pause")
            self.pause_resume_button.setEnabled(True)
            self.progress_bar.setStyleSheet(
                "QProgressBar { background-color: rgba(255, 255, 255, 0.1); border: none; border-radius: 3px; } "
                "QProgressBar::chunk { background-color: #3b82f6; border-radius: 3px; }"
            )
        elif status == "Paused":
            self.pause_resume_button.setText("Resume")
            self.pause_resume_button.setEnabled(True)
            self.progress_bar.setStyleSheet(
                "QProgressBar { background-color: rgba(255, 255, 255, 0.1); border: none; border-radius: 3px; } "
                "QProgressBar::chunk { background-color: #6b7280; border-radius: 3px; }"
            )
        elif status == "Queued":
            self.pause_resume_button.setText("Resume")
            self.pause_resume_button.setEnabled(False)
        else:
            self.pause_resume_button.setEnabled(False)

class DownloadQueueListWidget(QListWidget):
    reordered = pyqtSignal(list) # List of mod_ids in new order

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.setStyleSheet(
            "QListWidget { background: transparent; border: none; } "
            "QListWidget::item { background: transparent; padding: 2px; } "
            "QListWidget::item:selected { background: transparent; }"
        )

    def dropEvent(self, event):
        super().dropEvent(event)
        # Collect new order of mod_ids
        new_order = []
        for i in range(self.count()):
            item = self.item(i)
            widget = self.itemWidget(item)
            if widget:
                new_order.append(widget.mod_id)
        self.reordered.emit(new_order)

class DownloadManagerPanel(QFrame):
    def __init__(self, queue_manager, parent=None):
        super().__init__(parent)
        self.queue_manager = queue_manager
        self.is_collapsed = False
        self.is_manually_moved = False
        self.drag_position = None
        
        self.setup_ui()
        self.hide() # Hidden by default, shown when there's an active download

    def setup_ui(self):
        # Set fixed size for the floating panel
        self.setFixedSize(320, 240)
        self.setStyleSheet(
            "DownloadManagerPanel { background-color: rgba(30, 30, 30, 0.9); border: 1px solid rgba(255, 255, 255, 0.1); border-radius: 12px; }"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(6)

        # Title bar layout
        title_layout = QHBoxLayout()
        self.title_label = QLabel("Downloads")
        self.title_label.setStyleSheet("font-weight: bold; font-size: 11pt; color: #FFFFFF;")
        title_layout.addWidget(self.title_label)

        self.collapse_button = QPushButton("➖")
        self.collapse_button.setFixedSize(20, 20)
        self.collapse_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.collapse_button.setStyleSheet(
            "QPushButton { background: transparent; color: #FFFFFF; border: none; font-size: 9pt; } "
            "QPushButton:hover { color: #3b82f6; }"
        )
        self.collapse_button.clicked.connect(self.toggle_collapse)
        title_layout.addWidget(self.collapse_button)
        layout.addLayout(title_layout)

        # The draggable list of downloads
        self.list_widget = DownloadQueueListWidget()
        self.list_widget.reordered.connect(self.queue_manager.reorder_queue)
        layout.addWidget(self.list_widget)

        self.adjust_position()

    def toggle_collapse(self):
        if self.is_collapsed:
            self.setFixedSize(320, 240)
            self.list_widget.show()
            self.collapse_button.setText("➖")
            self.is_collapsed = False
        else:
            self.setFixedSize(320, 40)
            self.list_widget.hide()
            self.collapse_button.setText("➕")
            self.is_collapsed = True
        self.adjust_position()

    def adjust_position(self):
        if self.is_manually_moved:
            return
        if self.parent():
            parent_size = self.parent().size()
            self.move(parent_size.width() - self.width() - 20, parent_size.height() - self.height() - 80)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_position = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.MouseButton.LeftButton and self.drag_position is not None:
            self.move(event.globalPosition().toPoint() - self.drag_position)
            self.is_manually_moved = True
            event.accept()

    def add_job_ui(self, mod_id, name):
        item = QListWidgetItem(self.list_widget)
        widget = DownloadJobWidget(mod_id, name, self)
        
        # Connect job signals to queue manager
        widget.pause_clicked.connect(self.queue_manager.pause_job)
        widget.resume_clicked.connect(self.queue_manager.resume_job)
        widget.cancel_clicked.connect(self.queue_manager.cancel_job)
        
        item.setSizeHint(QSize(300, 52))
        self.list_widget.addItem(item)
        self.list_widget.setItemWidget(item, widget)
        
        self.show()
        self.adjust_position()

    def update_job_progress(self, mod_id, percent):
        widget = self.find_job_widget(mod_id)
        if widget:
            widget.update_progress(percent)

    def update_job_status(self, mod_id, status):
        widget = self.find_job_widget(mod_id)
        if widget:
            widget.update_status(status)

    def remove_job_ui(self, mod_id):
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            widget = self.list_widget.itemWidget(item)
            if widget and widget.mod_id == mod_id:
                self.list_widget.takeItem(i)
                break
        if self.list_widget.count() == 0:
            self.hide()
        else:
            self.adjust_position()

    def find_job_widget(self, mod_id):
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            widget = self.list_widget.itemWidget(item)
            if widget and widget.mod_id == mod_id:
                return widget
        return None
