"""
ui/editor_widget.py  —  日记编辑器组件

功能：
  - 标题输入
  - 正文富文本 / Markdown 编辑
  - 情绪 & 天气选择
  - 字数统计
  - 自动保存（30 秒间隔 + 失焦触发）
  - 保存 / 删除操作
"""

from __future__ import annotations

from datetime import datetime

from PyQt5.QtCore    import Qt, QTimer, pyqtSignal
from PyQt5.QtGui     import (QFont, QTextCharFormat, QTextCursor,
                              QColor, QKeySequence)
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTextEdit, QLineEdit,
    QLabel, QPushButton, QComboBox, QFrame, QSizePolicy,
    QMessageBox, QShortcut
)

from core.database import (
    DiaryEntry, create_entry, save_entry, delete_entry, get_entry
)

# ── 情绪 & 天气选项 ───────────────────────────────────────────────────────────
MOODS = [
    ("😊 开心",   "happy"),
    ("😐 平静",   "neutral"),
    ("😢 难过",   "sad"),
    ("🔥 激动",   "excited"),
    ("😰 焦虑",   "anxious"),
]

WEATHERS = [
    ("",         ""),
    ("☀️ 晴",   "sunny"),
    ("⛅ 多云",  "cloudy"),
    ("🌧️ 雨",   "rainy"),
    ("❄️ 雪",   "snowy"),
    ("🌫️ 雾",   "foggy"),
]


class TitleEdit(QTextEdit):
    """单行标题输入框（禁止换行）"""
    returnPressed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("title_edit")
        self.setFixedHeight(56)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setPlaceholderText("今天的标题…")
        self.setAcceptRichText(False)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Return, Qt.Key.Enter):
            self.returnPressed.emit()
        else:
            super().keyPressEvent(e)


