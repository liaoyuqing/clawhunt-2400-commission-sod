"""Alembic 环境：读取环境变量 DATABASE_URL。

若 DATABASE_URL 为 postgresql 且设置了 APP_SCHEMA（默认 pid2400_verify），
则自动创建该专用 schema 并把 search_path 指向它，迁移只作用于该 schema，
不影响同库其他数据；否则（如 SQLite）按默认行为执行。
"""
from __future__ import annotations

import os
import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import create_engine, pool, text

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.models import Base  # noqa: E402

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

DB_URL = (
    os.environ.get("TEST_DATABASE_URL")
    or os.environ.get("DATABASE_URL")
    or config.get_main_option("sqlalchemy.url")
)
if os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL"):
    # configparser 会把 % 当插值，URL 里的百分号编码需转义成 %%
    config.set_main_option("sqlalchemy.url", str(DB_URL).replace("%", "%%"))

APP_SCHEMA = os.environ.get("APP_SCHEMA", "pid2400_verify")
IS_PG = str(DB_URL).startswith("postgresql")

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()


def _pg_engine():
    admin = create_engine(DB_URL, future=True)
    with admin.begin() as c:
        c.execute(text('CREATE SCHEMA IF NOT EXISTS "%s"' % APP_SCHEMA))
    admin.dispose()
    return create_engine(
        DB_URL, future=True, poolclass=pool.NullPool,
        connect_args={"options": "-csearch_path=%s" % APP_SCHEMA},
    )


def run_migrations_online() -> None:
    if IS_PG:
        connectable = _pg_engine()
    else:
        connectable = create_engine(
            config.get_main_option("sqlalchemy.url"), future=True, poolclass=pool.NullPool
        )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=True,
            version_table_schema=(APP_SCHEMA if IS_PG else None),
        )
        with context.begin_transaction():
            context.run_migrations()
    connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
