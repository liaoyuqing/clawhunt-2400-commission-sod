"""数据库会话。配置只从环境变量读取（DATABASE_URL）。"""
from __future__ import annotations

import os

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

# 默认使用本地 SQLite 便于离线复现；生产/联调通过 DATABASE_URL 注入 PostgreSQL 16。
DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite+pysqlite:///./commission_demo.db")

engine = create_engine(DATABASE_URL, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, class_=Session)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
