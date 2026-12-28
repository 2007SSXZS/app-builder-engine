#!/usr/bin/env python3

import argparse
import json
import re
from pathlib import Path


PLANS = {
    "free": {
        "name": "Free",
        "monthly_price": 0,
        "build_credits": -1,
        "projects": -1,
        "hosting": True,
        "ai_messages": -1,
        "export": "debug-and-release",
    },
}


def validate_package(package_name: str) -> bool:
    return bool(re.fullmatch(
        r"[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)+",
        package_name,
    ))


def build_commercial_config(
    app_name: str,
    package_name: str,
    plan: str,
    currency: str = "USD",
    revenue_model: str = "subscription",
) -> dict:
    if not app_name.strip():
        raise ValueError("اسم التطبيق مطلوب")
    if not validate_package(package_name):
        raise ValueError("معرّف الحزمة غير صالح")
    if plan != "free":
        raise ValueError("هذا المحرك متاح مجانياً فقط")
    if not re.fullmatch(r"[A-Z]{3}", currency):
        raise ValueError("عملة الخطة يجب أن تكون رمز ISO من ثلاث أحرف")

    base = PLANS[plan]
    return {
        "schema_version": 1,
        "app": {
            "name": app_name.strip()[:50],
            "package_name": package_name,
        },
        "engine_plan": {
            **base,
            "id": plan,
            "currency": currency,
        },
        "security": {
            "never_embed_server_secrets": True,
            "verify_receipts_server_side": True,
            "sandbox": True,
        },
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build a commercial engine configuration.")
    parser.add_argument("--app-name", required=True)
    parser.add_argument("--package-name", required=True)
    parser.add_argument("--plan", choices=sorted(PLANS), default="free")
    parser.add_argument("--currency", default="USD")
    parser.add_argument("--revenue-model", choices=("subscription", "one-time", "ads", "hybrid"), default="subscription")
    parser.add_argument("--output", required=True)
    return parser


def main() -> int:
    args = parse_args().parse_args()
    try:
        config = build_commercial_config(
            args.app_name,
            args.package_name,
            args.plan,
            args.currency,
            args.revenue_model,
        )
    except ValueError as error:
        print(error)
        return 1
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
