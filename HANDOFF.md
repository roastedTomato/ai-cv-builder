# 项目交接

## 当前运行状态

- 悉尼 AWS 测试站已下线。CloudFormation 栈 `cvbuilder-sydney-test` 于 2026-12-06（新西兰时间）完成删除，测试用 RDS 实例也已删除。最终 RDS 快照于 2026-12-17 永久删除，AWS 复查返回 `DBSnapshotNotFound`。
- 日常使用本机常规 MySQL 的持久数据库 `cvbuilder`。数据由 MySQL 保存在 `/usr/local/mysql/data/`，项目使用专用账号 `cvbuilder_app`。旧临时验收库确认无业务数据后已删除。
- AI 功能继续使用 OpenAI API，千问接入暂缓。
- 已在 `main` 上用正式脚本重新启动，核对首页、前端资源、简历和职位接口均返回 HTTP 200，并确认连接的是持久库 `cvbuilder`。

## 启动本地工作台

打开已配置好私有 `.env` 的 `main` 工作区，在仓库根目录运行：

```sh
bash scripts/run_local.sh
```

然后打开 [本地工作台](http://127.0.0.1:8000)。脚本会加载本地连接配置、执行待应用的数据库迁移并启动网页。首次在新检出运行时，按 [README 的本地网页说明](README.md#本地网页) 安装依赖、构建前端，并参考 [本地 MySQL 配置](docs/mysql-local-setup.md) 准备 `.env`。日常启动使用项目专用账号，无需 MySQL 管理员密码。

## AWS 降费阶段记录

- 原悉尼测试站的 API 和后台 Worker Lambda 移出 VPC，通过 IAM 授权的同步调用访问私网 Data Lambda。Data Lambda 连接私有 RDS，并通过 Secrets Manager interface endpoint 读取凭据。
- 保留 NAT 的第一轮部署通过网页验收。第二轮于 2026-12-04（新西兰时间）删除 `NatGateway`、`NatElasticIp` 和 `PrivateDefaultRoute`，随后通过网页复验。阶段代码已合并至 `main`，主要提交为 `a900ff6`。
- 阶段验收运行后端测试 187 项，其中 14 项因环境条件跳过，其余通过。前端 20 项测试、生产构建、`sam validate --lint` 和 `git diff --check` 均通过，虚构测试库的 MySQL 集成测试 11 项通过。
- AWS 账单可能补记下线前的用量。同账号其他项目的资源和费用与本项目分别核对。
