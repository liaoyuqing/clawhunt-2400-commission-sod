"""职责分离（SoD）五类用例 + 反向对照（AC1/AC2）。

每个用例都同时给出：
- 违规路径（同一人自审/越权）必须被拦截（403 或空结果）；
- 正向路径（不同人分权）必须成功，证明接口本身可用、拦截不是靠接口失效；
- 反向对照：证明数据真实存在（主管能看到他人数据，而顾问看不到）。
"""
from __future__ import annotations

from tests.conftest import (
    ADVISOR_1,
    ADVISOR_2,
    FINANCE,
    OPS,
    SUPERVISOR,
    SYSADMIN,
    hdr,
)


def _advisor2_record_id(client) -> str:
    """用招商主管(有 read_all) 读记录，取 advisor2 的记录 id，证明数据真实存在。"""
    resp = client.get("/api/commission/records", headers=hdr(SUPERVISOR, "sales_supervisor"))
    assert resp.status_code == 200
    items = resp.json()["items"]
    ids = [it["id"] for it in items if it["advisor_id"] == str(ADVISOR_2)]
    assert ids, "预期主管能看到 advisor2 的记录（反向对照）"
    return ids[0]


# ---------- 用例 ①：同一人不能既提交又审批同一规则版本 ----------
def test_sod1_same_person_submit_and_approve_blocked(client):
    combined = hdr(SUPERVISOR, "sales_supervisor,ops_director")  # 同时具备 edit 与 approve
    created = client.post(
        "/api/commission/rules",
        json={"title": "2026Q4 提成规则", "rate_bps": 600},
        headers=combined,
    )
    assert created.status_code == 201
    rule_id = created.json()["id"]
    sub = client.post(f"/api/commission/rules/{rule_id}/submit", headers=combined)
    assert sub.status_code == 200
    # 同一人审批 -> 403
    appr = client.post(f"/api/commission/rules/{rule_id}/approve", headers=combined)
    assert appr.status_code == 403, appr.text
    assert "职责分离" in appr.json()["detail"]


def test_sod1_positive_different_person_approves(client):
    created = client.post(
        "/api/commission/rules",
        json={"title": "2026Q4 提成规则B", "rate_bps": 600},
        headers=hdr(SUPERVISOR, "sales_supervisor"),
    )
    rule_id = created.json()["id"]
    assert client.post(
        f"/api/commission/rules/{rule_id}/submit", headers=hdr(SUPERVISOR, "sales_supervisor")
    ).status_code == 200
    appr = client.post(
        f"/api/commission/rules/{rule_id}/approve", headers=hdr(OPS, "ops_director")
    )
    assert appr.status_code == 200, appr.text
    assert appr.json()["status"] == "effective"


# ---------- 用例 ②：同一人不能既申请又审批同一调整 ----------
def test_sod2_same_person_request_and_approve_blocked(client):
    combined = hdr(SUPERVISOR, "sales_supervisor,ops_director")
    req = client.post(
        "/api/commission/adjustments",
        json={"member_label": "会员甲", "amount_cents": 5000},
        headers=combined,
    )
    assert req.status_code == 201
    adj_id = req.json()["id"]
    appr = client.post(f"/api/commission/adjustments/{adj_id}/approve", headers=combined)
    assert appr.status_code == 403, appr.text
    assert "职责分离" in appr.json()["detail"]


def test_sod2_positive_different_person_approves(client):
    req = client.post(
        "/api/commission/adjustments",
        json={"member_label": "会员甲", "amount_cents": 5000},
        headers=hdr(SUPERVISOR, "sales_supervisor"),
    )
    adj_id = req.json()["id"]
    appr = client.post(
        f"/api/commission/adjustments/{adj_id}/approve", headers=hdr(OPS, "ops_director")
    )
    assert appr.status_code == 200, appr.text
    assert appr.json()["status"] == "approved"


# ---------- 用例 ③：规则编辑人不能锁定月结单 ----------
def _statement_id(client) -> str:
    resp = client.get("/api/commission/statements", headers=hdr(FINANCE, "finance"))
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert items
    return items[0]["id"]


