"""请求主体（Principal）、权限判定与依赖注入。

本工单聚焦「权限点注册与职责分离」，S2-IAM 尚未落地：
身份与角色通过请求头桩接口提供（X-User-Id / X-Roles），
真实环境下由 S2-IAM 中间件注入 Principal，对接点见 README「对接点」。
"""
from __future__ import annotations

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


def get_principal(request: Request) -> Principal:
    """桩：从请求头解析身份与角色（S2-IAM 注入点）。"""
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
