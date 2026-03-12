"""
ui/main_window.py  —  主窗口

布局：
  ┌─────────────────────────────────────────┐
  │  侧边栏(260px)  │  编辑器区域(弹性)       │
  │  DiaryListWidget│  DiaryEditor           │
  └─────────────────┴───────────────────────┘
"""

from __future__ import annotations

from PyQt5.QtCore    import Qt 
from PyQt5.QtGui     import QCloseEvent, QKeySequence
from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QSplitter,
    QMessageBox, QApplication, QShortcut
)

from core.database import get_entry, init_db
from ui.list_widget   import DiaryListWidget
from ui.editor_widget import DiaryEditor


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        init_db()

        self.setWindowTitle("📖 我的日记")
        self.resize(1100, 740)
        self.setMinimumSize(800, 560)

        self._build_ui()
        self._connect_signals()
        self._setup_shortcuts()
        self._load_initial()

    # ── UI ───────────────────────────────────────────────────────────────────

    def _build_ui(self):
        central = QWidget()
        central.setObjectName("central")
        self.setCentralWidget(central)

        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 侧边列表
        self.list_widget = DiaryListWidget()

        # 编辑器
        self.editor = DiaryEditor()

        # 分割器（允许用户拖动）
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(1)
        splitter.setChildrenCollapsible(False)
        splitter.addWidget(self.list_widget)
        splitter.addWidget(self.editor)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setStyleSheet("QSplitter::handle { background: #2E2820; }")

        layout.addWidget(splitter)

    # ── 信号连接 ──────────────────────────────────────────────────────────────

    def _connect_signals(self):
        # 列表 → 编辑器
        self.list_widget.entry_selected.connect(self._on_entry_selected)
        self.list_widget.new_requested.connect(self._on_new_requested)

        # 编辑器 → 列表
        self.editor.entry_saved.connect(self._on_entry_saved)
        self.editor.entry_deleted.connect(self._on_entry_deleted)

    # ── 快捷键 ────────────────────────────────────────────────────────────────

    def _setup_shortcuts(self):
        QShortcut(QKeySequence("Ctrl+N"), self).activated.connect(self._on_new_requested)

    # ── 初始化加载 ────────────────────────────────────────────────────────────

    def _load_initial(self):
        """启动时：若有历史日记则打开最新一篇，否则直接新建"""
        if self.list_widget.list_widget.count() > 0:
            first_item = self.list_widget.list_widget.item(0)
            if first_item:
                self.list_widget.list_widget.setCurrentItem(first_item)
        else:
            self.editor.new_entry()

    # ── 槽函数 ────────────────────────────────────────────────────────────────

    def _on_entry_selected(self, entry_id: int):
        """用户在列表中点击了一条日记"""
        if self.editor.is_dirty:
            self.editor.save_current(silent=True)

        entry = get_entry(entry_id)
        if entry:
            self.editor.load_entry(entry)

    def _on_new_requested(self):
        """新建日记"""
        if self.editor.is_dirty:
            self.editor.save_current(silent=True)
        self.editor.new_entry()
        # 刷新列表（自动保存可能创建了新条目）
        self.list_widget.refresh()

    def _on_entry_saved(self, entry_id: int):
        """编辑器保存后刷新列表，并选中该条目"""
        self.list_widget.refresh(select_id=entry_id)

    def _on_entry_deleted(self, entry_id: int):
        """编辑器删除后移除列表条目，加载下一篇"""
        self.list_widget.remove_entry(entry_id)
        # 如果列表还有条目，加载第一篇
        if self.list_widget.list_widget.count() > 0:
            first = self.list_widget.list_widget.item(0)
            if first:
                self.list_widget.list_widget.setCurrentItem(first)
        else:
            self.editor.new_entry()

    # ── 关闭事件 ──────────────────────────────────────────────────────────────

    def closeEvent(self, event: QCloseEvent):
        if self.editor.is_dirty:
            self.editor.save_current(silent=True)
        event.accept()
