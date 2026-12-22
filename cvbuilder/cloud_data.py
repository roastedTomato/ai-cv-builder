"""IAM-only Lambda entry point for user-scoped MySQL operations."""
from __future__ import annotations

import inspect
import json
import logging
import os
import uuid
from typing import Any

from .mysql_storage import MySQLStore

LOGGER = logging.getLogger("cvbuilder.cloud_data")
MAX_PAYLOAD_BYTES = 5 * 1024 * 1024

# Keep this list narrower than MySQLStore's full public surface.
OPERATIONS = frozenset({
    "load_resume", "save_resume", "delete_resume", "reset", "list_applications",
    "add_company", "rename_company", "delete_company", "add_job", "get_job",
    "update_job", "rename_job", "delete_job", "delete_version", "create_version",
    "save_resume_draft", "save_edited_version", "update_version", "create_interview",
    "get_interview", "list_interviews", "update_interview", "create_task",
    "get_task", "update_task",
})
SAFE_VALIDATION_MESSAGES = frozenset({
    "公司资料格式无效或内容过长", "官网请输入有效的 http 或 https 地址",
    "公司名称不能为空", "职位名称不能为空", "招聘要求不能为空", "职位修订号无效",
    "职位已被其他操作修改，请刷新后重试", "该岗位已生成 V1；请编辑现有版本创建新版。",
    "面试最多保存 12 道题", "面试记录过大，单条不能超过 350 KB", "面试更新字段无效",
    "面试错误信息无效", "面试状态已更新，请刷新后重试", "面试状态无效",
    "任务数据无效", "任务用户不匹配", "不可修改任务身份字段", "任务已被领取",
})


def handler(event: dict[str, Any], _context: Any) -> dict[str, Any]:
    if not isinstance(event, dict):
        return {"error": {"code": "invalid_request"}}
    uid, operation = event.get("user_id"), event.get("operation")
    args, kwargs = event.get("args"), event.get("kwargs")
    if (not isinstance(uid, str) or not uid.strip() or len(uid) > 128
            or not isinstance(operation, str) or operation not in OPERATIONS or not isinstance(args, list)
            or not isinstance(kwargs, dict) or not all(isinstance(key, str) for key in kwargs)):
        return {"error": {"code": "invalid_request"}}
    method = getattr(MySQLStore(uid), operation)
    try:
        inspect.signature(method).bind(*args, **kwargs)
    except TypeError:
        return {"error": {"code": "invalid_request"}}
    try:
        result = method(*args, **kwargs)
        response = {"result": result}
        encoded = json.dumps(response, ensure_ascii=False).encode("utf-8")
        if len(encoded) > MAX_PAYLOAD_BYTES:
            bucket = os.environ.get("CV_FILES_BUCKET")
            if not bucket:
                return {"error": {"code": "payload_too_large"}}
            import boto3
            key = f"internal-results/{uuid.uuid4().hex}.json"
            boto3.client("s3").put_object(Bucket=bucket, Key=key, Body=encoded, ContentType="application/json")
            return {"result_key": key}
        return response
    except KeyError:
        return {"error": {"code": "not_found"}}
    except ValueError as exc:
        message = str(exc)
        return {"error": {"code": "validation_error", "message": message if message in SAFE_VALIDATION_MESSAGES else "数据无效"}}
    except Exception as exc:
        LOGGER.error("MySQL operation failed operation=%s type=%s", operation, type(exc).__name__)
        return {"error": {"code": "internal_error"}}
