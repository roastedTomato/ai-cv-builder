# 第六阶段实施计划：无 NAT Gateway 的托管出网架构

> 本阶段沿用第五阶段已验收的产品行为和 MySQL 数据契约。用户已确认降费方向：外部请求与 AI 工作由 VPC 外 Lambda 执行，数据库访问留在 VPC 内；主 Agent 只准备代码和本地验证，由用户部署并云端手动验收。

## 1. 目标与边界

- 保留现有 CloudFront、S3、API Gateway、Cognito、Lambda、私有 RDS MySQL 及全部业务数据，不改变网页、API 的产品行为或八张业务表。
- 将公开 API Lambda 和后台任务 Lambda 移出 VPC，使其直接访问 OpenAI、Secrets Manager、S3 和 Lambda API。新增仅供这两个 Lambda 通过 IAM 调用的私网数据 Lambda，保持 RDS 不可公开访问。
- 私网数据 Lambda 只连接 RDS，并通过 Secrets Manager interface VPC endpoint 读取 RDS 密钥；继续使用现有 S3 gateway endpoint。不得建立公开的数据 Lambda URL、API Gateway 路由或通用 SQL 执行接口。
- 本阶段只准备和验证本地代码、模板、成本估算、部署与回退说明。主 Agent 不执行 AWS 部署，不在 AWS 测试，也不删除 NAT。用户手动部署并验收后，才可进行删除 NAT 的第二次部署。

## 2. 已确认的架构与接口

1. `cvbuilder.mysql_storage.MySQLStore` 仍是事务与用户隔离的唯一实现。新增 `cvbuilder.cloud_data` 作为受限 Lambda 入口：事件只接受非空 `user_id`、固定操作名及结构化参数；仅允许 API 与 Worker 的执行角色调用。每个操作映射到一个已知的 MySQLStore 公共方法，拒绝私有方法、任意 SQL 和未知参数。
2. 新增 `cvbuilder.remote_mysql_storage.RemoteMySQLStore(user_id)`，向现有云端 API 和 Worker 暴露同名、同参数、同返回值的业务方法；每次通过同步 Lambda Invoke 调用私网入口。开发本地测试时继续注入 `MySQLStore`，不改变本地网页的存储路径。
3. 内部调用保留 `KeyError`、`ValueError` 等业务错误语义；其他错误不把 SQL、密钥、简历或招聘内容写入日志或返回前端。单次同步调用的请求与响应必须显式检查 Lambda 6 MB 限制；超过限制时使用现有私有 S3 桶传递数据或返回明确错误，不能静默截断。
4. API Gateway 的 Cognito JWT 验证仍在公网 API 层完成。公网层从已验证令牌取得 `user_id`；私网数据 Lambda 只接受执行角色授权的 Invoke，不信任浏览器提交的用户 ID。并发版本、职位 revision、面试状态及任务领取继续由 MySQL 事务控制。
5. 第一轮部署保留 NAT 和默认路由，切换 API/Worker 到远程存储并新增私网数据 Lambda 与 Secrets Manager endpoint。只有用户验收所有功能和异常路径后，第二轮模板变更才移除 NAT Gateway、EIP 和私有子网默认 NAT 路由。两轮变更集均须核对不会替换 RDS、Cognito、S3 桶或删除用户数据。

## 3. 实施任务

### 任务 1：固定内部存储调用契约

- 文件：`cvbuilder/mysql_storage.py`（只读参照）、新增 `cvbuilder/cloud_data.py`、`tests/test_cloud_data.py`。
- 先写虚构数据测试，覆盖允许的方法、参数校验、两用户隔离、未知操作、伪造身份、异常映射和敏感信息不泄露；确认测试先失败。
- 实现固定操作表和 Lambda handler；复用 `MySQLStore`，不新增第二套 SQL 或表。执行专属测试。

### 任务 2：公网存储代理和调用方

- 文件：新增 `cvbuilder/remote_mysql_storage.py`，修改 `cvbuilder/cloud.py`、`cvbuilder/cloud_tasks.py`，对应 `tests/test_cloud_api.py`、`tests/test_cloud_tasks.py`、`tests/test_cloud_mysql.py`。
- 先写测试覆盖代理返回值、业务异常、Lambda FunctionError、超时、载荷边界和 API/Worker 身份传递；确认测试先失败。
- API/Worker 使用 `RemoteMySQLStore`；保留本地依赖注入能力和现有前端接口；运行云端入口与后台任务测试。

### 任务 3：双阶段部署模板和费用核算

- 文件：`infra/template.yaml`、`infra/cost_estimate.py`、`tests/test_cloud_infra.py`、`docs/cloud-deployment.md`。
- 先写模板测试：私网数据 Lambda 有 VPC 配置，公网 API/Worker 无 VPC 配置，IAM Invoke 仅指向数据 Lambda，Secrets Manager endpoint 开启私有 DNS，S3 gateway endpoint 保留；第一阶段保留 NAT。
- 核对悉尼区 endpoint 按可用区的当前价格、数据处理费及 Lambda 额外调用成本，给出与现状同口径的月费及净节省范围。若净节省不明显，停止删除 NAT 方案并报告用户。
- 第二阶段删除 NAT 的模板变更须明确停点；不可在尚未完成用户云端验收时将无 NAT 模板作为默认部署。

### 任务 4：本地集成与交付

- 运行后端相关测试、全量测试、前端测试与构建、`sam validate --lint`、`git diff --check`。使用虚构测试库核对并发、两用户隔离、任务失败恢复、导出及接口契约；不使用真实简历。
- 主 Agent 检查实际代码与变更集说明，不覆盖用户已有修改。交付第一轮部署、验收清单、第二轮移除 NAT、回退说明以及更新后的费用表。
- 用户执行两轮 AWS 部署和云端手动验收；第一轮验收未通过时保留 NAT 并修复。第二轮删除 NAT 后再次验收关键流程，发现故障按说明恢复 NAT 路由。

## 4. 验收标准

1. 本地自动化证明 API、后台任务与私网数据入口保持原有业务行为、事务错误语义和用户隔离；未知内部操作与非法调用被拒绝。
2. 私网 RDS 始终不可公开访问；公开 API/Worker 可访问外部服务，数据 Lambda 只需私网 RDS 和 Secrets Manager endpoint；无密钥或个人资料泄漏到日志及错误响应。
3. 费用估算包含 endpoint 按可用区计费、Lambda 调用、S3/ECR 等现有费用、税与 OpenAI API 的边界，并与原 NAT 固定费用比较。
4. 用户确认第一轮部署的登录、基础简历、职位版本、文字面试、上传、AI 生成、Word/PDF 导出和失败恢复均通过后，才能执行删除 NAT 的第二轮部署。
5. 用户确认第二轮部署后关键流程仍通过，并核对账单中 NAT Gateway 小时费用停止增长后，才更新 `HANDOFF.md` 宣布阶段完成。

## 5. 停点与限制

- 本计划经用户确认后冻结；执行中若需改变 MySQL、产品行为或上述网络分工，先说明原因与影响并取得用户确认。
- 主 Agent 不执行 AWS 变更或云端测试。当前 NAT 在用户完成第二轮部署前继续计费。
