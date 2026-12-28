package com.appbuilder.engine

import android.app.Activity
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.widget.ArrayAdapter
import android.widget.Button
import android.widget.EditText
import android.widget.Spinner
import android.widget.TextView
import fi.iki.elonen.NanoHTTPD
import org.json.JSONObject
import java.net.NetworkInterface
import java.util.UUID
import android.text.method.ScrollingMovementMethod
import android.content.Context
import android.provider.OpenableColumns
import java.io.FileOutputStream

class MainActivity : Activity() {
    private var server: EngineServer? = null
    private val modelImportRequest = 7101

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        val appName = findViewById<EditText>(R.id.appName)
        val packageName = findViewById<EditText>(R.id.packageName)
        val description = findViewById<EditText>(R.id.appDescription)
        val template = findViewById<Spinner>(R.id.templateSpinner)
        val status = findViewById<TextView>(R.id.statusText)
        val chatLog = findViewById<TextView>(R.id.chatLog)
        val chatInput = findViewById<EditText>(R.id.chatInput)
        val codeEditor = findViewById<EditText>(R.id.codeEditor)
        val modelPath = findViewById<EditText>(R.id.modelPath)
        chatLog.movementMethod = ScrollingMovementMethod()
        val adapter = ArrayAdapter(this, android.R.layout.simple_spinner_dropdown_item,
            listOf(
                "auto", "welcome", "tasks", "appointments", "budget", "calculator", "contacts",
                "dashboard", "events", "fitness", "inventory", "jobs", "library", "notes",
                "projects", "recipes", "store", "support", "travel", "quiz",
                "social", "communications", "ai_model"
            ))
        template.adapter = adapter
        appName.setText("تطبيقي")
        packageName.setText("com.example.myapp")

        findViewById<Button>(R.id.chatSendButton).setOnClickListener {
            val message = chatInput.text.toString().trim()
            if (message.isEmpty()) return@setOnClickListener
            val response = handleChatMessage(
                message,
                appName,
                packageName,
                description,
                template
            )
            chatLog.append("\n\nأنت: $message\nالمهندس: $response")
            chatInput.setText("")
            val file = java.io.File(filesDir, "app-spec.json")
            file.writeText(buildSpec(
                appName.text.toString(),
                packageName.text.toString(),
                description.text.toString(),
                template.selectedItem.toString()
            ).toString(2), Charsets.UTF_8)
        }

        findViewById<Button>(R.id.applyCodeButton).setOnClickListener {
            val source = codeEditor.text.toString()
            if (source.length > 100_000) {
                status.text = "الكود طويل جداً؛ الحد الأقصى 100 ألف حرف"
                return@setOnClickListener
            }
            val file = java.io.File(filesDir, "custom-template.txt")
            file.writeText(source, Charsets.UTF_8)
            status.text = "تم حفظ تعديل الكود في custom-template.txt"
        }

