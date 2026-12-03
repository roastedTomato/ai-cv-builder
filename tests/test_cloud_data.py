"""Private data Lambda contract; all records are fictional test data."""
import io
import json
import os
import unittest
from unittest.mock import patch

from cvbuilder import cloud_data, remote_mysql_storage


class FakeStore:
    def __init__(self, user_id):
        self.user_id = user_id

    def get_job(self, job_id):
        if job_id == "missing":
            raise KeyError(job_id)
        return {"id": "fictional-company"}, {"id": job_id, "owner": self.user_id}

    def update_job(self, job_id, title, job_text, expected_revision):
        if expected_revision != 0:
            raise ValueError("职位已被其他操作修改，请刷新后重试")
        return {"id": job_id, "title": title, "job_text": job_text}

    def save_resume(self, resume):
        return None


class FakeLambda:
    def invoke(self, **kwargs):
        request = json.loads(kwargs["Payload"])
        response = cloud_data.handler(request, None)
        return {"StatusCode": 200, "Payload": io.BytesIO(json.dumps(response).encode())}


class FakeS3:
    def __init__(self):
        self.objects = {}

    def put_object(self, Bucket, Key, Body, ContentType):
        self.objects[(Bucket, Key)] = Body

    def get_object(self, Bucket, Key):
        return {"Body": io.BytesIO(self.objects[(Bucket, Key)])}

    def delete_object(self, Bucket, Key):
        self.objects.pop((Bucket, Key), None)


