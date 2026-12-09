"""安全反向对照：开发请求头身份默认关闭时的拒绝行为（防伪造 X-Roles 提权）。

生产默认（AUTH_DEV_HEADERS 与 APP_ENV 均未开启）下，携带伪造 X-Roles 的请求必须 401，
而不是 200/403；开启开关（测试环境）时才按请求头解析身份。
"""
from __future__ import annotations

import uuid

from tests.conftest import hdr

FORGED_ADMIN = "11111111-1111-1111-1111-111111111111"


def test_forged_roles_rejected_when_dev_headers_off(client, monkeypatch):
    """关闭 dev 头桩后，带伪造 X-Roles 的写请求返回 401（防提权）。"""
    monkeypatch.delenv("AUTH_DEV_HEADERS", raising=False)
    monkeypatch.delenv("APP_ENV", raising=False)
    forged = {
        "X-User-Id": FORGED_ADMIN,
        "X-Username": "attacker",
        "X-Roles": "sys_admin,ops_director,sales_supervisor",  # 伪造高权限角色
    }
    r = client.post("/api/commission/rules", json={"title": "伪造规则", "rate_bps": 500}, headers=forged)
    assert r.status_code == 401, r.text


def test_forged_roles_rejected_on_read_when_dev_headers_off(client, monkeypatch):
    """关闭 dev 头桩后，带伪造 X-Roles 的读请求同样 401。"""
    monkeypatch.delenv("AUTH_DEV_HEADERS", raising=False)
    monkeypatch.delenv("APP_ENV", raising=False)
    forged = {"X-User-Id": FORGED_ADMIN, "X-Roles": "sales_supervisor"}
    r = client.get("/api/commission/records", headers=forged)
    assert r.status_code == 401, r.text


def test_dev_headers_on_allows_identity(client):
    """对照：测试环境已开启开关，同一伪造角色头在开启时可按角色解析（证明差异源于开关，而非接口失效）。"""
    r = client.get("/api/commission/permissions/registered", headers=hdr(uuid.UUID(FORGED_ADMIN), "sales_supervisor"))
    assert r.status_code == 200
