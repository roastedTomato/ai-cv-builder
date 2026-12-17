# AI 简历生成平台

本项目包含本地简历工作台，以及用于简历生成、事实来源校验和导出的 Python 命令行工具。

## 本地网页

在本机常规 MySQL 中创建持久数据库和项目专用账号，并按 [本地 MySQL 配置](docs/mysql-local-setup.md) 准备私有的 `.env`。首次使用时，在仓库根目录运行：

```sh
uv sync
(cd frontend && npm ci && npm run build)
bash scripts/run_local.sh
```

以后启动只需运行 `bash scripts/run_local.sh`，然后打开 [本地工作台](http://127.0.0.1:8000)。

## 环境

- Python 3.11 或更高版本
- LibreOffice（提供 `soffice`），用于 PDF 导出。程序会查找 PATH、常见 macOS 安装位置和 Codex 本机渲染器；也可用 `SOFFICE_PATH` 指定可执行文件
- OpenAI API key；ChatGPT 订阅本身不等同于 API 额度

安装依赖：

```sh
uv sync
```

配置 API：

```sh
export OPENAI_API_KEY="你的 API key"
export OPENAI_MODEL="gpt-5.5"  # 可按 API 账户可用模型覆盖
export SOFFICE_PATH="/Applications/LibreOffice.app/Contents/MacOS/soffice"  # 仅在自动发现失败时配置
```

API key 从进程环境读取。本地启动脚本可从未纳入 Git 的私有 `.env` 加载密钥。API 的计费与 ChatGPT 订阅分开。

## 常用命令

```sh
cvbuilder validate base fixtures/base-resume.sample.json
cvbuilder validate job fixtures/job-requirement.sample.json
cvbuilder validate generated fixtures/generated-resume.sample.json
cvbuilder match fixtures/base-resume.sample.json fixtures/job-requirement.sample.json
cvbuilder parse-job fixtures/job-requirement.sample.txt --id test-job-001 --output /tmp/job.json
cvbuilder generate fixtures/base-resume.sample.json /tmp/job.json --output /tmp/generated.json
cvbuilder make-templates
cvbuilder export /tmp/generated.json --template templates/template-01.docx --output /tmp/resume.docx
```

`cvbuilder demo` 会用虚构测试资料调用 API 完成招聘文本解析、匹配、生成和三套模板导出：

```sh
cvbuilder demo --output-dir sample_exports
```

每次模型请求使用 Responses API Structured Outputs，并设置 `store=false`；客户端重试次数限制为 1。生成结果还会在本地通过 JSON Schema、来源 ID、技能/证书原文、个人信息、机构、日期和数字断言检查。数字检查无法证明所有自然语言改写在语义上完全等同原文；用户确认仍是事实准确性的最终依据。

## 模板

`templates/` 中的模板使用 [统一占位符规范](docs/word-template-spec.md)。网页提供经典单栏、现代单栏、侧栏双栏和创意版四款模板（`template-04` 至 `template-07`），历史版本仍可使用原模板导出。第一阶段 CLI 演示使用 `template-01` 至 `template-03`。

## 测试与人工检查

```sh
python -m unittest discover -s tests -v
python scripts/create_render_samples.py --output-dir "$(mktemp -d)"
```

脚本为四款网页模板和三款历史模板分别生成短内容、长内容和空模块的 DOCX/PDF 样例，并输出文件路径。人工验收需打开生成的 PDF 或转成页面图，检查中文字体、换行、分页、重叠、截断和意外空白页，并检查导出文件是否残留占位符。

所有 fixture 均为虚构测试数据，见 [fixtures/README.md](fixtures/README.md)。
