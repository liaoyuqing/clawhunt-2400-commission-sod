"""注册提成权限点、角色与默认映射，并建立业务表。

Revision ID: 0001_commission_permissions
Revises:
Create Date: 2026-12-09
"""
from __future__ import annotations

import uuid
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0001_commission_permissions"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ORG = uuid.uuid4()

PERMISSIONS = [
    ("commission.rule.read", "读取提成规则（仅生效版本）"),
    ("commission.rule.edit", "编辑提成规则"),
    ("commission.rule.approve", "审批提成规则"),
    ("commission.record.read_own", "读取本人提成金额"),
    ("commission.record.read_all", "读取本会所/全部提成金额"),
    ("commission.adjust.request", "申请提成调整"),
    ("commission.adjust.approve", "审批提成调整"),
    ("commission.statement.manage", "管理月结单"),
    ("commission.statement.lock", "锁定月结单"),
]

ROLES = [
    ("sales_advisor", "招商顾问"),
    ("sales_supervisor", "招商主管"),
    ("ops_director", "运营主管/会所负责人"),
    ("finance", "财务（只读）"),
    ("sys_admin", "系统管理员"),
]

MAPPINGS = {
    "sales_advisor": {
        "commission.rule.read": "effective",
        "commission.record.read_own": "own",
    },
    "sales_supervisor": {
        "commission.rule.read": "all",
        "commission.rule.edit": "all",
        "commission.record.read_all": "site",
        "commission.adjust.request": "site",
        "commission.statement.manage": "site",
    },
    "ops_director": {
        "commission.rule.approve": "all",
        "commission.adjust.approve": "all",
    },
    "finance": {
        "commission.record.read_all": "all",
        "commission.statement.lock": "all",
    },
    "sys_admin": {},
}


def _std_columns() -> list[sa.Column]:
    return [
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("org_id", sa.Uuid(), nullable=False),
        sa.Column("site_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    ]


def upgrade() -> None:
    op.create_table(
        "roles",
        *_std_columns(),
        sa.Column("code", sa.String(64), nullable=False, unique=True),
        sa.Column("name", sa.String(128), nullable=False),
    )
    op.create_table(
        "permissions",
        *_std_columns(),
        sa.Column("code", sa.String(128), nullable=False, unique=True),
        sa.Column("name", sa.String(200), nullable=False),
    )
    op.create_table(
        "role_permissions",
        *_std_columns(),
        sa.Column("role_code", sa.String(64), nullable=False),
        sa.Column("permission_code", sa.String(128), nullable=False),
        sa.Column("scope", sa.String(16), nullable=False, server_default="none"),
        sa.UniqueConstraint("role_code", "permission_code", name="uq_role_perm"),
    )
    op.create_table(
        "users",
        *_std_columns(),
        sa.Column("username", sa.String(64), nullable=False, unique=True),
        sa.Column("display_name", sa.String(128), nullable=False),
    )
    op.create_table(
        "user_roles",
        *_std_columns(),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("role_code", sa.String(64), nullable=False),
        sa.UniqueConstraint("user_id", "role_code", name="uq_user_role"),
    )
    op.create_table(
        "commission_rules",
        *_std_columns(),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
        sa.Column("rate_bps", sa.Integer(), nullable=False, server_default="500"),
        sa.Column("edited_by", sa.Uuid(), nullable=True),
        sa.Column("submitted_by", sa.Uuid(), nullable=True),
        sa.Column("approved_by", sa.Uuid(), nullable=True),
    )
    op.create_table(
        "commission_records",
        *_std_columns(),
        sa.Column("advisor_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("member_label", sa.String(128), nullable=False),
        sa.Column("amount_cents", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("month", sa.String(7), nullable=False),
    )
    op.create_table(
        "commission_adjustments",
        *_std_columns(),
        sa.Column("record_id", sa.Uuid(), sa.ForeignKey("commission_records.id"), nullable=True),
        sa.Column("member_label", sa.String(128), nullable=False),
        sa.Column("amount_cents", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("requested_by", sa.Uuid(), nullable=True),
        sa.Column("approved_by", sa.Uuid(), nullable=True),
    )
    op.create_table(
        "commission_statements",
        *_std_columns(),
        sa.Column("month", sa.String(7), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
        sa.Column("rule_editor_id", sa.Uuid(), nullable=True),
        sa.Column("locked_by", sa.Uuid(), nullable=True),
    )

    # 注册权限点
    perm_tbl = sa.table(
        "permissions",
        sa.column("id", sa.Uuid()),
        sa.column("org_id", sa.Uuid()),
        sa.column("code", sa.String()),
        sa.column("name", sa.String()),
    )
    op.bulk_insert(
        perm_tbl,
        [{"id": uuid.uuid4(), "org_id": ORG, "code": c, "name": n} for c, n in PERMISSIONS],
    )

    # 注册角色
    role_tbl = sa.table(
        "roles",
        sa.column("id", sa.Uuid()),
        sa.column("org_id", sa.Uuid()),
        sa.column("code", sa.String()),
        sa.column("name", sa.String()),
    )
    op.bulk_insert(
        role_tbl,
        [{"id": uuid.uuid4(), "org_id": ORG, "code": c, "name": n} for c, n in ROLES],
    )

    # 默认映射
    map_tbl = sa.table(
        "role_permissions",
        sa.column("id", sa.Uuid()),
        sa.column("org_id", sa.Uuid()),
        sa.column("role_code", sa.String()),
        sa.column("permission_code", sa.String()),
        sa.column("scope", sa.String()),
    )
    rows = []
    for role_code, perms in MAPPINGS.items():
        for perm_code, scope in perms.items():
            rows.append(
                {
                    "id": uuid.uuid4(),
                    "org_id": ORG,
                    "role_code": role_code,
                    "permission_code": perm_code,
                    "scope": scope,
                }
            )
    op.bulk_insert(map_tbl, rows)


def downgrade() -> None:
    for name in [
        "commission_statements",
        "commission_adjustments",
        "commission_records",
        "commission_rules",
        "user_roles",
        "users",
        "role_permissions",
        "permissions",
        "roles",
    ]:
        op.drop_table(name)
