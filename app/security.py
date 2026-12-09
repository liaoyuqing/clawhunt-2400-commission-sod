"""请求主体（Principal）、权限判定与依赖注入。

本工单聚焦「权限点注册与职责分离」，S2-IAM 尚未落地：
身份与角色通过请求头桩接口提供（X-User-Id / X-Roles），但该桩默认关闭，
仅当 AUTH_DEV_HEADERS=1 或 APP_ENV=test 时接受请求头；生产环境必须由 S2-IAM
中间件注入 Principal，对接点见 README「对接点」。关闭时带请求头一律 401，杜绝伪造 X-Roles 提权。
"""
from __future__ import annotations

import os
import uuid
from dataclasses import dataclass, field

from fastapi import Depends, HTTPException, Request

from .rbac import DEFAULT_ROLE_PERMISSIONS, SCOPE_RANK


@dataclass
class Principal:
    user_id: uuid.UUID
    username: str
    roles: list[str] = field(default_factory=list)
    site_id: uuid.UUID | None = None

    def grant(self, permission: str) -> str:
        """返回该权限点在本主体所有角色中取得的最宽 scope（无则 none）。"""
        best = "none"
        for role in self.roles:
            scope = DEFAULT_ROLE_PERMISSIONS.get(role, {}).get(permission)
            if scope and SCOPE_RANK.get(scope, 0) > SCOPE_RANK.get(best, 0):
                best = scope
        return best

    def has(self, permission: str) -> bool:
        return self.grant(permission) != "none"


def _parse_roles(raw: str | None) -> list[str]:
    if not raw:
        return []
    return [r.strip() for r in raw.split(",") if r.strip()]


def _dev_headers_enabled() -> bool:
    """开发/测试用请求头身份是否显式开启。

    仅当 AUTH_DEV_HEADERS=1 或 APP_ENV=test 时才接受 X-User-Id/X-Roles/X-Site-Id。
    生产环境必须关闭，由 S2-IAM 中间件注入 Principal；关闭时忽略这些请求头并返回 401，
    从而不能通过伪造 X-Roles 提权。
    """
    return os.environ.get("AUTH_DEV_HEADERS") == "1" or os.environ.get("APP_ENV") == "test"


def get_principal(request: Request) -> Principal:
    """桩：仅在 dev/test 显式开启时从请求头解析身份与角色（S2-IAM 注入点）。

    未开启时（生产默认）忽略请求头并返回 401，防止伪造 X-Roles 提权。
    """
    if not _dev_headers_enabled():
        raise HTTPException(
            status_code=401,
            detail="身份未由 IAM 注入：生产环境须由 S2-IAM 中间件提供身份；开发请求头默认关闭（需 AUTH_DEV_HEADERS=1 或 APP_ENV=test）",
        )
    uid = request.headers.get("X-User-Id")
    uname = request.headers.get("X-Username", "user")
    roles = _parse_roles(request.headers.get("X-Roles"))
    site = request.headers.get("X-Site-Id")
    if uid:
        try:
            user_id = uuid.UUID(uid)
        except ValueError:
            raise HTTPException(status_code=400, detail="X-User-Id 必须是 UUID")
    else:
        # 未提供身份时视为无角色匿名主体
        user_id = uuid.uuid4()
    site_id = None
    if site:
        try:
            site_id = uuid.UUID(site)
        except ValueError:
            site_id = None
    return Principal(user_id=user_id, username=uname, roles=roles, site_id=site_id)


def require_permission(permission: str):
    """生成一个权限依赖：缺少权限点返回 403。"""

    def _dep(principal: Principal = Depends(get_principal)) -> Principal:
        if not principal.has(permission):
            raise HTTPException(status_code=403, detail=f"缺少权限点: {permission}")
        return principal

    return _dep


def require_scope(permission: str, minimum: str = "all"):
    """要求某权限点达到至少 minimum 的 scope。"""

    def _dep(principal: Principal = Depends(get_principal)) -> Principal:
        scope = principal.grant(permission)
        if SCOPE_RANK.get(scope, 0) < SCOPE_RANK.get(minimum, 0):
            raise HTTPException(status_code=403, detail=f"权限点 {permission} 范围不足: 需要 {minimum}")
        return principal

    return _dep
