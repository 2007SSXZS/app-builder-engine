import importlib.util
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).parents[1] / "scripts" / "generate_android_app.py"
SPEC = importlib.util.spec_from_file_location("generate_android_app", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class GeneratorTests(unittest.TestCase):
    def test_generates_valid_project(self):
        with tempfile.TemporaryDirectory() as directory:
            namespace = MODULE.argparse.Namespace(
                app_name="مطعم بغداد",
                package_name="com.example.restaurant",
                description="قائمة طعام وحجز مواعيد",
                template="dashboard",
                output=directory,
            )
            MODULE.generate(namespace)
            root = Path(directory)
            self.assertTrue((root / "build.gradle").exists())
            self.assertIn("com.example.restaurant", (root / "build.gradle").read_text())
            self.assertIn("مطعم بغداد", (root / "src/main/res/values/strings.xml").read_text())

    def test_infers_templates_from_arabic_and_english_descriptions(self):
        self.assertEqual(MODULE.infer_template("تطبيق لإدارة المهام والتذكيرات"), "tasks")
        self.assertEqual(MODULE.infer_template("A simple calculator"), "calculator")
        self.assertEqual(MODULE.infer_template("متجر لبيع المنتجات مع سلة تسوق"), "store")
        self.assertEqual(MODULE.infer_template("حجز مواعيد للعيادة"), "appointments")
        self.assertEqual(MODULE.infer_template("تسجيل المصاريف والميزانية"), "budget")
        self.assertEqual(MODULE.infer_template("متابعة الكتب والقراءة"), "library")
        self.assertEqual(MODULE.infer_template("إدارة مخزون المستودع"), "inventory")
        self.assertEqual(MODULE.infer_template("شبكة اجتماعية ومنشورات"), "social")
        self.assertEqual(MODULE.infer_template("تطبيق مكالمات ورسائل"), "communications")
        self.assertEqual(MODULE.infer_template("بناء نموذج ذكاء اصطناعي محلي"), "ai_model")

    def test_accepts_bounded_custom_layout_and_activity(self):
        with tempfile.TemporaryDirectory() as directory:
            layout = Path(directory, "layout.xml")
            activity = Path(directory, "MainActivity.java")
            layout.write_text(
                '<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android" '
                'android:layout_width="match_parent" android:layout_height="match_parent" />'
            )
            activity.write_text(
                "package com.example.custom;\n"
                "public class MainActivity {}"
            )
            namespace = MODULE.argparse.Namespace(
                app_name="مخصص",
                package_name="com.example.custom",
                description="واجهة مخصصة",
                template="welcome",
                layout_file=str(layout),
                activity_file=str(activity),
                model_config=None,
                output=str(Path(directory, "project")),
            )
            MODULE.generate(namespace)
            project = Path(directory, "project")
            self.assertIn("واجهة مخصصة" if False else "LinearLayout",
                          (project / "src/main/res/layout/activity_main.xml").read_text())
            self.assertIn("class MainActivity",
                          (project / "src/main/java/com/example/custom/MainActivity.java").read_text())

    def test_generates_commercial_config(self):
        with tempfile.TemporaryDirectory() as directory:
            namespace = MODULE.argparse.Namespace(
                app_name="تطبيقي",
                package_name="com.example.app",
                description="تطبيق اشتراكي",
                template="welcome",
                plan="free",
                currency="USD",
                revenue_model="subscription",
                layout_file=None,
                activity_file=None,
                model_config=None,
                output=directory,
            )
            MODULE.generate(namespace)
            commercial = MODULE.json.loads(
                (Path(directory, "src/main/assets/commercial-config.json")).read_text()
            )
            self.assertEqual(commercial["engine_plan"]["id"], "free")
            self.assertEqual(commercial["engine_plan"]["build_credits"], -1)
            self.assertTrue(commercial["security"]["verify_receipts_server_side"])

    def test_generic_business_templates_create_add_and_list_interaction(self):
        for template in ("appointments", "budget", "contacts", "inventory", "recipes", "support"):
            with self.subTest(template=template), tempfile.TemporaryDirectory() as directory:
                namespace = MODULE.argparse.Namespace(
                    app_name="تطبيقي",
                    package_name="com.example.generated",
                    description="",
                    template=template,
                    output=directory,
                )
                MODULE.generate(namespace)
                layout = Path(directory, "src/main/res/layout/activity_main.xml").read_text()
                activity = Path(directory, "src/main/java/com/example/generated/MainActivity.java").read_text()
                self.assertIn("@+id/addItemButton", layout)
                self.assertIn("setOnClickListener", activity)

    def test_auto_template_generates_interactive_calculator(self):
        with tempfile.TemporaryDirectory() as directory:
            namespace = MODULE.argparse.Namespace(
                app_name="حاسبتي",
                package_name="com.example.calc",
                description="آلة حاسبة للجمع",
                template="auto",
                output=directory,
            )
            MODULE.generate(namespace)
            layout = Path(directory, "src/main/res/layout/activity_main.xml").read_text()
            activity = Path(directory, "src/main/java/com/example/calc/MainActivity.java").read_text()
            self.assertIn("@+id/calculateButton", layout)
            self.assertIn("Double.parseDouble", activity)

    def test_refuses_to_overwrite_nonempty_output_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            sentinel = Path(directory, "keep.txt")
            sentinel.write_text("keep")
            namespace = MODULE.argparse.Namespace(
                app_name="Demo",
                package_name="com.example.demo",
                description="",
                template="welcome",
                output=directory,
            )
            with self.assertRaises(ValueError):
                MODULE.generate(namespace)
            self.assertEqual(sentinel.read_text(), "keep")

    def test_rejects_invalid_package(self):
        namespace = MODULE.argparse.Namespace(
            app_name="Demo",
            package_name="com/example",
            description="",
            template="welcome",
            output="/tmp/ignored",
        )
        with self.assertRaises(ValueError):
            MODULE.generate(namespace)


if __name__ == "__main__":
    unittest.main()