class DiaryEditor(QWidget):
    """
    日记编辑器主组件

    信号:
        entry_saved(int)    — 保存成功，携带 entry_id
        entry_deleted(int)  — 删除成功，携带 entry_id
        content_changed()   — 内容有改动（用于列表预览刷新）
    """

    entry_saved   = pyqtSignal(int)
    entry_deleted = pyqtSignal(int)
    content_changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("editor_area")

        self._entry_id:   int | None = None   # 当前日记 ID（None = 未保存新条目）
        self._is_dirty:   bool = False         # 是否有未保存改动
        self._auto_save_enabled: bool = True

        self._build_ui()
        self._setup_autosave()
        self._connect_signals()

    # ── UI 构建 ───────────────────────────────────────────────────────────────

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # 顶部元信息栏
        root.addWidget(self._build_meta_bar())

        # 标题
        self.title_edit = TitleEdit()
        root.addWidget(self.title_edit)

        # 分隔线
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        root.addWidget(sep)

        # 正文编辑区
        self.body_edit = QTextEdit()
        self.body_edit.setObjectName("diary_editor")
        self.body_edit.setPlaceholderText(
            "开始书写今天的故事……\n\n支持 Markdown 语法"
        )
        self.body_edit.setAcceptRichText(False)
        self.body_edit.setSizePolicy(
            QSizePolicy.Expanding, QSizePolicy.Expanding
        )
        root.addWidget(self.body_edit)

        # 底部状态栏
        root.addWidget(self._build_bottom_bar())

    def _build_meta_bar(self) -> QWidget:
        bar = QWidget()
        bar.setObjectName("toolbar")
        bar.setFixedHeight(44)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(16, 0, 16, 0)
        layout.setSpacing(12)

        # 日期显示
        self.date_label = QLabel()
        self.date_label.setObjectName("status_label")
        self._refresh_date_label()
        layout.addWidget(self.date_label)

        layout.addStretch()

        # 情绪选择
        mood_hint = QLabel("心情")
        mood_hint.setObjectName("status_label")
        layout.addWidget(mood_hint)

        self.mood_combo = QComboBox()
        for label, _ in MOODS:
            self.mood_combo.addItem(label)
        self.mood_combo.setCurrentIndex(1)   # 默认"平静"
        self.mood_combo.setFixedWidth(100)
        layout.addWidget(self.mood_combo)

        # 天气选择
        weather_hint = QLabel("天气")
        weather_hint.setObjectName("status_label")
        layout.addWidget(weather_hint)

        self.weather_combo = QComboBox()
        for label, _ in WEATHERS:
            self.weather_combo.addItem(label)
        self.weather_combo.setFixedWidth(90)
        layout.addWidget(self.weather_combo)

        return bar

    def _build_bottom_bar(self) -> QWidget:
        bar = QWidget()
        bar.setObjectName("statusbar")
        bar.setFixedHeight(38)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(16, 0, 16, 0)
        layout.setSpacing(8)

        # 字数统计
        self.word_count_label = QLabel("0 字")
        self.word_count_label.setObjectName("status_label")
        layout.addWidget(self.word_count_label)

        # 自动保存状态
        self.save_status_label = QLabel("●  已保存")
        self.save_status_label.setObjectName("status_label")
        layout.addWidget(self.save_status_label)

        layout.addStretch()

        # 删除按钮
        self.btn_delete = QPushButton("🗑  删除")
        self.btn_delete.setToolTip("删除这篇日记 (Del)")
        self.btn_delete.setFixedWidth(110)
        self.btn_delete.setEnabled(False)
        layout.addWidget(self.btn_delete)

        # 保存按钮
        self.btn_save = QPushButton("💾  保存")
        self.btn_save.setObjectName("btn_new")
        self.btn_save.setToolTip("保存日记 (Ctrl+S)")
        self.btn_save.setFixedWidth(110)
        layout.addWidget(self.btn_save)

        return bar

    # ── 信号连接 ──────────────────────────────────────────────────────────────

    def _connect_signals(self):
        self.title_edit.textChanged.connect(self._on_content_changed)
        self.title_edit.returnPressed.connect(lambda: self.body_edit.setFocus())
        self.body_edit.textChanged.connect(self._on_content_changed)
        self.mood_combo.currentIndexChanged.connect(self._on_content_changed)
        self.weather_combo.currentIndexChanged.connect(self._on_content_changed)
        self.btn_save.clicked.connect(self.save_current)
        self.btn_delete.clicked.connect(self.delete_current)

        # 快捷键
        QShortcut(QKeySequence("Ctrl+S"), self).activated.connect(self.save_current)

    # ── 自动保存 ──────────────────────────────────────────────────────────────

    def _setup_autosave(self):
        self._autosave_timer = QTimer(self)
        self._autosave_timer.setInterval(30_000)   # 30 秒
        self._autosave_timer.timeout.connect(self._auto_save)
        self._autosave_timer.start()

    def _auto_save(self):
        if self._auto_save_enabled and self._is_dirty:
            self.save_current(silent=True)

    # ── 内容变更处理 ──────────────────────────────────────────────────────────

    def _on_content_changed(self):
        self._is_dirty = True
        self._update_word_count()
        self._update_save_status("●  未保存", "#C9915A")
        self.content_changed.emit()

    def _update_word_count(self):
        text = self.body_edit.toPlainText()
        count = len(text.replace("\n", "").replace(" ", ""))
        self.word_count_label.setText(f"{count} 字")

    def _update_save_status(self, text: str, color: str = "#6A5C44"):
        self.save_status_label.setText(text)
        self.save_status_label.setStyleSheet(f"color: {color}; font-size: 12px; padding: 4px 16px;")

    def _refresh_date_label(self, dt: datetime | None = None):
        dt = dt or datetime.now()
        weekdays = ["周一","周二","周三","周四","周五","周六","周日"]
        wd = weekdays[dt.weekday()]
        self.date_label.setText(
            dt.strftime(f"%Y年%m月%d日  {wd}")
        )

    # ── 公开 API ──────────────────────────────────────────────────────────────

    def load_entry(self, entry: DiaryEntry):
        """将一条日记数据加载到编辑器"""
        self._entry_id = entry.id
        self._is_dirty = False

        # 阻断信号，防止触发 _on_content_changed
        self.title_edit.blockSignals(True)
        self.body_edit.blockSignals(True)
        self.mood_combo.blockSignals(True)
        self.weather_combo.blockSignals(True)

        self.title_edit.setPlainText(entry.title or "")
        self.body_edit.setPlainText(entry.content or "")

        # 设置情绪
        mood_values = [v for _, v in MOODS]
        idx = mood_values.index(entry.mood) if entry.mood in mood_values else 1
        self.mood_combo.setCurrentIndex(idx)

        # 设置天气
        weather_values = [v for _, v in WEATHERS]
        widx = weather_values.index(entry.weather) if entry.weather in weather_values else 0
        self.weather_combo.setCurrentIndex(widx)

        self.title_edit.blockSignals(False)
        self.body_edit.blockSignals(False)
        self.mood_combo.blockSignals(False)
        self.weather_combo.blockSignals(False)

        self._refresh_date_label(entry.created_at)
        self._update_word_count()
        self._update_save_status("●  已保存")
        self.btn_delete.setEnabled(True)

    def new_entry(self):
        """清空编辑器，准备新建"""
        self._entry_id = None
        self._is_dirty = False

        self.title_edit.blockSignals(True)
        self.body_edit.blockSignals(True)

        self.title_edit.clear()
        self.body_edit.clear()
        self.mood_combo.setCurrentIndex(1)
        self.weather_combo.setCurrentIndex(0)

        self.title_edit.blockSignals(False)
        self.body_edit.blockSignals(False)

        self._refresh_date_label()
        self._update_word_count()
        self._update_save_status("●  新建")
        self.btn_delete.setEnabled(False)
        self.title_edit.setFocus()

    def save_current(self, silent: bool = False) -> int | None:
        """
        保存当前日记，返回 entry_id。
        silent=True 时不弹提示（自动保存场景）。
        """
        title   = self.title_edit.toPlainText().strip()
        content = self.body_edit.toPlainText().strip()

        if not title and not content:
            return None

        mood    = MOODS[self.mood_combo.currentIndex()][1]
        weather = WEATHERS[self.weather_combo.currentIndex()][1]

        if self._entry_id is None:
            # 新建
            entry = create_entry(title=title, content=content,
                                 mood=mood, weather=weather)
            self._entry_id = entry.id
            self.btn_delete.setEnabled(True)
        else:
            entry = save_entry(self._entry_id, title=title, content=content,
                               mood=mood, weather=weather)

        self._is_dirty = False
        self._update_save_status("●  已保存")
        self.entry_saved.emit(self._entry_id)
        return self._entry_id

    def delete_current(self):
        """删除当前日记（弹确认框）"""
        if self._entry_id is None:
            return

        reply = QMessageBox.question(
            self, "删除日记",
            "确定要删除这篇日记吗？\n此操作不可撤销。",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        if reply != QMessageBox.Yes:
            return

        eid = self._entry_id
        delete_entry(eid)
        self.new_entry()
        self.entry_deleted.emit(eid)

    @property
    def current_entry_id(self) -> int | None:
        return self._entry_id

    @property
    def is_dirty(self) -> bool:
        return self._is_dirty
