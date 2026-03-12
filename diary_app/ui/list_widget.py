"""
ui/list_widget.py  —  日记列表侧边栏
"""

from __future__ import annotations

from datetime import datetime

from PyQt5.QtCore    import Qt, pyqtSignal, QSize
from PyQt5.QtGui     import QColor
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QListWidget, QListWidgetItem,
    QLabel, QPushButton, QLineEdit, QFrame, QSizePolicy
)

from core.database import DiaryEntry, get_all_entries, search_entries

MOOD_EMOJI = {
    "happy":   "😊",
    "neutral": "😐",
    "sad":     "😢",
    "excited": "🔥",
    "anxious": "😰",
}


class DiaryListItem(QListWidgetItem):
    def __init__(self, entry: DiaryEntry):
        super().__init__()
        self.entry_id = entry.id
        self._update(entry)

    def _update(self, entry: DiaryEntry):
        mood = MOOD_EMOJI.get(entry.mood or "neutral", "😐")
        dt   = entry.created_at
        date_str = dt.strftime("%m月%d日") if dt else ""
        title = entry.title or "（无标题）"
        preview = (entry.content or "").replace("\n", " ")[:40]

        self.setText(f"{date_str}  {mood}\n{title}\n{preview}")
        self.setSizeHint(QSize(0, 78))


class DiaryListWidget(QWidget):
    """
    侧边日记列表组件

    信号：
        entry_selected(int)  — 用户点击了某条日记，携带 entry_id
        new_requested()      — 用户点击"新建"
    """

    entry_selected = pyqtSignal(int)
    new_requested  = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("sidebar")
        self.setFixedWidth(260)

        self._entries: list[DiaryEntry] = []
        self._build_ui()
        self.refresh()

    # ── UI ───────────────────────────────────────────────────────────────────

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 顶部：标题 + 新建按钮
        header = QWidget()
        header.setObjectName("toolbar")
        header.setFixedHeight(52)
        hlayout = QHBoxLayout(header)
        hlayout.setContentsMargins(14, 0, 14, 0)

        app_title = QLabel("📖 我的日记")
        app_title.setStyleSheet("font-size: 15px; font-weight: bold; color: #E8DCC8;")
        hlayout.addWidget(app_title)
        hlayout.addStretch()

        self.btn_new = QPushButton("＋")
        self.btn_new.setObjectName("btn_new")
        self.btn_new.setFixedSize(30, 30)
        self.btn_new.setToolTip("新建日记 (Ctrl+N)")
        self.btn_new.clicked.connect(self.new_requested.emit)
        hlayout.addWidget(self.btn_new)

        layout.addWidget(header)

        # 搜索框
        search_wrap = QWidget()
        search_wrap.setObjectName("sidebar")
        search_wrap.setFixedHeight(44)
        slayout = QHBoxLayout(search_wrap)
        slayout.setContentsMargins(10, 6, 10, 6)

        self.search_box = QLineEdit()
        self.search_box.setObjectName("search_box")
        self.search_box.setPlaceholderText("🔍 搜索日记…")
        self.search_box.textChanged.connect(self._on_search)
        slayout.addWidget(self.search_box)

        layout.addWidget(search_wrap)

        # 条目统计
        self.count_label = QLabel("0 篇")
        self.count_label.setObjectName("status_label")
        self.count_label.setContentsMargins(14, 4, 0, 4)
        layout.addWidget(self.count_label)

        # 列表
        self.list_widget = QListWidget()
        self.list_widget.setSpacing(0)
        self.list_widget.currentItemChanged.connect(self._on_item_changed)
        layout.addWidget(self.list_widget)

    # ── 数据操作 ──────────────────────────────────────────────────────────────

    def refresh(self, select_id: int | None = None):
        """重新从数据库加载列表"""
        keyword = self.search_box.text().strip()
        if keyword:
            self._entries = search_entries(keyword)
        else:
            self._entries = get_all_entries()

        self.list_widget.blockSignals(True)
        self.list_widget.clear()

        for entry in self._entries:
            item = DiaryListItem(entry)
            self.list_widget.addItem(item)

        self.list_widget.blockSignals(False)
        self.count_label.setText(f"{len(self._entries)} 篇")

        # 恢复选中
        if select_id is not None:
            self.select_entry(select_id)
        elif self.list_widget.count() > 0:
            self.list_widget.setCurrentRow(0)

    def select_entry(self, entry_id: int):
        """选中指定 ID 的条目"""
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            if isinstance(item, DiaryListItem) and item.entry_id == entry_id:
                self.list_widget.setCurrentItem(item)
                return

    def remove_entry(self, entry_id: int):
        """从列表中移除条目"""
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            if isinstance(item, DiaryListItem) and item.entry_id == entry_id:
                self.list_widget.takeItem(i)
                break
        self.count_label.setText(f"{self.list_widget.count()} 篇")

    # ── 事件 ─────────────────────────────────────────────────────────────────

    def _on_item_changed(self, current, previous):
        if current and isinstance(current, DiaryListItem):
            self.entry_selected.emit(current.entry_id)

    def _on_search(self, text: str):
        self.refresh()
