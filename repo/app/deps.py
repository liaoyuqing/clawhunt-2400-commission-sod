"""共享依赖。"""
from __future__ import annotations

from .db import get_db  # noqa: F401  重新导出，供路由使用

__all__ = ["get_db"]
