# AI 简历生成平台

本项目包含本地简历工作台，以及用于简历生成、事实来源校验和导出的 Python 命令行工具。

## 本地网页

在本机常规 MySQL 中创建持久数据库和项目专用账号，并按 [本地 MySQL 配置](docs/mysql-local-setup.md) 准备私有的 `.env`。首次使用时，在仓库根目录运行：

```sh
uv sync
uv run python -m playwright install chromium --only-shell
(cd frontend && npm ci && npm run build)
bash scripts/run_local.sh
```

以后启动只需运行 `bash scripts/run_local.sh`，然后打开 [本地工作台](http://127.0.0.1:8000)。

## 环境

- Python 3.11 或更高版本
- 网页 PDF 使用 Playwright Chromium；LibreOffice（`soffice`）继续用于读取旧 DOC 文件及第一阶段 CLI 的 DOCX/PDF 导出，可用 `SOFFICE_PATH` 指定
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

网页改为 A4 单栏／双栏区块编辑器，默认单栏，只导出 PDF。直接在简历画布上悬停区块并拖动 ⠿ 手柄排序或跨栏，蓝色插入线标示位置；点击简历上的姓名、联系方式、公司职位、日期或正文直接就地编辑，画布提供经历和要点的添加／删除操作。右侧只调整字体、字号、背景、间距、标题编号、分割线等排版样式，并保留移动、隐藏／恢复按钮；空模块可在画布添加内容。个人信息固定顶部，仅手柄触发拖动。支持保存草稿、覆盖当前版本及另存新版本。导出包含未保存修改，不会自动覆盖正式版本。

旧模板读取时转换：template-06 为双栏，其余为单栏；旧纸张宽度转换为 A4 默认页边距，保留内容和有效配色，用户保存前不改写数据库，不保证旧版逐像素还原。`templates/` 中的 DOCX 与 [占位符规范](docs/word-template-spec.md) 继续服务 CLI，第一阶段 CLI 演示使用 template-01 至 template-03。

两栏各自续页、背景延续，较长经历和要点可跨页；姓名和联系方式只在首页。PDF 文字可选择、搜索和复制，但不同阅读器或招聘系统可能重新排列提取顺序，不承诺所有系统兼容。每份导出上限 30 页、快照 512 KiB、60 秒，每进程最多 2 个并发。导出仅访问本次临时本地打印入口、构建文件和字体，不发送至外部 PDF 服务；缺少字体或 Chromium 时明确报错。

本地字体随应用提供，均按随附 SIL Open Font License 1.1 分发和嵌入：

- [Noto Sans SC 官方来源](https://github.com/google/fonts/tree/main/ofl/notosanssc)，文件 `web/static/fonts/NotoSansSC.ttf`，许可 `NotoSansSC-OFL.txt`。
- [Noto Serif SC 官方来源](https://github.com/google/fonts/tree/main/ofl/notoserifsc)，文件 `web/static/fonts/NotoSerifSC.ttf`，许可 `NotoSerifSC-OFL.txt`。

修改前端后运行 `npm --prefix frontend run build`。本轮开发以 main 工作目录为准，保留 `scripts/run_local.sh` 自动加载私有 `.env` 的原有行为；从该目录运行启动脚本，避免启动其他工作树的旧代码。云端仅同步格式和任务快照契约，本阶段未部署或验收 Chromium 云端运行环境。

## 测试与人工检查

```sh
python -m unittest discover -s tests -v
python scripts/create_render_samples.py --output-dir "$(mktemp -d)"
```

脚本为四款网页模板和三款历史模板分别生成短内容、长内容和空模块的 DOCX/PDF 样例，并输出文件路径。人工验收需打开生成的 PDF 或转成页面图，检查中文字体、换行、分页、重叠、截断和意外空白页，并检查导出文件是否残留占位符。

所有 fixture 均为虚构测试数据，见 [fixtures/README.md](fixtures/README.md)。

第七阶段按用户要求不新增、修改或运行自动化测试。既有四模板／网页 Word 导出相关预期已过时，未声称通过。上方样例脚本继续用于 CLI 的 DOCX 模板，不用于新网页 PDF；新网页输出须以虚构数据人工逐页检查，人工检查不等同完整回归保障。
