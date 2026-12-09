"""生成机器可读的 AC 证据日志 docs/checks/ac-states.log。

使用 FastAPI TestClient 实测真实接口，逐项记录 期望值 / 实测值。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.db import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base, CommissionRecord, CommissionStatement, User  # noqa: E402
from app.seed import seed  # noqa: E402
from tests.conftest import (  # noqa: E402
    ADVISOR_1,
    ADVISOR_2,
    FINANCE,
    OPS,
    SITE,
    SUPERVISOR,
    SYSADMIN,
    hdr,
)


def build_client() -> TestClient:
    engine = create_engine(
        "sqlite+pysqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool, future=True
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    db = Session()
    seed(db)
    for uid, uname in [
        (ADVISOR_1, "advisor1"), (ADVISOR_2, "advisor2"),
        (SUPERVISOR, "supervisor"), (OPS, "ops"),
        (FINANCE, "finance"), (SYSADMIN, "sysadmin"),
    ]:
        db.add(User(id=uid, username=uname, display_name=uname, site_id=SITE))
    db.flush()  # 保证 users 先落库，满足 advisor_id 外键
    db.add(CommissionRecord(advisor_id=ADVISOR_1, member_label="会员甲", amount_cents=120000, month="2026-11", site_id=SITE))
    db.add(CommissionRecord(advisor_id=ADVISOR_2, member_label="会员乙", amount_cents=88000, month="2026-11", site_id=SITE))
    db.add(CommissionStatement(month="2026-11", status="draft", rule_editor_id=SUPERVISOR, site_id=SITE))
    db.commit()
    db.close()

    def override():
        d = Session()
        try:
            yield d
        finally:
            d.close()

    app.dependency_overrides[get_db] = override
    return TestClient(app)


def main() -> None:
    c = build_client()
    lines: list[str] = []
    lines.append("# AC 证据日志（机器可读）")
    lines.append("# 字段: AC | 状态项 | 期望 | 实测 | 判定 | 证据")
    lines.append("# 生成方式: python scripts/evidence.py（真实 TestClient 请求）")
    lines.append("")

    def rec(ac: str, item: str, expected: str, actual: str, evidence: str) -> None:
        verdict = "PASS" if expected == actual else "FAIL"
        lines.append(f"{ac} | {item} | {expected} | {actual} | {verdict} | {evidence}")

    # AC1 SoD1 自审拦截
    combined = hdr(SUPERVISOR, "sales_supervisor,ops_director")
    rid = c.post("/api/commission/rules", json={"title": "规则X", "rate_bps": 600}, headers=combined).json()["id"]
    c.post(f"/api/commission/rules/{rid}/submit", headers=combined)
    r = c.post(f"/api/commission/rules/{rid}/approve", headers=combined)
    rec("AC1", "SoD1 同一人提交+审批规则", "403", str(r.status_code), "POST /rules/{id}/approve")

    # AC1 SoD2
    aid = c.post("/api/commission/adjustments", json={"member_label": "会员甲", "amount_cents": 5000}, headers=combined).json()["id"]
    r = c.post(f"/api/commission/adjustments/{aid}/approve", headers=combined)
    rec("AC1", "SoD2 同一人申请+审批调整", "403", str(r.status_code), "POST /adjustments/{id}/approve")

    # AC1 SoD3
    sid = c.get("/api/commission/statements", headers=hdr(FINANCE, "finance")).json()["items"][0]["id"]
    r = c.post(f"/api/commission/statements/{sid}/lock", headers=hdr(SUPERVISOR, "sales_supervisor,finance"))
    rec("AC1", "SoD3 规则编辑人锁定月结单", "403", str(r.status_code), "POST /statements/{id}/lock")

    # AC2 SoD4 四类接口
    items = c.get("/api/commission/records", headers=hdr(SUPERVISOR, "sales_supervisor")).json()["items"]
    other = [it["id"] for it in items if it["advisor_id"] == str(ADVISOR_2)][0]
    # 列表：仅本人
    lst = c.get("/api/commission/records", headers=hdr(ADVISOR_1, "sales_advisor")).json()["items"]
    only_self = all(it["advisor_id"] == str(ADVISOR_1) for it in lst) and len(lst) > 0
    rec("AC2", "SoD4-列表 仅返回本人", "True", str(only_self), "GET /records（顾问）")
    # 详情
    r = c.get(f"/api/commission/records/{other}", headers=hdr(ADVISOR_1, "sales_advisor"))
    rec("AC2", "SoD4-详情 他人记录", "403", str(r.status_code), "GET /records/{other}")
    # 试算
    r = c.post(f"/api/commission/records/calc?advisor_id={ADVISOR_2}", json={"member_label": "会员乙", "base_amount_cents": 100000}, headers=hdr(ADVISOR_1, "sales_advisor"))
    rec("AC2", "SoD4-试算 他人金额", "403", str(r.status_code), "POST /records/calc?advisor_id=other")
    # 月结单
    st = c.get("/api/commission/statements", headers=hdr(ADVISOR_1, "sales_advisor")).json()
    rec("AC2", "SoD4-月结单 无他人明细", "True", str(st["items"] == [] and st["self_monthly_total_cents"] == 120000), "GET /statements（顾问）")

    # AC2 SoD5 系统管理员
    r1 = c.get("/api/commission/records", headers=hdr(SYSADMIN, "sys_admin")).status_code
    r2 = c.post("/api/commission/records/calc", json={"member_label": "会员甲", "base_amount_cents": 100000}, headers=hdr(SYSADMIN, "sys_admin")).status_code
    rec("AC2", "SoD5 系统管理员记录", "403", str(r1), "GET /records（sys_admin）")
    rec("AC2", "SoD5 系统管理员试算", "403", str(r2), "POST /records/calc（sys_admin）")

    # AC3 矩阵
    m = c.get("/api/commission/permissions/matrix").json()
    rec("AC3", "权限矩阵 9x5", "9x5", f'{len(m["rows"])}x{len(m["roles"])}', "GET /permissions/matrix")

    # 安全：关闭 dev 头桩后伪造 X-Roles 必须 401（防提权）
    saved_dev = os.environ.pop("AUTH_DEV_HEADERS", None)
    saved_env = os.environ.pop("APP_ENV", None)
    forged = {"X-User-Id": str(ADVISOR_1), "X-Username": "attacker", "X-Roles": "sys_admin,ops_director,sales_supervisor"}
    r = c.post("/api/commission/rules", json={"title": "伪造规则", "rate_bps": 500}, headers=forged)
    rec("SEC", "DEV-HEADERS-OFF 伪造头被拒", "401", str(r.status_code), "POST /rules（未开 dev 头，伪造 X-Roles 角色）")
    if saved_dev is not None:
        os.environ["AUTH_DEV_HEADERS"] = saved_dev
    if saved_env is not None:
        os.environ["APP_ENV"] = saved_env

    body = "\n".join(lines) + "\n"
    out = Path(__file__).resolve().parents[1] / "docs" / "checks" / "ac-states.log"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(body, encoding="utf-8")
    print(body)
    app.dependency_overrides.clear()


if __name__ == "__main__":
    main()
