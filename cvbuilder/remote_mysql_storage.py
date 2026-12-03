"""MySQLStore-compatible client for the private data Lambda."""
from __future__ import annotations

import json
import os
import re
from typing import Any

from .cloud_data import OPERATIONS

MAX_PAYLOAD_BYTES = 5 * 1024 * 1024


class RemoteMySQLStore:
    def __init__(self, user_id: str, *, client: Any = None, s3_client: Any = None):
        if not isinstance(user_id, str) or not user_id.strip() or len(user_id) > 128:
            raise ValueError("用户 ID 无效")
        self.user_id = user_id
        if client is None:
            import boto3
            from botocore.config import Config
            client = boto3.client("lambda", config=Config(retries={"max_attempts": 0}, read_timeout=28))
        self._client = client
        self._s3_client = s3_client

    def __getattr__(self, operation: str):
        if operation not in OPERATIONS:
            raise AttributeError(operation)

        def call(*args: Any, **kwargs: Any) -> Any:
            function = os.environ.get("CV_DATA_FUNCTION")
            if not function:
                raise RuntimeError("数据库服务尚未配置")
            request = json.dumps({"user_id": self.user_id, "operation": operation,
                                  "args": args, "kwargs": kwargs}, ensure_ascii=False).encode("utf-8")
            if len(request) > MAX_PAYLOAD_BYTES:
                raise ValueError("数据过大，请缩小内容后重试")
            response = self._client.invoke(FunctionName=function, InvocationType="RequestResponse", Payload=request)
            if response.get("StatusCode") != 200 or response.get("FunctionError"):
                raise RuntimeError("数据库服务暂时不可用")
            body = response["Payload"].read(MAX_PAYLOAD_BYTES + 1)
            if len(body) > MAX_PAYLOAD_BYTES:
                raise RuntimeError("数据库服务返回数据过大")
            try:
                data = json.loads(body)
            except (ValueError, TypeError):
                raise RuntimeError("数据库服务暂时不可用") from None
            if not isinstance(data, dict):
                raise RuntimeError("数据库服务暂时不可用")
            if "result_key" in data:
                key = data["result_key"]
                if not isinstance(key, str) or not re.fullmatch(r"internal-results/[a-f0-9]{32}\.json", key):
                    raise RuntimeError("数据库服务暂时不可用")
                bucket = os.environ.get("CV_FILES_BUCKET")
                if not bucket:
                    raise RuntimeError("数据库服务暂时不可用")
                s3 = self._s3_client
                if s3 is None:
                    import boto3
                    s3 = self._s3_client = boto3.client("s3")
                try:
                    obj = s3.get_object(Bucket=bucket, Key=key)
                    with obj["Body"] as stream:
                        data = json.loads(stream.read())
                finally:
                    try:
                        s3.delete_object(Bucket=bucket, Key=key)
                    except Exception:
                        pass  # The bucket lifecycle removes abandoned results.
                if not isinstance(data, dict):
                    raise RuntimeError("数据库服务暂时不可用")
            if "error" in data:
                error = data["error"]
                code = error.get("code") if isinstance(error, dict) else None
                if code == "not_found":
                    raise KeyError(operation)
                if code == "validation_error":
                    raise ValueError(error.get("message", "数据无效"))
                if code == "payload_too_large":
                    raise ValueError("数据过大，请缩小内容后重试")
                raise RuntimeError("数据库服务暂时不可用")
            if "result" not in data:
                raise RuntimeError("数据库服务暂时不可用")
            result = data["result"]
            return tuple(result) if operation == "get_job" else result

        return call