        findViewById<Button>(R.id.importModelButton).setOnClickListener {
            val intent = Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
                addCategory(Intent.CATEGORY_OPENABLE)
                type = "*/*"
            }
            startActivityForResult(intent, modelImportRequest)
        }

        findViewById<Button>(R.id.previewButton).setOnClickListener {
            val spec = buildSpec(appName.text.toString(), packageName.text.toString(),
                description.text.toString(), template.selectedItem.toString())
            val error = validateSpec(spec)
            if (error != null) {
                status.text = error
                return@setOnClickListener
            }
            val file = java.io.File(filesDir, "app-spec.json")
            file.writeText(spec.toString(2), Charsets.UTF_8)
            status.text = "تم حفظ المواصفات في: ${file.absolutePath}"
        }

        findViewById<Button>(R.id.buildButton).setOnClickListener {
            val spec = buildSpec(appName.text.toString(), packageName.text.toString(),
                description.text.toString(), template.selectedItem.toString())
            val error = validateSpec(spec)
            if (error != null) {
                status.text = error
                return@setOnClickListener
            }
            val file = java.io.File(filesDir, "app-spec.json")
            file.writeText(spec.toString(2), Charsets.UTF_8)
            startActivity(Intent(Intent.ACTION_VIEW,
                Uri.parse("https://github.com/2007SSXZS/app-builder-engine/actions/workflows/build.yml")))
        }

        findViewById<Button>(R.id.serverButton).setOnClickListener {
            if (server?.isAlive == true) {
                server?.stop()
                server = null
                status.text = "تم إيقاف الخادم المحلي"
                return@setOnClickListener
            }
            val localAddress = localIpAddress()
            if (localAddress == null) {
                status.text = "لا توجد شبكة محلية متاحة"
                return@setOnClickListener
            }
            val accessToken = UUID.randomUUID().toString()
            server = EngineServer(localAddress, 8080, accessToken)
            server?.start()
            status.text = "الخادم المحلي: http://$localAddress:8080/?token=$accessToken"
        }
    }

    override fun onDestroy() {
        server?.stop()
        super.onDestroy()
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != modelImportRequest || resultCode != RESULT_OK) return
        val uri = data?.data ?: return
        val name = getFileName(uri) ?: "custom-model.tflite"
        val destination = java.io.File(filesDir, "custom-model.tflite")
        contentResolver.openInputStream(uri)?.use { input ->
            FileOutputStream(destination).use { output ->
                input.copyTo(output)
            }
        }
        findViewById<EditText>(R.id.modelPath).setText(destination.absolutePath)
        findViewById<TextView>(R.id.statusText).text =
            "تم استيراد النموذج: $name (${destination.length()} بايت)"
    }

    private fun getFileName(uri: Uri): String? {
        var name: String? = null
        contentResolver.query(uri, null, null, null, null)?.use { cursor ->
            val nameIndex = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME)
            if (nameIndex >= 0 && cursor.moveToFirst()) name = cursor.getString(nameIndex)
        }
        return name
    }

    private fun handleChatMessage(
        message: String,
        appName: EditText,
        packageName: EditText,
        description: EditText,
        template: Spinner
    ): String {
        val normalized = message.lowercase()

        Regex("""(?:اسم التطبيق|اسمه|تسمى|يُسمى)\s*(?:هو\s*)?[:：]?[\s]*([^\n،.]+)""")
            .find(normalized)?.groupValues?.getOrNull(1)?.trim()?.let {
                appName.setText(it.take(50))
            }

        Regex("""([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)+)""")
            .find(message)?.groupValues?.getOrNull(1)?.let {
                packageName.setText(it)
            }

        Regex("""(?:الوصف|التفاصيل|الغرض)\s*[:：]?\s*(.+)""", RegexOption.DOT_MATCHES_ALL)
            .find(message)?.groupValues?.getOrNull(1)?.trim()?.let {
                description.setText(it.take(500))
            }

        val templateNames = mapOf(
            "اجتماعي" to "social",
            "اتصالات" to "communications",
            "رسائل" to "communications",
            "ذكاء اصطناعي" to "ai_model",
            "نموذج" to "ai_model",
            "مخزون" to "inventory",
            "مواعيد" to "appointments",
            "ميزانية" to "budget",
            "مصاريف" to "budget",
            "متجر" to "store",
            "مهام" to "tasks",
            "ملاحظات" to "notes",
            "حاسبة" to "calculator",
            "لوحة" to "dashboard"
        )
        templateNames.entries.firstOrNull { normalized.contains(it.key) }?.let { match ->
            val index = (template.adapter as ArrayAdapter<String>).getPosition(match.value)
            if (index >= 0) template.setSelection(index)
        }

        val missing = mutableListOf<String>()
        if (appName.text.toString().trim().isBlank()) missing += "اسم التطبيق"
        if (!Regex("[A-Za-z_][A-Za-z0-9_]*(\\.[A-Za-z_][A-Za-z0-9_]*)+")
                .matches(packageName.text.toString().trim())) {
            missing += "معرّف الحزمة مثل com.example.app"
        }
        if (description.text.toString().trim().isBlank()) missing += "وصف الوظائف والمميزات"

        if (missing.isNotEmpty()) {
            return "أحتاج إلى ${missing.joinToString(" و")}، ثم سأجهز المواصفات."
        }
        if (normalized.contains("كود") || normalized.contains("عدل") || normalized.contains("غيّر")) {
            val file = java.io.File(filesDir, "custom-template.txt")
            file.writeText(
                findViewById<EditText>(R.id.codeEditor).text.toString(),
                Charsets.UTF_8
            )
        }
        return "تمت تحديث المواصفات للقالب «${template.selectedItem}»: ${appName.text}, واعتمدت الحزمة ${packageName.text}. يمكنك حفظها أو البناء عبر GitHub Actions."
    }

    private fun buildSpec(appName: String, packageName: String,
                          description: String, template: String): JSONObject =
        JSONObject()
            .put("appName", appName.trim())
            .put("packageName", packageName.trim())
            .put("description", description.trim().take(500))
            .put("template", template)

    private fun validateSpec(spec: JSONObject): String? {
        val appName = spec.optString("appName")
        val packageName = spec.optString("packageName")
        if (appName.isBlank() || appName.length > 50) {
            return "اسم التطبيق مطلوب وبحد أقصى 50 حرفاً"
        }
        if (!Regex("[A-Za-z_][A-Za-z0-9_]*(\\.[A-Za-z_][A-Za-z0-9_]*)+")
                .matches(packageName)) {
            return "معرّف الحزمة غير صالح"
        }
        return null
    }

    private fun localIpAddress(): String? =
        NetworkInterface.getNetworkInterfaces().toList()
            .flatMap { it.inetAddresses.toList() }
            .firstOrNull { !it.isLoopbackAddress && it.hostAddress?.contains(':') == false }
            ?.hostAddress

    private class EngineServer(address: String, port: Int, private val accessToken: String) :
        NanoHTTPD(address, port) {
        override fun serve(session: IHTTPSession): Response {
            val suppliedToken = session.parameters["token"]?.firstOrNull()
            if (suppliedToken != accessToken) {
                return newFixedLengthResponse(
                    Response.Status.UNAUTHORIZED,
                    "text/plain",
                    "رمز الوصول مطلوب"
                )
            }
            val html = """
                <!doctype html><html lang="ar" dir="rtl"><meta charset="utf-8">
                <title>محرك التطبيقات</title>
                <body style="font-family:sans-serif;padding:24px">
                <h1>محرك التطبيقات قيد التشغيل</h1>
                <p>الخادم يعمل على عنوان الشبكة المحلية $address فقط. الوصول عبر الإنترنت غير مفعل افتراضياً.</p>
                </body></html>
            """.trimIndent()
            return newFixedLengthResponse(Response.Status.OK, "text/html", html)
        }
    }
}
