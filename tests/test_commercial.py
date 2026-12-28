import importlib.util
import unittest
from pathlib import Path


SCRIPT = Path(__file__).parents[1] / "scripts" / "commercial.py"
SPEC = importlib.util.spec_from_file_location("commercial", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class CommercialTests(unittest.TestCase):
    def test_builds_free_commercial_config(self):
        config = MODULE.build_commercial_config(
            "تطبيقي",
            "com.example.myapp",
            "free",
            "USD",
            "free",
        )
        self.assertEqual(config["engine_plan"]["id"], "free")
        self.assertEqual(config["engine_plan"]["build_credits"], -1)
        self.assertTrue(config["security"]["verify_receipts_server_side"])

    def test_rejects_invalid_plan_package_and_currency(self):
        with self.assertRaises(ValueError):
            MODULE.build_commercial_config("App", "com-example", "free")
        with self.assertRaises(ValueError):
            MODULE.build_commercial_config("App", "com.example.app", "enterprise")
        with self.assertRaises(ValueError):
            MODULE.build_commercial_config("App", "com.example.app", "free", "usd")


if __name__ == "__main__":
    unittest.main()
