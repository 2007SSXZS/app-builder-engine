package com.appbuilder.engine

import android.app.Activity
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.os.Build
import android.provider.Settings
import android.widget.ArrayAdapter
import android.widget.Button
import android.widget.EditText
import android.widget.Spinner
import android.widget.TextView
import android.graphics.Typeface
import androidx.core.content.FileProvider
import fi.iki.elonen.NanoHTTPD
import org.json.JSONObject
import java.net.NetworkInterface
import java.net.HttpURLConnection
import java.net.URL
import java.util.UUID
import android.text.method.ScrollingMovementMethod
import android.provider.OpenableColumns
import java.io.FileOutputStream
import java.io.File
import java.util.zip.ZipInputStream

class MainActivity : Activity() {
    private var server: EngineServer? = null
    private val modelImportRequest = 7101
    private val sourceLimit = 30_000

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
        val githubToken = findViewById<EditText>(R.id.githubToken)
        chatLog.movementMethod = ScrollingMovementMethod()
        codeEditor.typeface = Typeface.MONOSPACE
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
        val sourceFile = File(filesDir, "MainActivity.java")
        codeEditor.setText(
            if (sourceFile.isFile) sourceFile.readText(Charsets.UTF_8)
            else starterActivity(packageName.text.toString())
        )
        val installButton = findViewById<Button>(R.id.installButton)
        installButton.visibility =
            if (File(filesDir, "builds/app-debug.apk").isFile) android.view.View.VISIBLE
            else android.view.View.GONE
        installButton.setOnClickListener { installBuiltApk() }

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
            if (source.length > sourceLimit || source.toByteArray(Charsets.UTF_8).size > 45_000) {
                status.text = "الكود طويل جداً؛ الحد الأقصى $sourceLimit حرفاً و45 كيلوبايت"
                return@setOnClickListener
            }
            sourceFile.writeText(source, Charsets.UTF_8)
            status.text = "تم حفظ MainActivity.java على هذا الجهاز"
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