class CloudDataTests(unittest.TestCase):
    def test_allowlisted_method_and_user_scope(self):
        with patch.object(cloud_data, "MySQLStore", FakeStore):
            first = cloud_data.handler({"user_id": "fictional-a", "operation": "get_job", "args": ["job-1"], "kwargs": {}}, None)
            second = cloud_data.handler({"user_id": "fictional-b", "operation": "get_job", "args": ["job-1"], "kwargs": {}}, None)
        self.assertEqual(first["result"][1]["owner"], "fictional-a")
        self.assertEqual(second["result"][1]["owner"], "fictional-b")

    def test_rejects_unknown_operation_and_bad_arguments(self):
        with patch.object(cloud_data, "MySQLStore", FakeStore):
            for operation in ("_connect", "reset_everything", "__getattribute__", ["get_job"]):
                response = cloud_data.handler({"user_id": "fictional-a", "operation": operation, "args": [], "kwargs": {}}, None)
                self.assertEqual(response["error"]["code"], "invalid_request")
            response = cloud_data.handler({"user_id": "fictional-a", "operation": "get_job", "args": [], "kwargs": {}}, None)
            self.assertEqual(response["error"]["code"], "invalid_request")
            response = cloud_data.handler({"user_id": "fictional-a", "operation": "get_job", "args": ["job-1"], "kwargs": {"bad": 1}}, None)
            self.assertEqual(response["error"]["code"], "invalid_request")

    def test_rejects_missing_or_non_string_user_id(self):
        with patch.object(cloud_data, "MySQLStore", FakeStore):
            for uid in (None, "", 7, "x" * 129):
                response = cloud_data.handler({"user_id": uid, "operation": "get_job", "args": ["job-1"], "kwargs": {}}, None)
                self.assertEqual(response["error"]["code"], "invalid_request")

    def test_business_errors_round_trip_without_exposing_missing_id(self):
        with patch.object(cloud_data, "MySQLStore", FakeStore), patch.dict(os.environ, {"CV_DATA_FUNCTION": "fictional-data-function"}):
            store = remote_mysql_storage.RemoteMySQLStore("fictional-a", client=FakeLambda())
            with self.assertRaises(KeyError):
                store.get_job("missing")
            with self.assertRaisesRegex(ValueError, "请刷新后重试"):
                store.update_job("job-1", "虚构职位", "虚构要求", 1)

    def test_unexpected_database_error_is_sanitized(self):
        class BrokenStore(FakeStore):
            def get_job(self, job_id):
                raise RuntimeError("private-password-and-resume")

        with patch.object(cloud_data, "MySQLStore", BrokenStore), self.assertLogs("cvbuilder.cloud_data", "ERROR") as logs:
            result = cloud_data.handler({"user_id": "fictional-a", "operation": "get_job", "args": ["job-1"], "kwargs": {}}, None)
        self.assertEqual(result, {"error": {"code": "internal_error"}})
        self.assertNotIn("private-password-and-resume", " ".join(logs.output))

    def test_unrecognized_validation_error_does_not_echo_private_input(self):
        class BrokenStore(FakeStore):
            def update_job(self, job_id, title, job_text, expected_revision):
                raise ValueError("private-resume-content")

        with patch.object(cloud_data, "MySQLStore", BrokenStore):
            result = cloud_data.handler({"user_id": "fictional-a", "operation": "update_job",
                                         "args": ["job-1", "虚构职位", "虚构要求", 0], "kwargs": {}}, None)
        self.assertEqual(result, {"error": {"code": "validation_error", "message": "数据无效"}})

    def test_large_result_has_explicit_error(self):
        class LargeStore(FakeStore):
            def get_job(self, job_id):
                return {"id": "fictional-company"}, {"id": job_id, "note": "虚构内容" * 100}

        with patch.object(cloud_data, "MySQLStore", LargeStore), patch.object(cloud_data, "MAX_PAYLOAD_BYTES", 90):
            result = cloud_data.handler({"user_id": "fictional-a", "operation": "get_job", "args": ["job-1"], "kwargs": {}}, None)
        self.assertEqual(result, {"error": {"code": "payload_too_large"}})

    def test_large_committed_write_returns_result_through_private_s3(self):
        class LargeStore(FakeStore):
            def update_job(self, job_id, title, job_text, expected_revision):
                self.saved = True
                return {"id": job_id, "note": "虚构内容" * 100}

        s3 = FakeS3()
        with patch.object(cloud_data, "MySQLStore", LargeStore), \
             patch.object(cloud_data, "MAX_PAYLOAD_BYTES", 90), \
             patch.dict(os.environ, {"CV_DATA_FUNCTION": "fictional-data-function", "CV_FILES_BUCKET": "fictional-bucket"}), \
             patch("boto3.client", return_value=s3):
            store = remote_mysql_storage.RemoteMySQLStore("fictional-a", client=FakeLambda(), s3_client=s3)
            result = store.update_job("job-1", "虚构职位", "虚构要求", 0)
        self.assertEqual(result["id"], "job-1")
        self.assertIn("虚构内容", result["note"])
        self.assertEqual(s3.objects, {})

    def test_remote_get_job_preserves_tuple_and_none_result(self):
        with patch.object(cloud_data, "MySQLStore", FakeStore), patch.dict(os.environ, {"CV_DATA_FUNCTION": "fictional-data-function"}):
            store = remote_mysql_storage.RemoteMySQLStore("fictional-a", client=FakeLambda())
            result = store.get_job("job-1")
            self.assertIsInstance(result, tuple)
            self.assertEqual(result[1]["owner"], "fictional-a")
            self.assertIsNone(store.save_resume({"note": "虚构测试资料"}))

    def test_lambda_function_error_and_oversized_payload_fail_closed(self):
        class FailedLambda:
            def invoke(self, **kwargs):
                return {"StatusCode": 200, "FunctionError": "Unhandled", "Payload": io.BytesIO(b"private-secret")}

        with patch.dict(os.environ, {"CV_DATA_FUNCTION": "fictional-data-function"}):
            store = remote_mysql_storage.RemoteMySQLStore("fictional-a", client=FailedLambda())
            with self.assertRaisesRegex(RuntimeError, "数据库服务暂时不可用") as error:
                store.get_job("job-1")
            self.assertNotIn("private-secret", str(error.exception))
            with patch.object(remote_mysql_storage, "MAX_PAYLOAD_BYTES", 80):
                with self.assertRaisesRegex(ValueError, "数据过大"):
                    store.save_resume({"note": "虚构资料" * 100})


if __name__ == "__main__":
    unittest.main()
