"""SQLAlchemy 2.0 ORM 模型。

业务表统一含 id(UUID)/org_id/site_id/created_at/created_by/updated_at/deleted_at。
金额一律以「分」存整数。
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Uuid, UniqueConstraint, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def new_uuid() -> uuid.UUID:
    return uuid.uuid4()


class Base(DeclarativeBase):
    pass


class StdColumns:
    """统一业务列。"""

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    org_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, default=new_uuid)
    site_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Role(StdColumns, Base):
    __tablename__ = "roles"
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)


class Permission(StdColumns, Base):
    __tablename__ = "permissions"
    code: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)


class RolePermission(StdColumns, Base):
    __tablename__ = "role_permissions"
    __table_args__ = (UniqueConstraint("role_code", "permission_code", name="uq_role_perm"),)
    role_code: Mapped[str] = mapped_column(String(64), nullable=False)
    permission_code: Mapped[str] = mapped_column(String(128), nullable=False)
    scope: Mapped[str] = mapped_column(String(16), nullable=False, default="none")


class User(StdColumns, Base):
    __tablename__ = "users"
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(128), nullable=False)


class UserRole(StdColumns, Base):
    __tablename__ = "user_roles"
    __table_args__ = (UniqueConstraint("user_id", "role_code", name="uq_user_role"),)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), nullable=False)
    role_code: Mapped[str] = mapped_column(String(64), nullable=False)


class CommissionRule(StdColumns, Base):
    __tablename__ = "commission_rules"
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")  # draft/pending/effective
    rate_bps: Mapped[int] = mapped_column(Integer, nullable=False, default=500)  # 提成基点 500=5%
    edited_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    submitted_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    approved_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)


class CommissionAdjustment(StdColumns, Base):
    __tablename__ = "commission_adjustments"
    record_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("commission_records.id"), nullable=True)
    member_label: Mapped[str] = mapped_column(String(128), nullable=False)
    amount_cents: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    requested_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    approved_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)


class CommissionRecord(StdColumns, Base):
    __tablename__ = "commission_records"
    advisor_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), nullable=False)
    member_label: Mapped[str] = mapped_column(String(128), nullable=False)
    amount_cents: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    month: Mapped[str] = mapped_column(String(7), nullable=False)  # YYYY-MM


class CommissionStatement(StdColumns, Base):
    __tablename__ = "commission_statements"
    month: Mapped[str] = mapped_column(String(7), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft")  # draft/locked
    rule_editor_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    locked_by: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
