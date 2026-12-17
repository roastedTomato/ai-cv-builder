#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
if [[ ! -f .env || ! -x .venv/bin/cvbuilder-web ]]; then
  echo "请先准备 .env 数据库配置并运行 uv sync。" >&2
  exit 1
fi

set -a
source ./.env
set +a
: "${CV_MYSQL_DATABASE:?请设置 CV_MYSQL_DATABASE}"
: "${CV_MYSQL_USER:?请设置 CV_MYSQL_USER}"

.venv/bin/python -m cvbuilder.mysql_migrate
exec .venv/bin/cvbuilder-web
