#!/usr/bin/env python3

import argparse
import html
import re
import sys
import json
import xml.etree.ElementTree as ET
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from commercial import build_commercial_config


TEMPLATE_DETAILS = {
    "appointments": {
        "keywords": ("مواعيد", "موعد", "حجز", "تقويم", "appointments", "appointment", "booking", "calendar"),
        "title": "المواعيد والحجوزات", "hint": "أضف موعداً أو حجزاً", "action": "إضافة موعد", "empty": "لا توجد مواعيد بعد",
    },
    "budget": {
        "keywords": ("ميزانية", "مصروف", "مصاريف", "نفقات", "budget", "expense", "expenses", "finance"),
        "title": "الميزانية والمصاريف", "hint": "اكتب المصروف أو المبلغ", "action": "إضافة مصروف", "empty": "لا توجد مصاريف بعد",
    },
    "calculator": {
        "keywords": ("آلة حاسبة", "احسب", "حساب", "calculator", "calculate", "math"),
    },
    "contacts": {
        "keywords": ("جهات الاتصال", "جهات", "أرقام الهاتف", "دليل الهاتف", "contacts", "phonebook", "address book"),
        "title": "جهات الاتصال", "hint": "اكتب اسماً أو رقم هاتف", "action": "إضافة جهة اتصال", "empty": "لا توجد جهات اتصال بعد",
    },
    "dashboard": {
        "keywords": ("لوحة تحكم", "إحصائيات", "إدارة", "dashboard", "analytics", "admin"),
    },
    "events": {
        "keywords": ("فعاليات", "فعالية", "مناسبات", "حدث", "events", "event"),
        "title": "الفعاليات والمناسبات", "hint": "اكتب فعالية جديدة", "action": "إضافة فعالية", "empty": "لا توجد فعاليات بعد",
    },
    "fitness": {
        "keywords": ("رياضة", "لياقة", "تمارين", "تدريب", "fitness", "workout", "exercise", "training"),
        "title": "اللياقة والتمارين", "hint": "اكتب تمريناً جديداً", "action": "إضافة تمرين", "empty": "لا توجد تمارين بعد",
    },
    "inventory": {
        "keywords": ("مخزون", "جرد", "مستودع", "inventory", "stock", "warehouse"),
        "title": "إدارة المخزون", "hint": "اكتب اسم المنتج والكمية", "action": "إضافة منتج", "empty": "المخزون فارغ",
    },
    "jobs": {
        "keywords": ("وظائف", "وظيفة", "توظيف", "طلبات العمل", "jobs", "job", "recruitment"),
        "title": "متابعة الوظائف", "hint": "اكتب فرصة أو طلب توظيف", "action": "إضافة وظيفة", "empty": "لا توجد وظائف بعد",
    },
    "library": {
        "keywords": ("مكتبة", "كتب", "كتاب", "قراءة", "library", "books", "book", "reading"),
        "title": "المكتبة والقراءة", "hint": "اكتب اسم كتاب", "action": "إضافة كتاب", "empty": "لا توجد كتب بعد",
    },
    "notes": {
        "keywords": ("ملاحظات", "مذكرة", "دفتر", "notes", "memo", "notepad"),
    },
    "projects": {
        "keywords": ("مشاريع", "مشروع", "project", "projects", "kanban"),
        "title": "إدارة المشاريع", "hint": "اكتب مهمة أو مشروعاً", "action": "إضافة عنصر", "empty": "لا توجد مشاريع بعد",
    },
    "recipes": {
        "keywords": ("وصفات", "طبخ", "مطبخ", "recipe", "recipes", "cooking"),
        "title": "الوصفات", "hint": "اكتب اسم الوصفة", "action": "إضافة وصفة", "empty": "لا توجد وصفات بعد",
    },
    "store": {
        "keywords": ("متجر", "تسوق", "منتجات", "سلة", "بيع", "shop", "store", "products", "cart"),
        "title": "المتجر", "hint": "اكتب اسم المنتج أو الطلب", "action": "إضافة منتج", "empty": "لا توجد منتجات بعد",
    },
    "support": {
        "keywords": ("دعم فني", "مساعدة", "تذاكر الدعم", "خدمة العملاء", "support", "helpdesk", "customer service"),
        "title": "الدعم وخدمة العملاء", "hint": "اكتب طلب دعم جديد", "action": "إضافة طلب", "empty": "لا توجد طلبات دعم بعد",
    },
    "tasks": {
        "keywords": ("مهام", "مهمة", "قائمة مهام", "تذكير", "tasks", "task", "todo", "reminder"),
        "title": "قائمة المهام", "hint": "اكتب مهمة جديدة", "action": "إضافة مهمة", "empty": "لا توجد مهام بعد",
    },
    "travel": {
        "keywords": ("سفر", "رحلة", "سياحة", "travel", "trip", "tourism"),
        "title": "الرحلات والسفر", "hint": "اكتب وجهة أو رحلة", "action": "إضافة رحلة", "empty": "لا توجد رحلات بعد",
    },
    "quiz": {
        "keywords": ("اختبار", "امتحان", "أسئلة", "تعلم", "quiz", "exam", "questions", "learning"),
        "title": "التعلم والاختبارات", "hint": "اكتب سؤالاً جديداً", "action": "إضافة سؤال", "empty": "لا توجد أسئلة بعد",
    },
    "social": {
        "keywords": ("تواصل اجتماعي", "شبكة اجتماعية", "منشورات", "تعليقات", "إعجابات", "social network", "social", "posts", "comments", "likes"),
        "title": "التواصل الاجتماعي", "hint": "اكتب منشوراً أو تعليقاً", "action": "نشر", "empty": "لا توجد منشورات بعد",
    },
    "communications": {
        "keywords": ("الاتصالات", "مكالمات", "رسائل", "دردشة", "اتصال هاتفي", "calls", "messages", "chat", "communication"),
        "title": "التواصل والاتصالات", "hint": "اكتب رسالة", "action": "إرسال", "empty": "لا توجد رسائل بعد",
    },
    "ai_model": {
        "keywords": ("ذكاء اصطناعي", "نموذج ذكي", "chatgpt", "llm", "ai model", "on-device ai", "نموذج محلي"),
        "title": "مساعد ذكاء اصطناعي محلي", "hint": "اسأل المساعد", "action": "تشغيل", "empty": "جاهز للاستعلام المحلي",
    },
    "welcome": {"keywords": ()},
}
SUPPORTED_TEMPLATES = {"auto", *TEMPLATE_DETAILS}
TEMPLATE_KEYWORDS = {
    template: details["keywords"]
    for template, details in TEMPLATE_DETAILS.items()
}
RECORD_TEMPLATES = {
    template for template, details in TEMPLATE_DETAILS.items()
    if "hint" in details and template != "ai_model"
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate a constrained Android app project.")
    parser.add_argument("--app-name", required=True)
    parser.add_argument("--package-name", required=True)
    parser.add_argument("--description", default="")
    parser.add_argument("--template", choices=sorted(SUPPORTED_TEMPLATES), default="auto")
    parser.add_argument("--output", default="app")
    parser.add_argument("--layout-file")
    parser.add_argument("--activity-file")
    parser.add_argument("--model-config")
    parser.add_argument("--plan", choices=("free",), default="free")
    parser.add_argument("--currency", default="USD")
    parser.add_argument("--revenue-model", choices=("subscription", "one-time", "ads", "hybrid"), default="subscription")
    return parser.parse_args()


def validate(app_name: str, package_name: str) -> None:
    if not app_name.strip() or len(app_name) > 50 or any(ord(char) < 32 for char in app_name):
        raise ValueError("اسم التطبيق مطلوب، وبحد أقصى 50 حرفاً، ولا يجوز أن يحتوي على محارف تحكم.")
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)+", package_name):
        raise ValueError("اسم الحزمة غير صالح. استخدم جزأين أو أكثر من معرفات Java مفصولة بنقاط.")


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def read_bounded_text(path: str | None, label: str, limit: int = 100_000) -> str | None:
    if not path:
        return None
    source = Path(path)
    if not source.is_file():
        raise ValueError(f"ملف {label} غير موجود")
    content = source.read_text(encoding="utf-8")
    if len(content) > limit:
        raise ValueError(f"ملف {label} يتجاوز الحد المسموح: {limit} حرف")
    return content


