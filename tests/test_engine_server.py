import tempfile
import unittest
from pathlib import Path
import sys


SERVER_DIR = Path(__file__).parents[1] / "server"
sys.path.insert(0, str(SERVER_DIR))

from engine_server import EngineStore


class EngineStoreTests(unittest.TestCase):
    def test_register_project_usage_and_plan_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            store = EngineStore(str(Path(directory, "engine.db")))
            session = store.register("builder@example.com", "a-secure-password")
            project = store.create_project(session["user"]["id"], {
                "name": "My Product",
                "package_name": "com.example.product",
                "template": "ai_model",
            })
            self.assertEqual(project["name"], "My Product")
            usage = store.consume(session["user"]["id"], "builds")
            self.assertEqual(usage["builds"], 1)

    def test_rejects_invalid_project_package(self):
        with tempfile.TemporaryDirectory() as directory:
            store = EngineStore(str(Path(directory, "engine.db")))
            session = store.register("builder2@example.com", "a-secure-password")
            with self.assertRaises(ValueError):
                store.create_project(session["user"]["id"], {
                    "name": "Bad",
                    "package_name": "com/example",
                    "template": "welcome",
                })

    def test_login_rejects_invalid_password(self):
        with tempfile.TemporaryDirectory() as directory:
            store = EngineStore(str(Path(directory, "engine.db")))
            store.register("builder3@example.com", "a-secure-password")
            with self.assertRaises(ValueError):
                store.login("builder3@example.com", "wrong-password")

    def test_free_usage_has_no_limits(self):
        with tempfile.TemporaryDirectory() as directory:
            store = EngineStore(str(Path(directory, "engine.db")))
            session = store.register("free@example.com", "a-secure-password")
            for _ in range(10):
                usage = store.consume(session["user"]["id"], "builds")
            self.assertEqual(usage["builds"], 10)


if __name__ == "__main__":
    unittest.main()
