# 第六阶段：悉尼测试站点无 NAT 部署

本说明只用于 `cvbuilder-sydney-test` 的测试环境。保留现有私有 RDS MySQL、数据、Cognito、CloudFront、API Gateway、S3、OpenAI 密钥及 MySQL 迁移历史。旧 DynamoDB 数据不会恢复。只使用明确标记的虚构测试账号和资料。部署和云端验收由用户执行，主 Agent 不操作 AWS。

## 架构与费用

公开 API Lambda 和 AI 后台 Lambda 不再加入 VPC；它们经 AWS Lambda 的默认网络访问 OpenAI、S3、Secrets Manager 和 Lambda API，并通过 IAM 限定的同步 Invoke 调用新的 `DataFunction`。数据 Lambda 和建表 Lambda 仍在私有子网，仅连接私有 RDS 和 Secrets Manager interface endpoint；S3 gateway endpoint 保留。数据库保持 `PubliclyAccessible: false`，数据 Lambda 没有公开事件、URL 或 API 路由。

数据库操作现在多一次同步 Lambda 调用；超过内部 5 MB 响应上限时，结果暂存到现有私有 S3 桶供调用方读取并清理。若请求本身过大、私网函数超时或临时存储失败，调用方会收到错误。第一轮验收应特别检查页面保存、并发编辑和较长的虚构测试简历；不要在未验证这些路径时移除 NAT。

按悉尼区 730 小时/月估算，未扣账号抵扣、未含税与独立计费的 OpenAI API：

| 固定资源 | 费率或用量 | 每月 |
| --- | ---: | ---: |
| RDS MySQL `db.t4g.micro` | US$0.025/小时 | US$18.25 |
| RDS gp3 20 GB | US$0.138/GB 月 | US$2.76 |
| Secrets Manager interface endpoint，两个可用区 | US$0.013/小时/区 | US$18.98 |
| 第一轮额外保留的 NAT Gateway | US$0.059/小时 | US$43.07 |
| 第一轮额外保留的 NAT 公网 IPv4 | US$0.005/小时 | US$3.65 |

第一轮重叠运行的固定部分约 **US$86.71/月**；第二轮移除 NAT 后约 **US$39.99/月**。包含 Lambda、额外数据 Lambda 调用、API Gateway、S3、CloudFront、CloudWatch、Secrets Manager、ECR 等低用量规划值后，执行 `python3 infra/cost_estimate.py` 得到第一轮 **US$88.67–95.71/月**，第二轮 **US$41.95–48.99/月**。固定部分相较原 NAT 架构每月减少约 **US$27.74**。这是低流量测试站点的规划区间，不是封顶费；endpoint 还按流量收取约 US$0.01/GB 起，额外 Lambda 调用、跨可用区流量、备份、CPU 突发、税和 OpenAI API 可能增加费用。费率来源为 AWS Price List（RDS、NAT、gp3 于 2026-11-23，endpoint 于 2026-12-04）；部署前复核 [RDS 定价](https://aws.amazon.com/rds/mysql/pricing/)、[VPC/NAT 定价](https://aws.amazon.com/vpc/pricing/)和 [PrivateLink 定价](https://aws.amazon.com/privatelink/pricing/)。现有 US$100/月预算仅提醒，不会停机。

<a id="构建部署和建表"></a>

## 第一轮：保留 NAT，切换调用路径

需要 AWS CLI、SAM CLI、Docker、Node.js 24+、Python 3.11+ 和目标账号的部署权限。先确认本地测试与 `sam validate --lint --template-file infra/template.yaml` 通过，检查 `aws sts get-caller-identity` 是预期账号。在仓库根目录执行：

```sh
sam build --template-file infra/template.yaml
sam deploy --guided --stack-name cvbuilder-sydney-test --region ap-southeast-2 --capabilities CAPABILITY_IAM
```

沿用现有 `BillingEmail`、`CognitoDomainPrefix`；把新增的 **`RemoveNat` 保持为 `false`**。确认变更集仅新增数据 Lambda、Secrets Manager endpoint 等资源，并修改 API、Worker 和 Migrator；**若 RDS、Cognito、两个 S3 桶或密钥要被替换或删除，取消部署**。此轮 NAT、EIP 和私有子网默认路由必须保留。已有数据库不需要重建或重新执行已应用迁移；仅有新迁移时按迁移版本说明执行。

部署后由用户用虚构测试数据验证：登录和两个用户隔离；基础简历、公司职位和版本；面试的题目、草稿、提交及失败恢复；上传 DOCX/DOC/PDF、AI 生成和 DOCX/PDF 导出；刷新和并发编辑；CloudWatch 无密钥、简历正文或面试答案。检查 `DataErrorAlarm`、`DataFailureAlarm`、`ApiErrorAlarm`、`WorkerErrorAlarm` 未触发，私网数据 Lambda 能读密钥并连接 RDS，公网 Worker 能访问 OpenAI。实际渲染并检查导出的 Word 和 PDF：中文字体、换行、分页、重叠、截断和残留占位符均须核对。

第一轮未通过时，保持 `RemoveNat=false`，不要删除 NAT。可将 API/Worker 的代码和模板恢复到已验收的第五阶段版本；保留数据库与两桶数据。确认功能恢复后分析问题。

## 第二轮：删除 NAT

**只有用户确认第一轮所有关键流程通过后**，再次运行 `sam deploy --guided`，保留其他参数原值并将 `RemoveNat` 设为 `true`。仔细核对变更集：只应删除 `NatGateway`、`NatElasticIp` 和 `PrivateDefaultRoute`，不应替换或删除 RDS、Cognito、S3 或 Secrets Manager endpoint。部署后重新验证登录、数据读写、AI 生成、面试、上传与导出，并在后续账单中确认 NAT Gateway 小时和公网 IPv4 费用停止增长；账单有刷新延迟。

第二轮若出现出网故障，将 `RemoveNat` 改回 `false` 并重新部署。CloudFormation 会创建**新的** NAT Gateway 和公网 IPv4，恢复可能需要数分钟；不要依赖原公网 IP 不变。排障时检查新路由、Secrets Manager endpoint 的私有 DNS 与安全组、DataFunction 的 IAM Invoke 和 RDS 私网连通性。不要在控制台手动删除堆栈管理的 NAT。

## 测试环境清理

未来若要删除整个测试环境，先确认数据库、快照、临时文件和静态站点是否需要保留。堆栈删除会给 RDS 创建最终快照，OpenAISecret 继续 Retain；两者需随后单独核对和清理。还需核对 ECR 镜像、日志、endpoint 和预算，避免留下持续费用。
