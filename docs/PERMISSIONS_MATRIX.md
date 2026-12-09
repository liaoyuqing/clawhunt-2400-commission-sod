# 提成权限矩阵（9 权限点 × 5 角色）

取值说明：全部=all，本会所=site，仅本人=own，仅生效版本=effective，无=-

| 权限点 | 招商顾问 | 招商主管 | 运营主管/会所负责人 | 财务（只读） | 系统管理员 |
| --- | --- | --- | --- | --- | --- |
| commission.rule.read | effective | all | - | - | - |
| commission.rule.edit | - | all | - | - | - |
| commission.rule.approve | - | - | all | - | - |
| commission.record.read_own | own | - | - | - | - |
| commission.record.read_all | - | site | - | all | - |
| commission.adjust.request | - | site | - | - | - |
| commission.adjust.approve | - | - | all | - | - |
| commission.statement.manage | - | site | - | - | - |
| commission.statement.lock | - | - | - | all | - |
