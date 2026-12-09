"""权限点注册与权限矩阵测试（AC3）。"""
from __future__ import annotations

from app.rbac import DEFAULT_ROLE_PERMISSIONS, PERMISSIONS, ROLES, permission_matrix
from tests.conftest import hdr, SUPERVISOR


def test_nine_permissions_registered():
    assert len(PERMISSIONS) == 9
    codes = [c for c, _ in PERMISSIONS]
    expected = [
        "commission.rule.read",
        "commission.rule.edit",
        "commission.rule.approve",
        "commission.record.read_own",
        "commission.record.read_all",
        "commission.adjust.request",
        "commission.adjust.approve",
        "commission.statement.manage",
        "commission.statement.lock",
    ]
    assert codes == expected


def test_five_roles_registered():
    assert len(ROLES) == 5
    assert [r for r, _ in ROLES] == [
        "sales_advisor",
        "sales_supervisor",
        "ops_director",
        "finance",
        "sys_admin",
    ]


def test_default_mapping_matches_requirement():
    m = DEFAULT_ROLE_PERMISSIONS
    # 招商顾问
    assert m["sales_advisor"] == {
        "commission.rule.read": "effective",
        "commission.record.read_own": "own",
    }
    # 招商主管
    assert m["sales_supervisor"] == {
        "commission.rule.read": "all",
        "commission.rule.edit": "all",
        "commission.record.read_all": "site",
        "commission.adjust.request": "site",
        "commission.statement.manage": "site",
    }
    # 运营主管/会所负责人
    assert m["ops_director"] == {
        "commission.rule.approve": "all",
        "commission.adjust.approve": "all",
    }
    # 财务（只读）
    assert m["finance"] == {
        "commission.record.read_all": "all",
        "commission.statement.lock": "all",
    }
    # 系统管理员：无
    assert m["sys_admin"] == {}


def test_matrix_is_9x5():
    rows = permission_matrix()
    assert len(rows) == 9
    for row in rows:
        assert set(row.keys()) == {"permission", *[r for r, _ in ROLES]}
        # 每个单元格都有取值（"-" 表示无）
        for role, _ in ROLES:
            assert row[role] in ("all", "site", "own", "effective", "-")


def test_matrix_endpoint(client):
    resp = client.get("/api/commission/permissions/matrix")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["permissions"]) == 9
    assert len(body["roles"]) == 5
    assert len(body["rows"]) == 9


def test_registered_endpoint_after_seed(client):
    resp = client.get("/api/commission/permissions/registered", headers=hdr(SUPERVISOR, "sales_supervisor"))
    assert resp.status_code == 200
    body = resp.json()
    assert body["permission_count"] == 9
    # 默认映射条数：2 + 5 + 2 + 2 + 0 = 11
    assert len(body["mappings"]) == 11
    assert body["mappings"]["finance:commission.statement.lock"] == "all"
