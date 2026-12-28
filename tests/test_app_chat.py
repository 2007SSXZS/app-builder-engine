import importlib.util
import unittest
from pathlib import Path


SCRIPT = Path(__file__).parents[1] / "scripts" / "app_chat.py"
SPEC = importlib.util.spec_from_file_location("app_chat", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class AppChatTests(unittest.TestCase):
    def test_collects_missing_spec_details(self):
        state, response = MODULE.reply({}, "أريد تطبيق اجتماعي")
        self.assertIn("اسم التطبيق", response)
        self.assertEqual(state["template"], "social")

    def test_updates_existing_spec(self):
        initial = {
            "app_name": "مساحتي",
            "package_name": "com.example.space",
            "description": "منشورات ومحادثات",
            "template": "social",
        }
        state, response = MODULE.reply(initial, "أضف ميزة اتصالات للمجموعة")
        self.assertEqual(state["template"], "communications")
        self.assertIn("تم تعديل المواصفات", response)

    def test_accepts_package_and_named_app(self):
        state, response = MODULE.reply(
            {},
            "اسم التطبيق: ذكائي. الحزمة com.example.ai. الوصف: دردشة ذكاء اصطناعي محلي ونموذج مخصص",
        )
        self.assertEqual(state["app_name"], "ذكائي")
        self.assertEqual(state["package_name"], "com.example.ai")
        self.assertEqual(state["template"], "ai_model")
        self.assertIn("المواصفات جاهزة", response)

    def test_switches_to_social_template(self):
        state, response = MODULE.reply(
            {"app_name": "مجتمعي", "package_name": "com.example.community",
             "description": "منشورات"},
            "اجعله تطبيق تواصل اجتماعي بإعجابات وتعليقات",
        )
        self.assertEqual(state["template"], "social")
        self.assertIn("تعديل المواصفات", response)

    def test_extracts_commercial_plan_and_revenue_model(self):
        state, response = MODULE.reply(
            {},
            "اسم التطبيق متجر زكي. الحزمة com.example.store. الوصف متجر اشتراك هجين. الخطة pro ونموذج الإيراد subscription",
        )
        self.assertEqual(state["plan"], "free")


if __name__ == "__main__":
    unittest.main()
