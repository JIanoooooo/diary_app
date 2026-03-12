"""
config.py  —  全局配置常量
"""

from pathlib import Path

# 数据目录
APP_DIR  = Path.home() / ".diary_app"
DB_PATH  = APP_DIR / "diary.db"
BACKUP_DIR = APP_DIR / "backup"

# 自动保存间隔（毫秒）
AUTOSAVE_INTERVAL_MS = 30_000

# 列表最大加载数
LIST_LIMIT = 500

# 版本
VERSION = "0.1.0"
