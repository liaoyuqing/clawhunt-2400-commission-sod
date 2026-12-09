"""测试夹具：临时数据库 + 覆盖 get_db + 种子数据 + 固定身份。

- 默认用内存 SQLite，便于离线复现；
- 设置 TEST_DATABASE_URL（或 DATABASE_URL=postgresql+psycopg://...）时，
  改用真实 PostgreSQL 16 上的专用 schema（APP_SCHEMA，默认 pid2400_verify），
  每用例 DROP/CREATE 该 schema 内表并重新 seed，绝不触碰该库其他数据。
测试环境显式开启开发请求头身份（AUTH_DEV_HEADERS=1、APP_ENV=test）；生产默认关闭，
未开启时带伪造 X-Roles 的请求会被拒绝（401）。
"""
from __future__ import annotations

import os
import uuid

# 必须最先设置：测试环境开启 dev 头桩，生产默认关闭。
os.environ.setdefault("AUTH_DEV_HEADERS", "1")
os.environ.setdefault("APP_ENV", "test")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import get_db
from app.main import app
from app.models import Base, CommissionRecord, CommissionStatement, User
from app.seed import seed

# PostgreSQL 选择：TEST_DATABASE_URL 优先，或 DATABASE_URL 显式为 postgresql。
PG_URL = os.environ.get("TEST_DATABASE_URL") or (
    os.environ.get("DATABASE_URL")
    if str(os.environ.get("DATABASE_URL", "")).startswith("postgresql")
    else None
)
APP_SCHEMA = os.environ.get("APP_SCHEMA", "pid2400_verify")
PG_ENGINE = None
if PG_URL:
    _admin = create_engine(PG_URL, future=True)
    with _admin.begin() as _c:
        _c.execute(text('CREATE SCHEMA IF NOT EXISTS "%s"' % APP_SCHEMA))
    _admin.dispose()
    PG_ENGINE = create_engine(
        PG_URL, future=True, connect_args={"options": "-csearch_path=%s" % APP_SCHEMA}
    )

# 固定身份（虚构测试数据，UUID 固定便于断言）
ADVISOR_1 = uuid.UUID("11111111-1111-1111-1111-111111111111")
ADVISOR_2 = uuid.UUID("22222222-2222-2222-2222-222222222222")
SUPERVISOR = uuid.UUID("33333333-3333-3333-3333-333333333333")
OPS = uuid.UUID("44444444-4444-4444-4444-444444444444")
FINANCE = uuid.UUID("55555555-5555-5555-5555-555555555555")
SYSADMIN = uuid.UUID("66666666-6666-6666-6666-666666666666")
SITE = uuid.UUID("99999999-9999-9999-9999-999999999999")


def hdr(user_id: uuid.UUID, roles: str, site: uuid.UUID | None = SITE) -> dict[str, str]:
    h = {"X-User-Id": str(user_id), "X-Username": str(user_id)[:8], "X-Roles": roles}
    if site is not None:
        h["X-Site-Id"] = str(site)
    return h


def _build_engine():
    if PG_ENGINE is not None:
        Base.metadata.drop_all(PG_ENGINE)
        Base.metadata.create_all(PG_ENGINE)
        return PG_ENGINE
    eng = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(eng)
    return eng


def _seed_rows(db) -> None:
    seed(db)
    for uid, uname in [
        (ADVISOR_1, "advisor1"),
        (ADVISOR_2, "advisor2"),
        (SUPERVISOR, "supervisor"),
        (OPS, "ops"),
        (FINANCE, "finance"),
        (SYSADMIN, "sysadmin"),
    ]:
        db.add(User(id=uid, username=uname, display_name=uname, site_id=SITE))
    # PostgreSQL 会强制 advisor_id -> users.id 外键，必须按依赖顺序 flush
    db.flush()
    db.add(CommissionRecord(advisor_id=ADVISOR_1, member_label="会员甲", amount_cents=120000, month="2026-11", site_id=SITE))
    db.add(CommissionRecord(advisor_id=ADVISOR_2, member_label="会员乙", amount_cents=88000, month="2026-11", site_id=SITE))
    db.flush()
    db.add(CommissionStatement(month="2026-11", status="draft", rule_editor_id=SUPERVISOR, site_id=SITE))
    db.commit()


@pytest.fixture()
def client():
    engine = _build_engine()
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    db = TestingSession()
    _seed_rows(db)
    db.close()

    def override_get_db():
        d = TestingSession()
        try:
            yield d
        finally:
            d.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    if PG_ENGINE is None:
        engine.dispose()
