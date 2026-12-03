"""Deployment helper checks with fictional stack identifiers and no AWS calls."""
from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "infra"))
import publish_site  # noqa: E402
import cost_estimate  # noqa: E402


class PublishSiteTests(unittest.TestCase):
    def test_http_api_allows_rename_patch_preflight(self):
        template = (ROOT / "infra" / "template.yaml").read_text(encoding="utf-8")
        self.assertRegex(template, r"AllowMethods:\s*\[[^\]]*PATCH[^\]]*\]")

    def test_private_data_function_and_public_callers(self):
        """Fictional test: only data and migrator Lambdas enter the private VPC."""
        template = (ROOT / "infra" / "template.yaml").read_text(encoding="utf-8")
        api = template.split("  ApiFunction:\n", 1)[1].split("  WorkerFunction:\n", 1)[0]
        worker = template.split("  WorkerFunction:\n", 1)[1].split("  DataFunction:\n", 1)[0]
        data = template.split("  DataFunction:\n", 1)[1].split("  MigratorFunction:\n", 1)[0]
        migrator = template.split("  MigratorFunction:\n", 1)[1].split("  ApiLogGroup:\n", 1)[0]
        database = template.split("  MySQLDatabase:\n", 1)[1].split("  TemporaryFiles:\n", 1)[0]
        files = template.split("  TemporaryFiles:\n", 1)[1].split("  OpenAISecret:\n", 1)[0]
        self.assertIn("LambdaInvokePolicy:", api)
        self.assertIn("FunctionName: !Ref DataFunction", api)
        self.assertIn("CV_DATA_FUNCTION: !Ref DataFunction", api)
        self.assertNotIn("VpcConfig:", api)
        self.assertNotIn("AWSLambdaVPCAccessExecutionRole", api)
        self.assertIn("CV_MYSQL_SECRET_ARN", template)
        self.assertIn("PrivateSubnetA", template)
        self.assertIn("PrivateSubnetB", template)
        self.assertIn("PubliclyAccessible: false", database)
        self.assertIn("StorageEncrypted: true", database)
        self.assertIn("EngineVersion: 8.4.9", database)
        self.assertRegex(template, r"BudgetLimit:\s*\n\s*Amount: 100")
        self.assertNotIn("RecordsTable:", template)
        self.assertNotIn("DynamoDBCrudPolicy:", template)
        self.assertIn("S3CrudPolicy:", api)
        for permission in ("S3CrudPolicy:", "secretsmanager:GetSecretValue", "FunctionName: !Ref DataFunction"):
            self.assertIn(permission, worker)
        self.assertIn("CV_DATA_FUNCTION: !Ref DataFunction", worker)
        self.assertNotIn("VpcConfig:", worker)
        self.assertNotIn("AWSLambdaVPCAccessExecutionRole", worker)
        self.assertIn("cvbuilder.cloud_data.handler", data)
        self.assertIn("VpcConfig:", data)
        self.assertIn("AWSLambdaVPCAccessExecutionRole", data)
        self.assertIn("secretsmanager:GetSecretValue", data)
        self.assertIn("Action: s3:PutObject", data)
        self.assertIn("internal-results/*", data)
        self.assertNotIn("Events:", data)
        self.assertIn("cvbuilder.mysql_migrate.handler", migrator)
        self.assertIn("VpcConfig:", migrator)
        self.assertIn("secretsmanager:GetSecretValue", migrator)
        self.assertIn("Timeout: 900", worker)
        self.assertIn("ExpirationInDays: 2", files)
        self.assertIn("DaysAfterInitiation: 1", files)

    def test_nat_cutover_is_opt_in_and_secret_endpoint_private(self):
        template = (ROOT / "infra" / "template.yaml").read_text(encoding="utf-8")
        self.assertRegex(template, r"RemoveNat:\s*\n\s*Type: String\s*\n\s*Default: 'false'")
        self.assertIn("KeepNat: !Equals [!Ref RemoveNat, 'false']", template)
        for resource in ("NatElasticIp", "NatGateway", "PrivateDefaultRoute"):
            block = re.search(rf"(?ms)^  {resource}:\n(.*?)(?=^  [A-Z][A-Za-z]+:\n|\Z)", template).group(1)
            self.assertIn("Condition: KeepNat", block)
        endpoint = re.search(r"(?ms)^  SecretsEndpoint:\n(.*?)(?=^  [A-Z][A-Za-z]+:\n|\Z)", template).group(1)
        self.assertIn("VpcEndpointType: Interface", endpoint)
        self.assertIn("PrivateDnsEnabled: true", endpoint)
        self.assertIn("PrivateSubnetA", endpoint)
        self.assertIn("PrivateSubnetB", endpoint)
        self.assertIn("com.amazonaws.${AWS::Region}.secretsmanager", endpoint)
        self.assertIn("S3GatewayEndpoint:", template)
        self.assertIn("PubliclyAccessible: false", template)

    def test_private_data_failures_raise_an_alarm(self):
        template = (ROOT / "infra" / "template.yaml").read_text(encoding="utf-8")
        self.assertIn("DataFailureFilter:", template)
        self.assertIn("FilterPattern: '\"MySQL operation failed\"'", template)
        self.assertIn("MetricName: DataFailures", template)
        self.assertIn("DataFailureAlarm:", template)

    def test_container_copies_only_runtime_inputs(self):
        dockerfile = (ROOT / "Dockerfile.cloud").read_text(encoding="utf-8")
        self.assertNotIn("COPY . ", dockerfile)
        self.assertNotIn("COPY fixtures", dockerfile)
        self.assertNotIn("COPY sample_exports", dockerfile)
        for needed in ("COPY cvbuilder", "COPY templates", "COPY docs/schemas"):
            self.assertIn(needed, dockerfile)

    def test_cost_envelope_is_computed_from_rows(self):
        self.assertEqual(tuple(map(str, cost_estimate.totals(remove_nat=False))), ("88.670", "95.710"))
        self.assertEqual(tuple(map(str, cost_estimate.totals(remove_nat=True))), ("41.950", "48.990"))

    def test_publishes_public_config_without_secret_or_local_data(self):
        outputs = [
            {"OutputKey": key, "OutputValue": value}
            for key, value in {
                "SiteBucket": "fictional-site-bucket",
                "ApiUrl": "https://example.execute-api.ap-southeast-2.amazonaws.com",
                "CognitoIssuer": "https://cognito-idp.ap-southeast-2.amazonaws.com/pool-test",
                "UserPoolClientId": "fictional-client-id",
                "HostedUiDomain": "https://fictional.auth.ap-southeast-2.amazoncognito.com",
                "SiteUrl": "https://fictional.cloudfront.net/",
                "DistributionId": "fictional-distribution",
                "SecretArn": "secret-must-not-be-public",
            }.items()
        ]
        calls = []
        config_text = None

        def fake_aws(*args):
            nonlocal config_text
            calls.append(args)
            if args[:2] == ("cloudformation", "describe-stacks"):
                return json.dumps(outputs)
            if args[:2] == ("s3", "cp") and args[3] == "s3://fictional-site-bucket/static/cloud-config.js":
                config_text = Path(args[2]).read_text(encoding="utf-8")
            return ""

        with patch.object(publish_site, "aws", side_effect=fake_aws), \
             patch.object(publish_site, "build_frontend") as build, \
             patch.object(sys, "argv", ["publish_site.py", "--stack", "fictional-stack"]):
            publish_site.main()
        build.assert_called_once_with()
        self.assertIn("fictional-client-id", config_text)
        self.assertNotIn("secret-must-not-be-public", config_text)
        self.assertTrue(any(x[:2] == ("cloudfront", "create-invalidation") for x in calls))
        self.assertTrue(any(x[:2] == ("s3", "sync") and "--exclude" in x for x in calls))


if __name__ == "__main__":
    unittest.main()