def infer_template(description: str) -> str:
    normalized = description.casefold()
    scores = {
        template: sum(
            normalized.count(keyword.casefold()) * max(1, len(keyword.split()))
            for keyword in keywords
        )
        for template, keywords in TEMPLATE_KEYWORDS.items()
    }
    best_template = max(scores, key=scores.get)
    return best_template if scores[best_template] else "welcome"


def layout_template(template: str, app_name_xml: str, description_xml: str) -> str:
    if template == "ai_model":
        body = f"""
            <TextView
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:text="{app_name_xml}"
                android:textSize="24sp"
                android:textStyle="bold" />
            <TextView
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:layout_marginTop="8dp"
                android:text="مساعد محلي قابل للإعداد. اختر وضع القاعدة أو استورد إعدادات نموذج على الجهاز." />
            <Spinner
                android:id="@+id/modelMode"
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:layout_marginTop="12dp" />
            <EditText
                android:id="@+id/modelPrompt"
                android:layout_width="match_parent"
                android:layout_height="100dp"
                android:gravity="top"
                android:hint="اكتب تعليمات النموذج أو سؤالك" />
            <EditText
                android:id="@+id/modelSystemPrompt"
                android:layout_width="match_parent"
                android:layout_height="80dp"
                android:gravity="top"
                android:hint="هويّة النموذج وتعليماته الأساسية" />
            <Button
                android:id="@+id/modelRunButton"
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:text="تشغيل المساعد المحلي" />
            <TextView
                android:id="@+id/modelResult"
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:layout_marginTop="12dp"
                android:text="جاهز للاستعلام المحلي" />"""
    elif template == "dashboard":
        cards = "\n".join(
            f"""
                <Button
                    android:layout_width="match_parent"
                    android:layout_height="wrap_content"
                    android:text="{label}" />"""
            for label in ("ابدأ", "المشاريع", "الإعدادات")
        )
        body = f"""
            <TextView
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:text="{app_name_xml}"
                android:textSize="24sp"
                android:textStyle="bold" />
            <TextView
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:layout_marginTop="8dp"
                android:text="{description_xml}"
                android:textSize="16sp" />
            <LinearLayout
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:layout_marginTop="24dp"
                android:orientation="vertical">{cards}
            </LinearLayout>"""
    elif template == "notes":
        body = f"""
            <TextView
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:text="{app_name_xml}"
                android:textSize="24sp"
                android:textStyle="bold" />
            <EditText
                android:layout_width="match_parent"
                android:layout_height="0dp"
                android:layout_marginTop="16dp"
                android:layout_weight="1"
                android:gravity="top"
                android:hint="{description_xml or 'اكتب ملاحظاتك'}"
                android:padding="12dp" />
            <Button
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:text="حفظ" />"""
    elif template in RECORD_TEMPLATES:
        details = TEMPLATE_DETAILS[template]
        body = f"""
            <TextView
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:text="{details['title']}: {app_name_xml}"
                android:textSize="24sp"
                android:textStyle="bold" />
            <TextView
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:layout_marginTop="8dp"
                android:text="{description_xml or 'نظّم مهامك اليومية'}" />
            <EditText
                android:id="@+id/itemInput"
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:hint="{details['hint']}" />
            <Button
                android:id="@+id/addItemButton"
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:text="{details['action']}" />
            <TextView
                android:id="@+id/itemList"
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:layout_marginTop="12dp"
                android:text="{details['empty']}" />"""
    elif template == "calculator":
        body = f"""
            <TextView
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:text="{app_name_xml}"
                android:textSize="24sp"
                android:textStyle="bold" />
            <EditText
                android:id="@+id/firstNumber"
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:hint="الرقم الأول"
                android:inputType="numberDecimal|numberSigned" />
            <EditText
                android:id="@+id/secondNumber"
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:hint="الرقم الثاني"
                android:inputType="numberDecimal|numberSigned" />
            <Button
                android:id="@+id/calculateButton"
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:text="جمع" />
            <TextView
                android:id="@+id/resultText"
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:layout_marginTop="12dp"
                android:text="النتيجة تظهر هنا" />"""
    elif template == "store":
        body = f"""
            <TextView
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:text="{app_name_xml}"
                android:textSize="24sp"
                android:textStyle="bold" />
            <TextView
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:layout_marginTop="8dp"
                android:text="{description_xml or 'اكتشف المنتجات وأضفها إلى سلتك'}" />
            <Button
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:layout_marginTop="20dp"
                android:text="المنتجات" />
            <Button
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:text="سلة التسوق" />"""
    else:
        body = f"""
            <TextView
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:text="{app_name_xml}"
                android:textSize="24sp"
                android:textStyle="bold" />
            <TextView
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:layout_marginTop="8dp"
                android:text="{description_xml or 'تم إنشاء التطبيق بواسطة محركك الخاص'}"
                android:textSize="16sp" />"""

    return f"""<?xml version="1.0" encoding="utf-8"?>
<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:orientation="vertical"
    android:padding="24dp">
{body}
</LinearLayout>
"""