        val buildButton = findViewById<Button>(R.id.buildButton)
        buildButton.setOnClickListener {
            val spec = buildSpec(appName.text.toString(), packageName.text.toString(),
                description.text.toString(), template.selectedItem.toString())
            val error = validateSpec(spec)
            if (error != null) {
                status.text = error
                return@setOnClickListener
            }
            val source = codeEditor.text.toString()
            val sourceBytes = source.toByteArray(Charsets.UTF_8)
            val token = githubToken.text.toString().trim()
            val packageDeclaration = Regex("""(?m)^\s*package\s+([\w.]+)\s*;""")
                .find(source)?.groupValues?.getOrNull(1)
            if (source.isBlank() || source.length > sourceLimit || sourceBytes.size > 45_000) {
                status.text = "اكتب كود Java صالحاً (حتى $sourceLimit حرفاً و45 كيلوبايت) قبل البناء"
                return@setOnClickListener
            }
            if (packageDeclaration != packageName.text.toString().trim()) {
                status.text = "يجب أن يطابق تعريف package في Java معرّف الحزمة أعلاه"
                return@setOnClickListener
            }
            if (token.isBlank()) {
                status.text = "أدخل رمز GitHub مؤقتاً بصلاحية Actions: write"
                return@setOnClickListener
            }
            sourceFile.writeText(source, Charsets.UTF_8)
            File(filesDir, "app-spec.json").writeText(spec.toString(2), Charsets.UTF_8)
            githubToken.text.clear()
            buildButton.isEnabled = false
            status.text = "جارٍ بدء البناء على GitHub Actions..."
            Thread {
                try {
                    buildAndDownloadApk(spec, source, token) { message ->
                        runOnUiThread { status.text = message }
                    }
                    runOnUiThread {
                        installButton.visibility = android.view.View.VISIBLE
                        status.text = "اكتمل البناء. APK جاهز؛ اضغط «تثبيت APK» للمتابعة."
                    }
                } catch (error: Exception) {
                    runOnUiThread { status.text = error.message ?: "تعذر بناء APK" }
                } finally {
                    runOnUiThread { buildButton.isEnabled = true }
                }
            }.start()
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

    private fun starterActivity(packageName: String): String = """
        package $packageName;

        import android.app.Activity;
        import android.os.Bundle;
        import android.widget.TextView;

        public class MainActivity extends Activity {
            @Override
            protected void onCreate(Bundle savedInstanceState) {
                super.onCreate(savedInstanceState);
                TextView greeting = new TextView(this);
                greeting.setText("مرحباً من تطبيقي");
                greeting.setTextSize(24);
                setContentView(greeting);
            }
        }
    """.trimIndent()

    private fun buildAndDownloadApk(
        spec: JSONObject,
        source: String,
        token: String,
        report: (String) -> Unit
    ) {
        val buildId = UUID.randomUUID().toString()
        val sourceBase64 = android.util.Base64.encodeToString(
            source.toByteArray(Charsets.UTF_8),
            android.util.Base64.NO_WRAP
        )
        val inputs = JSONObject()
            .put("app_name", spec.getString("appName"))
            .put("package_name", spec.getString("packageName"))
            .put("app_description", spec.getString("description"))
            .put("app_template", spec.getString("template"))
            .put("activity_source_b64", sourceBase64)
            .put("build_id", buildId)
        githubRequest(
            "POST",
            "https://api.github.com/repos/2007SSXZS/app-builder-engine/actions/workflows/build.yml/dispatches",
            token,
            JSONObject().put("ref", "main").put("inputs", inputs)
        )

        report("تم إرسال البناء؛ انتظر اكتماله...")
        val runUrl = "https://github.com/2007SSXZS/app-builder-engine/actions"
        var run: JSONObject? = null
        var attempts = 0
        while (attempts < 180) {
            Thread.sleep(5_000)
            val runs = githubRequest(
                "GET",
                "https://api.github.com/repos/2007SSXZS/app-builder-engine/actions/workflows/build.yml/runs?event=workflow_dispatch&branch=main&per_page=20",
                token
            ).getJSONArray("workflow_runs")
            for (index in 0 until runs.length()) {
                val candidate = runs.getJSONObject(index)
                if (candidate.optString("display_title") == "Build APK $buildId") {
                    run = candidate
                    break
                }
            }
            val current = run
            if (current != null) {
                if (current.optString("status") == "completed") {
                    if (current.optString("conclusion") != "success") {
                        throw IllegalStateException(
                            "فشل بناء APK. تفاصيل التشغيل: ${current.optString("html_url", runUrl)}"
                        )
                    }
                    break
                }
                report("البناء قيد التنفيذ...")
            }
            attempts++
        }
        val completedRun = run ?: throw IllegalStateException("انتهت مهلة انتظار البناء. راجع: $runUrl")
        if (completedRun.optString("status") != "completed" ||
            completedRun.optString("conclusion") != "success") {
            throw IllegalStateException("انتهت مهلة البناء. راجع: ${completedRun.optString("html_url", runUrl)}")
        }
        report("نجح البناء؛ جارٍ تنزيل APK...")
        downloadApk(completedRun.getLong("id"), token)
    }

    private fun githubRequest(
        method: String,
        address: String,
        token: String,
        body: JSONObject? = null
    ): JSONObject {
        val connection = (URL(address).openConnection() as HttpURLConnection).apply {
            requestMethod = method
            connectTimeout = 20_000
            readTimeout = 40_000
            setRequestProperty("Accept", "application/vnd.github+json")
            setRequestProperty("Authorization", "Bearer $token")
            setRequestProperty("X-GitHub-Api-Version", "2022-11-28")
            if (body != null) {
                doOutput = true
                setRequestProperty("Content-Type", "application/json; charset=utf-8")
            }
        }
        try {
            if (body != null) {
                connection.outputStream.use {
                    it.write(body.toString().toByteArray(Charsets.UTF_8))
                }
            }
            val code = connection.responseCode
            if (method == "POST" && code == HttpURLConnection.HTTP_NO_CONTENT) {
                return JSONObject()
            }
            val response = (if (code in 200..299) connection.inputStream
                else connection.errorStream)?.bufferedReader(Charsets.UTF_8)?.use { it.readText() }.orEmpty()
            if (code !in 200..299) {
                throw IllegalStateException(
                    if (response.isBlank()) "فشل طلب GitHub (HTTP $code)"
                    else "رفض GitHub الطلب (HTTP $code): ${response.take(240)}"
                )
            }
            return JSONObject(response)
        } finally {
            connection.disconnect()
        }
    }

    private fun downloadApk(runId: Long, token: String) {
        val artifacts = githubRequest(
            "GET",
            "https://api.github.com/repos/2007SSXZS/app-builder-engine/actions/runs/$runId/artifacts?per_page=100",
            token
        ).getJSONArray("artifacts")
        val artifact = (0 until artifacts.length())
            .map { artifacts.getJSONObject(it) }
            .firstOrNull { it.optString("name") == "android-app-output" && !it.optBoolean("expired") }
            ?: throw IllegalStateException("نجح البناء لكن لم يُعثر على ملف APK ضمن الأثر")

        val connection = (URL(
            "https://api.github.com/repos/2007SSXZS/app-builder-engine/actions/artifacts/${artifact.getLong("id")}/zip"
        ).openConnection() as HttpURLConnection).apply {
            connectTimeout = 20_000
            readTimeout = 60_000
            instanceFollowRedirects = false
            setRequestProperty("Accept", "application/vnd.github+json")
            setRequestProperty("Authorization", "Bearer $token")
            setRequestProperty("X-GitHub-Api-Version", "2022-11-28")
        }
        val downloadUrl = try {
            if (connection.responseCode !in listOf(301, 302, 303, 307, 308)) {
                throw IllegalStateException("تعذر تنزيل أثر APK (HTTP ${connection.responseCode})")
            }
            connection.getHeaderField("Location")
                ?: throw IllegalStateException("لم يُرجع GitHub رابط تنزيل APK")
        } finally {
            connection.disconnect()
        }

        val destination = File(filesDir, "builds/app-debug.apk")
        destination.parentFile?.mkdirs()
        val temporary = File(destination.parentFile, "app-debug.apk.tmp")
        try {
            val download = URL(downloadUrl).openConnection().apply {
                connectTimeout = 20_000
                readTimeout = 120_000
            }
            ZipInputStream(download.getInputStream()).use { zip ->
                var found = false
                var entry = zip.nextEntry
                while (entry != null) {
                    if (!entry.isDirectory && entry.name.substringAfterLast('/') == "app-debug.apk") {
                        FileOutputStream(temporary).use { output ->
                            val buffer = ByteArray(16 * 1024)
                            var total = 0L
                            while (true) {
                                val count = zip.read(buffer)
                                if (count < 0) break
                                total += count
                                if (total > 200L * 1024 * 1024) {
                                    throw IllegalStateException("حجم APK يتجاوز الحد المسموح")
                                }
                                output.write(buffer, 0, count)
                            }
                        }
                        found = true
                        break
                    }
                    zip.closeEntry()
                    entry = zip.nextEntry
                }
                if (!found) throw IllegalStateException("لم يتضمن الأثر ملف app-debug.apk")
            }
            if (destination.exists() && !destination.delete()) {
                throw IllegalStateException("تعذر استبدال ملف APK السابق")
            }
            if (!temporary.renameTo(destination)) {
                throw IllegalStateException("تعذر حفظ ملف APK على الجهاز")
            }
        } finally {
            temporary.delete()
        }
    }

    private fun installBuiltApk() {
        val apk = File(filesDir, "builds/app-debug.apk")
        if (!apk.isFile) {
            findViewById<TextView>(R.id.statusText).text = "ابنِ APK أولاً"
            return
        }
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O &&
            !packageManager.canRequestPackageInstalls()) {
            startActivity(
                Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:$packageName"))
            )
            findViewById<TextView>(R.id.statusText).text =
                "اسمح لهذا التطبيق بتثبيت التطبيقات، ثم اضغط «تثبيت APK» مرة أخرى."
            return
        }
        val uri = FileProvider.getUriForFile(this, "$packageName.fileprovider", apk)
        startActivity(
            Intent(Intent.ACTION_VIEW)
                .setDataAndType(uri, "application/vnd.android.package-archive")
                .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        )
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
        return "تمت تحديث المواصفات للقالب «${template.selectedItem}»: ${appName.text}, واعتمدت الحزمة ${packageName.text}. احفظ كود Java ثم أدخل رمز GitHub المؤقت للبناء."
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
