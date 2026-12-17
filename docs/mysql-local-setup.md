# 本地 MySQL 运行说明

本项目使用 MySQL 8.4 的独立数据库。首次运行前，在本机 MySQL 中创建一个空库和具有该库读写权限的专用账号；不要将密码写入仓库、命令行历史或测试输出。设置下表中的连接环境变量后，按编号应用尚未执行的迁移（可重复运行）：

```sh
.venv/bin/python -m cvbuilder.mysql_migrate
```

本地网页进程从以下环境变量读取连接信息：

| 变量 | 用途 |
| --- | --- |
| `CV_MYSQL_DATABASE` | 数据库名 |
| `CV_MYSQL_USER` | 数据库账号 |
| `CV_MYSQL_PASSWORD` | 数据库密码 |
| `CV_MYSQL_HOST` | TCP 主机；本地默认 `127.0.0.1` |
| `CV_MYSQL_PORT` | TCP 端口；默认 `3306` |
| `CV_MYSQL_SOCKET` | 可选的本机 Unix socket；设置后优先使用它 |

本地网页使用固定的本地用户标识；它仅监听回环地址，不提供多用户登录。未来云端入口必须从已验证的登录身份取得用户 ID。

日常使用时，把连接变量和 `OPENAI_API_KEY` 保存到仓库根目录的私有 `.env`，文件权限设为 `600`。例如，使用常规 MySQL 的 Unix socket 时，数据库名可设为 `cvbuilder`，账号为 `cvbuilder_app`，socket 为 `/tmp/mysql.sock`。从仓库根目录运行 `bash scripts/run_local.sh`，脚本会加载 `.env`、应用待执行的迁移并启动网页。

直接运行 `.venv/bin/cvbuilder-web` 时，需先在同一个终端设置环境变量，网页进程本身不读取 `.env`。若缺少配置或 MySQL 未启动，页面 API 会返回 `database_unavailable`。

`bash scripts/run_local_acceptance.sh` 仅供虚构数据验收。它启动独立的 MySQL 实例，数据目录位于 `/private/tmp/cvbuilder-local-acceptance-<UID>`，不适合长期保留记录。

清空旧 JSON 后，MySQL 从空库开始。旧文件不会被自动读取或导入。每次调整表结构，应增加编号迁移文件并在虚构测试数据库中先验证。