def generate(args: argparse.Namespace) -> str:
    validate(args.app_name, args.package_name)

    custom_layout = read_bounded_text(
        getattr(args, "layout_file", None), "تخطيط XML"
    )
    if custom_layout:
        try:
            ET.fromstring(custom_layout)
        except ET.ParseError as error:
            raise ValueError(f"تخطيط XML غير صالح: {error}") from error

    custom_activity = read_bounded_text(
        getattr(args, "activity_file", None), "كود Activity"
    )
    if custom_activity:
        package_decl = re.search(r"^\s*package\s+([\w.]+)\s*;", custom_activity)
        if not package_decl or package_decl.group(1) != args.package_name:
            raise ValueError("يجب أن يبدأ كود Activity بتعريف الحزمة المطابق لحزمة التطبيق")

    model_config_text = read_bounded_text(
        getattr(args, "model_config", None), "إعدادات النموذج", 20_000
    )
    if model_config_text:
        try:
            json.loads(model_config_text)
        except json.JSONDecodeError as error:
            raise ValueError(f"إعدادات النموذج ليست JSON صالحة: {error}") from error

    commercial_config = build_commercial_config(
        args.app_name,
        args.package_name,
        getattr(args, "plan", "free"),
        getattr(args, "currency", "USD"),
        getattr(args, "revenue_model", "subscription"),
    )

    app_name_xml = html.escape(args.app_name.strip(), quote=True)
    description_xml = html.escape(args.description.strip()[:500], quote=True)
    template = infer_template(args.description) if args.template == "auto" else args.template
    package_path = args.package_name.replace(".", "/")
    output = Path(args.output)

    if output.exists():
        if not output.is_dir() or any(output.iterdir()):
            raise ValueError(f"مجلد الإخراج موجود وغير فارغ: {output}")

    write(output / "build.gradle", """plugins {
    id 'com.android.application'
}

android {
    namespace 'PACKAGE_NAME'
    compileSdk 34

    defaultConfig {
        applicationId 'PACKAGE_NAME'
        minSdk 24
        targetSdk 34
        versionCode 1
        versionName '1.0'
    }

    buildTypes {
        release {
            minifyEnabled false
        }
    }
}
""".replace("PACKAGE_NAME", args.package_name))

    write(output / "src/main/res/values/strings.xml", f"""<resources>
    <string name="app_name">{app_name_xml}</string>
</resources>
""")
    layout_content = custom_layout or layout_template(template, app_name_xml, description_xml)
    write(output / "src/main/res/layout/activity_main.xml", layout_content)
    if model_config_text:
        write(output / "src/main/assets/model-config.json", model_config_text)
    write(
        output / "src/main/assets/commercial-config.json",
        json.dumps(commercial_config, ensure_ascii=False, indent=2),
    )
    write(output / "src/main/AndroidManifest.xml", f"""<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <application
        android:label="@string/app_name"
        android:theme="@android:style/Theme.Material.Light.NoActionBar">
        <activity
            android:name=".MainActivity"
            android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>
    </application>
</manifest>
""")
    interaction_code = ""
    if template == "ai_model":
        interaction_code = """
        android.widget.Spinner modelMode = findViewById(R.id.modelMode);
        modelMode.setAdapter(new android.widget.ArrayAdapter<>(
            this, android.R.layout.simple_spinner_dropdown_item,
            new String[]{"قاعدة عربية محلية", "قواعد المستخدم", "وضع مخصص"}));
        findViewById(R.id.modelRunButton).setOnClickListener(view -> {
            android.widget.EditText prompt = findViewById(R.id.modelPrompt);
            android.widget.EditText systemPrompt = findViewById(R.id.modelSystemPrompt);
            android.widget.TextView result = findViewById(R.id.modelResult);
            String question = prompt.getText().toString().trim();
            String instructions = systemPrompt.getText().toString().trim();
            if (question.isEmpty()) {
                result.setText("أدخل سؤالاً أو تعليمات للنموذج");
                return;
            }
            String mode = modelMode.getSelectedItem().toString();
            String answer = "تم تشغيل وضع \"" + mode + "\" على الجهاز. ";
            if (!instructions.isEmpty()) {
                answer += "تعليمات النموذج: " + instructions + ". ";
            }
            answer += "لا يستخدم التطبيق بيانات خارجية؛ استلِم السؤال واستعد الإجابة من قاعدتك المحلية.";
            result.setText(answer);
        });
"""
    elif template in RECORD_TEMPLATES:
        empty_text = TEMPLATE_DETAILS[template]["empty"]
        interaction_code = f"""
        android.widget.EditText itemInput = findViewById(R.id.itemInput);
        android.widget.TextView itemList = findViewById(R.id.itemList);
        findViewById(R.id.addItemButton).setOnClickListener(view -> {{
            String item = itemInput.getText().toString().trim();
            if (!item.isEmpty()) {{
                String current = itemList.getText().toString();
                itemList.setText((current.equals("{empty_text}") ? "" : current + "\\n") + "• " + item);
                itemInput.setText("");
            }}
        }});
"""
    elif template == "calculator":
        interaction_code = """
        findViewById(R.id.calculateButton).setOnClickListener(view -> {
            try {
                double first = Double.parseDouble(
                    ((android.widget.EditText) findViewById(R.id.firstNumber)).getText().toString());
                double second = Double.parseDouble(
                    ((android.widget.EditText) findViewById(R.id.secondNumber)).getText().toString());
                ((android.widget.TextView) findViewById(R.id.resultText))
                    .setText(String.valueOf(first + second));
            } catch (NumberFormatException error) {
                ((android.widget.TextView) findViewById(R.id.resultText))
                    .setText("أدخل رقمين صحيحين");
            }
        });
"""

    generated_activity = f"""package {args.package_name};

import android.app.Activity;
import android.os.Bundle;

public class MainActivity extends Activity {{
    @Override
    protected void onCreate(Bundle savedInstanceState) {{
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_main);
{interaction_code}
    }}
}}
"""
    write(
        output / f"src/main/java/{package_path}/MainActivity.java",
        custom_activity or generated_activity,
    )
    return template


def main() -> int:
    args = parse_args()
    try:
        template = generate(args)
    except (ValueError, OSError) as error:
        print(error, file=sys.stderr)
        return 1
    print(f"Generated {template} Android project in {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