def test_sod3_rule_editor_cannot_lock_statement(client):
    # SUPERVISOR 是该月结单的 rule_editor_id（种子），再叠加 finance 角色获得 statement.lock
    editor_with_lock = hdr(SUPERVISOR, "sales_supervisor,finance")
    sid = _statement_id(client)
    resp = client.post(f"/api/commission/statements/{sid}/lock", headers=editor_with_lock)
    assert resp.status_code == 403, resp.text
    assert "职责分离" in resp.json()["detail"]


def test_sod3_positive_finance_locks(client):
    sid = _statement_id(client)
    resp = client.post(f"/api/commission/statements/{sid}/lock", headers=hdr(FINANCE, "finance"))
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "locked"


# ---------- 用例 ④：招商顾问看不到他人金额（4 类接口） ----------
def test_sod4_advisor_list_only_self(client):
    resp = client.get("/api/commission/records", headers=hdr(ADVISOR_1, "sales_advisor"))
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert items, "顾问应能看到自己的记录"
    assert all(it["advisor_id"] == str(ADVISOR_1) for it in items)
    assert all(it["advisor_id"] != str(ADVISOR_2) for it in items)


def test_sod4_advisor_detail_other_forbidden(client):
    other = _advisor2_record_id(client)
    resp = client.get(f"/api/commission/records/{other}", headers=hdr(ADVISOR_1, "sales_advisor"))
    assert resp.status_code == 403, resp.text


def test_sod4_advisor_calc_other_forbidden(client):
    resp = client.post(
        f"/api/commission/records/calc?advisor_id={ADVISOR_2}",
        json={"member_label": "会员乙", "base_amount_cents": 100000},
        headers=hdr(ADVISOR_1, "sales_advisor"),
    )
    assert resp.status_code == 403, resp.text
    # 自己试算放行（正向）
    ok = client.post(
        "/api/commission/records/calc",
        json={"member_label": "会员甲", "base_amount_cents": 100000},
        headers=hdr(ADVISOR_1, "sales_advisor"),
    )
    assert ok.status_code == 200
    assert ok.json()["target_advisor_id"] == str(ADVISOR_1)


def test_sod4_advisor_statement_only_self_amount(client):
    resp = client.get("/api/commission/statements", headers=hdr(ADVISOR_1, "sales_advisor"))
    assert resp.status_code == 200
    body = resp.json()
    assert body["items"] == [], "顾问不应看到他人的月结单明细"
    assert body["self_monthly_total_cents"] == 120000  # 仅本人合计
    # 响应体中不得出现他人金额 88000
    assert "88000" not in resp.text


def test_sod4_reverse_control_supervisor_sees_both(client):
    """反向对照：主管能看到两条记录，证明数据真实存在、顾问的 403/空结果源自权限。"""
    resp = client.get("/api/commission/records", headers=hdr(SUPERVISOR, "sales_supervisor"))
    assert resp.status_code == 200
    assert len(resp.json()["items"]) == 2


# ---------- 用例 ⑤：系统管理员看不到任何提成金额 ----------
def test_sod5_sysadmin_has_no_amount_access(client):
    other = _advisor2_record_id(client)
    assert client.get("/api/commission/records", headers=hdr(SYSADMIN, "sys_admin")).status_code == 403
    assert client.get(f"/api/commission/records/{other}", headers=hdr(SYSADMIN, "sys_admin")).status_code == 403
    assert client.post(
        "/api/commission/records/calc",
        json={"member_label": "会员甲", "base_amount_cents": 100000},
        headers=hdr(SYSADMIN, "sys_admin"),
    ).status_code == 403
    assert client.get("/api/commission/statements", headers=hdr(SYSADMIN, "sys_admin")).status_code == 403
    # 系统管理员也没有规则读取权限
    assert client.get("/api/commission/rules", headers=hdr(SYSADMIN, "sys_admin")).status_code == 403


def test_sod5_sysadmin_reverse_control_no_such_grant():
    from app.rbac import DEFAULT_ROLE_PERMISSIONS

    assert DEFAULT_ROLE_PERMISSIONS["sys_admin"] == {}
