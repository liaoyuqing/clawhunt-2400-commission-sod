"""从 app.rbac 生成权限矩阵 Markdown（docs/PERMISSIONS_MATRIX.md）。"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.rbac import PERMISSIONS, ROLES, permission_matrix  # noqa: E402

LEGEND = {
    "all": "全部",
    "site": "本会所",
    "own": "仅本人",
    "effective": "仅生效版本",
    "-": "无",
}


def main() -> None:
    rows = permission_matrix()
    role_names = dict(ROLES)
    header = "| 权限点 | " + " | ".join(role_names[r] for r, _ in ROLES) + " |"
    sep = "| --- | " + " | ".join("---" for _ in ROLES) + " |"
    lines = [
        "# 提成权限矩阵（9 权限点 × 5 角色）",
        "",
        "取值说明：全部=all，本会所=site，仅本人=own，仅生效版本=effective，无=-",
        "",
        header,
        sep,
    ]
    for row in rows:
        cells = [row["permission"]] + [row[r] for r, _ in ROLES]
        lines.append("| " + " | ".join(cells) + " |")
    out = Path(__file__).resolve().parents[1] / "docs" / "PERMISSIONS_MATRIX.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {out} ({len(rows)} rows x {len(ROLES)} roles)")


if __name__ == "__main__":
    main()
