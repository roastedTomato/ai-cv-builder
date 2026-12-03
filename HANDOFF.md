# 第六阶段交接：移除悉尼测试站点 NAT Gateway

## 最终结果

- `cvbuilder-sydney-test` 的 API 和后台 Worker Lambda 已移出 VPC，通过 IAM 授权的同步调用访问私网 Data Lambda；Data Lambda 继续连接私有 RDS MySQL，并通过 Secrets Manager interface endpoint 读取数据库凭据。现有业务表、数据、Cognito、CloudFront 和 S3 保留。
- 第一轮部署保留 NAT，用户确认新架构的网页关键流程通过。第二轮 CloudFormation 变更集只删除 `NatGateway`、`NatElasticIp` 和 `PrivateDefaultRoute`；2026-12-04（新西兰时间）更新完成，堆栈为 `UPDATE_COMPLETE`、`RemoveNat=true`，原 NAT 状态为 `deleted`，原弹性公网 IP 已释放。用户确认删除后的网页复验通过。
- 阶段代码已推送至 GitHub 分支 `codex/stage6-remove-nat`，提交 `a900ff6`。部署配置包含 `RemoveNat=true` 和 Data Lambda 镜像仓库，避免后续部署意外恢复 NAT。

## 测试与验收结果

- 本地完整后端测试运行 187 项，其中 14 项因环境条件跳过，其余通过；前端 20 项测试、生产构建、`sam validate --lint` 和 `git diff --check` 通过。虚构测试库的 MySQL 集成测试 11 项通过。
- 云端只读检查：私网 Data Lambda 与 API 到数据库的调用均返回 200，站点返回 200，未登录 API 返回 401，数据 Lambda 告警为 `OK`。用户分别确认保留 NAT 和删除 NAT 后的网页手动验收通过。
- 最后一次 Cost Explorer 查询显示 `APS2-NatGateway-Hours` 在 12 月 1、2、3 日分别为 24、24、11 小时，12 月 4 日为 0 小时；全部仍标记为估算数据，且删除当天的用量尚未补齐。用户知悉账单延迟并同意先关闭阶段；正式账单更新后仍需核对 NAT 小时用量不再增长。

## 已知限制

- 账单可能补记删除前的小时用量；累计费用上升不代表 NAT 重新运行。继续在 Cost Explorer 按 `EC2 - Other` 和 `APS2-NatGateway-Hours` 核对最终用量。Secrets Manager endpoint、RDS、Lambda、S3、日志及 OpenAI API 仍会计费。
- 当前云端镜像构建自当时的工作区，其中另有未提交的千问试验代码；该试验默认未启用，且未包含在阶段六 GitHub 提交中。若要从 GitHub 精确复现当前镜像，需先单独处理该工作区差异。
- 预算提醒截图显示收件人 `0/1 email verified`；未验证前可能收不到通知。预算只提醒，不会自动停用资源。

## 下一阶段起点

- 在账单数据刷新后核对 NAT 小时用量，并处理预算通知邮箱验证。千问接入草案仍待单独确认，不属于本阶段交付。
