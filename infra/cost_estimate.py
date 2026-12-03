"""Estimate two-stage 730-hour Sydney MySQL costs using Decimal arithmetic.

RDS, NAT and gp3 rates were checked on 2026-11-23; the Secrets Manager
interface endpoint rate was checked on 2026-12-04. Remaining rows are
planning envelopes, not regional quotes. Credits, tax and free tier are excluded.
"""
from decimal import Decimal

HOURS = Decimal("730")
RDS_INSTANCE_HOURLY = Decimal("0.025")
NAT_GATEWAY_HOURLY = Decimal("0.059")
PUBLIC_IPV4_HOURLY = Decimal("0.005")
RDS_GP3_GB_MONTHLY = Decimal("0.138")
RDS_STORAGE_GB = Decimal("20")
SECRETS_ENDPOINT_HOURLY_PER_AZ = Decimal("0.013")
SECRETS_ENDPOINT_AZS = Decimal("2")

FIXED_USD = {
    "RDS MySQL db.t4g.micro": RDS_INSTANCE_HOURLY * HOURS,
    "NAT Gateway": NAT_GATEWAY_HOURLY * HOURS,
    "NAT public IPv4": PUBLIC_IPV4_HOURLY * HOURS,
    "RDS gp3 20 GB": RDS_GP3_GB_MONTHLY * RDS_STORAGE_GB,
    "Secrets Manager interface endpoint (2 AZ)": SECRETS_ENDPOINT_HOURLY_PER_AZ * SECRETS_ENDPOINT_AZS * HOURS,
}

MONTHLY_USD = {
    "Lambda": ("0.80", "3.00"),
    "Data Lambda extra invokes and compute": ("0.05", "0.50"),
    "API Gateway": ("0.10", "0.50"),
    "S3": ("0.10", "0.50"),
    "CloudFront": ("0.20", "2.00"),
    "Cognito Lite": ("0.00", "0.00"),
    "CloudWatch": ("0.20", "1.00"),
    "Secrets Manager": ("0.41", "1.00"),
    "ECR including data image": ("0.10", "0.40"),
    "SNS and Budgets": ("0.00", "0.10"),
}


def totals(*, remove_nat: bool = False) -> tuple[Decimal, Decimal]:
    fixed = sum((value for name, value in FIXED_USD.items()
                 if not remove_nat or name not in {"NAT Gateway", "NAT public IPv4"}), Decimal("0"))
    return tuple(fixed + sum((Decimal(row[index]) for row in MONTHLY_USD.values()), Decimal("0")) for index in (0, 1))


if __name__ == "__main__":
    for remove_nat, phase in ((False, "Overlap"), (True, "After NAT removal")):
        low, high = totals(remove_nat=remove_nat)
        print(f"{phase} planning envelope USD/month: {low:.2f}–{high:.2f}")
