"""安全反向对照：开发请求头身份默认关闭时的拒绝行为（防伪造 X-Roles 提权）。

生产默认（AUTH_DEV_HEADERS 与 APP_ENV 均未开启）下，携带伪造 X-Roles 的请求必须 401，
而不是 200/403；开启开关（测试环境）时才按请求头解析身份。
"""
from __future__ import annotations

import os
import subprocess
import sys
import uuid
from pathlib import Path

from tests.conftest import hdr

FORGED_ADMIN = "11111111-1111-1111-1111-111111111111"
REPO_ROOT = Path(__file__).resolve().parents[1]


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


def test_production_with_dev_headers_refuses_startup():
    """生产硬约束：APP_ENV=production 且 AUTH_DEV_HEADERS=1 时进程启动即非 0 退出；仅 production 时可正常加载。"""
    bad_env = {**os.environ, "APP_ENV": "production", "AUTH_DEV_HEADERS": "1"}
    bad = subprocess.run(
        [sys.executable, "-c", "import app.main"],
        cwd=str(REPO_ROOT), env=bad_env, capture_output=True, text=True, timeout=180,
    )
    assert bad.returncode != 0, "生产环境开启 dev 头桩必须启动失败，实际退出码 0"
    assert "AUTH_DEV_HEADERS" in (bad.stderr + bad.stdout)

    ok_env = {**os.environ, "APP_ENV": "production"}
    ok_env.pop("AUTH_DEV_HEADERS", None)
    ok = subprocess.run(
        [sys.executable, "-c", "import app.main"],
        cwd=str(REPO_ROOT), env=ok_env, capture_output=True, text=True, timeout=180,
    )
    assert ok.returncode == 0, ok.stderr[-800:]
