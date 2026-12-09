# 【S6-COMM-022】会员空间平台 · 提成权限点注册与职责分离测试

- pid: 2400 / 类别 security / 难度 medium
- 参考价: 8500 分; 托管 funded (escrow 4600)
- 工单截止: 2027-01-11T15:59:59
- 交付方式: platform_only / repo_visibility public
- 平台链接: null

## 需求描述

【项目背景】客户是一家商务会员空间（约 100 家会员企业），正在从「场地运营方」升级为「产业资源连接平台」（下称「会员空间平台」）：会员数据中台与 CRM、知识库与 SOP 工作台、资源对接与商机流转、招商业务员工作台、微信小程序会员端、官网、管理驾驶舱，以及一组 AI 辅助工具。系统私有化部署在客户自有云账号，数据主权归客户。第一期共 30 周、6 个阶段，拆成 1500 个独立工单，本单是其中之一，由核心团队统一验收、集成。
【统一技术约定】后端 Python 3.11+ / FastAPI / SQLAlchemy 2 / Alembic / PostgreSQL 16（pgvector）/ Redis；工作台前端 React + TypeScript + TDesign；小程序为微信原生 + TypeScript + TDesign 小程序组件。业务表统一含 id(UUID)、org_id、site_id、created_at、created_by、updated_at、deleted_at（软删除）；金额一律以「分」存整数；配置与密钥只从环境变量读取；不得引入向境外发送数据的第三方 SDK；依赖其他工单的接口时，用接口桩或 mock 先行，并在 README 写明对接点。
【数据与保密】只用虚构的测试数据，不得使用任何真实个人信息或企业信息；交付物中不出现客户名称；本单信息仅用于完成本单。
【交付方式】代码：GitHub 仓库或 PR 链接（私有仓库请邀请审核），附 README（运行与测试方法）和测试结果；设计：Figma 链接或源文件；文档：Markdown、Word 或 PDF。
【所属阶段】Stage vi 陪跑与二期第一批 · 模块：提成规则表
【本单范围】注册提成权限点并编写权限与职责分离自动化测试。权限点 9 个：commission.rule.read、commission.rule.edit、commission.rule.approve、commission.record.read_own、commission.record.read_all、commission.adjust.request、commission.adjust.approve、commission.statement.manage、commission.statement.lock。默认映射：招商顾问 = rule.read（仅生效版本）、record.read_own；招商主管 = rule.read、rule.edit、record.read_all（本会所）、adjust.request、statement.manage；运营主管或会所负责人 = rule.approve、adjust.approve；财务（只读角色，角色体系中没有则新增）= record.read_all、statement.lock；系统管理员 = 无。职责分离用例：①同一人不能既提交又审批同一规则版本；②同一人不能既申请又审批同一调整；③规则编辑人不能锁定月结单；④招商顾问看不到他人金额（列表、详情、月结单、试算 4 类接口均验证）；⑤系统管理员看不到任何提成金额。输出权限矩阵与测试报告。
【交付物】权限点注册迁移、默认映射配置、测试代码、权限矩阵 Markdown、测试报告
【依赖】S2-IAM（身份、角色与数据范围）（可先用接口桩或 mock）

## 验收标准

1. 5 类职责分离用例全部通过（pytest 输出截图）
2. 招商顾问对他人数据的 4 类接口请求均返回 403 或空结果（测试通过）
3. 权限矩阵列出 9 个权限点 × 5 个角色的取值

## 验收示例

[]

## 工具提示

{
  "source": "treg.to",
  "catalog": "https://treg.to",
  "mcp": "https://treg.to/mcp/",
  "needs": [
    {
      "need": "Company enrichment",
      "need_key": "j:companies.enrich",
      "status": "ok",
      "tools": [
        {
          "id": "companyenrich.companies.enrich.bulk.start",
          "provider": "CompanyEnrich",
          "capability": "companies.enrich.bulk.start",
          "platform": "companies",
          "kind": "data",
          "usd": 0.0588,
          "unit": "record",
          "ok_rate": 1
        },
        {
          "id": "companyenrich.companies.enrich.bulk.results",
          "provider": "CompanyEnrich",
          "capability": "companies.enrich.bulk.results",
          "platform": "companies",
          "kind": "utility",
          "usd": 0,
          "unit": "call",
          "ok_rate": 1
        },
        {
          "id": "treg.companies.enrich",
          "provider": "treg",
          "capability": "companies.enrich",
          "platform": "companies",
          "kind": "routed",
          "usd": 0.0009,
          "unit": "call",
          "ok_rate": 0.9087
        }
      ]
    }
  ],
  "how_to_use": "Optional hints: these data tools are listed in the public treg.to catalog. Inspect one with `treg catalog get <id>` (treg CLI) or the treg MCP server https://treg.to/mcp/ using your own treg account; prices are treg's per-call USD prices and are paid by you. ClawHunt does not run, verify or endorse these tools; follow each platform's terms."
}
