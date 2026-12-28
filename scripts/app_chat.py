#!/usr/bin/env python3

import argparse
import json
import re
from pathlib import Path


TEMPLATE_ALIASES = {
    "اجتماعي": "social",
    "تواصل": "social",
    "اتصال": "communications",
    "اتصالات": "communications",
    "مكالمات": "communications",
    "رسائل": "communications",
    "ذكاء اصطناعي": "ai_model",
    "نموذج ذكي": "ai_model",
    "مخصص": "ai_model",
    "مهام": "tasks",
    "مواعيد": "appointments",
    "ميزانية": "budget",
    "مصاريف": "budget",
    "مخزون": "inventory",
    "متجر": "store",
    "حاسبة": "calculator",
    "ملاحظات": "notes",
    "لوحة تحكم": "dashboard",
    "مكتبة": "library",
    "وصفات": "recipes",
    "دعم": "support",
}


def infer_template(message: str) -> str | None:
    normalized = message.casefold()
    matches = [
        (template, alias)
        for alias, template in TEMPLATE_ALIASES.items()
        if alias.casefold() in normalized
    ]
    if not matches:
        return None
    return max(matches, key=lambda match: len(match[1]))[0]


def reply(state: dict, message: str) -> tuple[dict, str]:
    text = message.strip()
    normalized = text.casefold()

    app_name_match = re.search(
        r"(?:اسم التطبيق|اسمه|تسمى)\s*(?:هو\s*)?[:：]?\s*([^\n،.]+)",
        text,
    )
    if app_name_match:
        state["app_name"] = app_name_match.group(1).strip()[:50]

    package_match = re.search(r"([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)+)", text)
    if package_match:
        state["package_name"] = package_match.group(1)

    description_match = re.search(r"(?:الوصف|التفاصيل|الغرض)\s*[:：]?\s*(.+)", text, re.DOTALL)
    if description_match:
        state["description"] = description_match.group(1).strip()[:500]
    elif any(word in normalized for word in ("أريد تطبيق", "تطبيق ", "ابن تطبيق", "أنشئ")):
        cleaned = re.sub(r"^(?:أريد تطبيق|ابن تطبيق|أنشئ تطبيق|تطبيق)\s*", "", text, flags=re.I)
        if cleaned and "اسم التطبيق" not in cleaned:
            state["description"] = cleaned[:500]

    template = infer_template(text)
    if template:
        state["template"] = template

    state["plan"] = "free"

    missing = []
    if not state.get("app_name"):
        missing.append("اسم التطبيق")
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)+", state.get("package_name", "")):
        missing.append("معرّف الحزمة مثل com.example.app")
    if not state.get("description"):
        missing.append("وصف المميزات")

    if missing:
        return state, f"أحتاج إلى {' و'.join(missing)}، ثم سأجهز المواصفات وأعرضها للتعديل."

    if any(word in normalized for word in ("عدل", "تعديل", "غيّر", "أضف", "اجعله", "اجعل")):
        return state, f"تم تعديل المواصفات للقالب «{state['template']}». الاسم: {state['app_name']}، والحزمة: {state['package_name']}."
    return state, f"المواصفات جاهزة للقالب «{state['template']}». الاسم: {state['app_name']}، والحزمة: {state['package_name']}."


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Interactive app specification assistant.")
    parser.add_argument("--message", required=True)
    parser.add_argument("--state", default="")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    state = json.loads(args.state) if args.state else {}
    state, response = reply(state, args.message)
    print(json.dumps({"state": state, "response": response}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
