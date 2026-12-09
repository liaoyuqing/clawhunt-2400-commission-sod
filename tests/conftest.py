"""测试夹具：内存 SQLite + 覆盖 get_db + 种子数据 + 固定身份。"""
from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import get_db
from app.main import app
from app.models import Base, CommissionRecord, CommissionStatement, User
from app.seed import seed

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


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    db = TestingSession()
    seed(db)
    # 用户
    for uid, uname in [
        (ADVISOR_1, "advisor1"),
        (ADVISOR_2, "advisor2"),
        (SUPERVISOR, "supervisor"),
        (OPS, "ops"),
        (FINANCE, "finance"),
        (SYSADMIN, "sysadmin"),
    ]:
        db.add(User(id=uid, username=uname, display_name=uname, site_id=SITE))
    # 提成记录：两名顾问各一条
    db.add(CommissionRecord(advisor_id=ADVISOR_1, member_label="会员甲", amount_cents=120000, month="2026-11", site_id=SITE))
    db.add(CommissionRecord(advisor_id=ADVISOR_2, member_label="会员乙", amount_cents=88000, month="2026-11", site_id=SITE))
    db.add(CommissionStatement(month="2026-11", status="draft", rule_editor_id=SUPERVISOR, site_id=SITE))
    db.commit()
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
