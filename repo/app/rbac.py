"""提成权限点与默认角色映射的规范定义（单一事实源）。

权限点 9 个、角色 5 个；默认映射按工单 REQUIREMENT.md 的范围定义。
scope 取值：
  all       —— 全部/全组织
  site      —— 本会所(site)
  own       —— 仅本人
  effective —— 仅生效版本（用于 commission.rule.read）
  none      —— 无权限
"""
from __future__ import annotations

# 9 个提成权限点
PERMISSIONS: list[tuple[str, str]] = [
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

# 5 个角色（财务为只读角色，角色体系中新增）
ROLES: list[tuple[str, str]] = [
    ("sales_advisor", "招商顾问"),
    ("sales_supervisor", "招商主管"),
    ("ops_director", "运营主管/会所负责人"),
    ("finance", "财务（只读）"),
    ("sys_admin", "系统管理员"),
]

# 默认映射：角色 -> {权限点 -> scope}
DEFAULT_ROLE_PERMISSIONS: dict[str, dict[str, str]] = {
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

# scope 强弱排序（数字越大范围越宽）
SCOPE_RANK: dict[str, int] = {
    "none": 0,
    "effective": 1,
    "own": 2,
    "site": 3,
    "all": 4,
}


def permission_matrix() -> list[dict[str, str]]:
    """返回 9 权限点 × 5 角色的取值矩阵（用于 Markdown 与测试）。"""
    rows: list[dict[str, str]] = []
    for code, _label in PERMISSIONS:
        row = {"permission": code}
        for role, _rname in ROLES:
            row[role] = DEFAULT_ROLE_PERMISSIONS.get(role, {}).get(code, "-")
        rows.append(row)
    return rows
