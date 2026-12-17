package com.infernicantavit.translator

import android.Manifest
import android.app.Activity
import android.content.ClipData
import android.content.ClipboardManager
import android.content.ComponentName
import android.content.Intent
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.*

/** Settings and a quick translator. Calm and simple. */
class MainActivity : Activity() {
    private lateinit var prefs: Prefs
    private lateinit var status: TextView
    private val orange = Color.parseColor("#E8631C")

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        prefs = Prefs(this)
        if (Build.VERSION.SDK_INT >= 33) requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 1)
        build()
        intent?.getStringExtra(Intent.EXTRA_TEXT)?.let { shared -> quickIn.setText(shared); translateIn() }
    }

    override fun onResume() { super.onResume(); refreshStatus() }

    // ------------------------------------------------------------ layout
    private lateinit var root: LinearLayout
    private lateinit var quickIn: EditText
    private lateinit var quickOut: TextView
    private lateinit var replyIn: EditText
    private lateinit var replyOut: TextView
    private lateinit var chatsBox: LinearLayout

    private fun dp(v: Int) = (v * resources.displayMetrics.density).toInt()
    private fun text(t: String, size: Float = 15f, color: Int = Color.parseColor("#EEEEEE"), bold: Boolean = false) =
        TextView(this).apply { text = t; textSize = size; setTextColor(color); if (bold) typeface = Typeface.DEFAULT_BOLD
            setPadding(0, dp(4), 0, dp(4)) }
    private fun heading(t: String) = text(t, 13f, orange, true).apply { letterSpacing = 0.08f; setPadding(0, dp(18), 0, dp(6)) }
    private fun card(): LinearLayout = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL; setPadding(dp(14), dp(12), dp(14), dp(12))
        background = GradientDrawable().apply { setColor(Color.parseColor("#141414")); cornerRadius = dp(16).toFloat()
            setStroke(dp(1), Color.parseColor("#2A1A12")) }
        layoutParams = LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(10) }
    }
    private fun button(t: String, main: Boolean = false, click: () -> Unit) = Button(this).apply {
        text = t; isAllCaps = false; textSize = 15f; setTextColor(Color.WHITE)
        background = GradientDrawable().apply { setColor(if (main) Color.parseColor("#C7520F") else Color.parseColor("#1F1F1F"))
            cornerRadius = dp(24).toFloat(); setStroke(dp(1), if (main) Color.parseColor("#C7520F") else Color.parseColor("#3A3A3A")) }
        layoutParams = LinearLayout.LayoutParams(-1, dp(48)).apply { topMargin = dp(8) }
        setOnClickListener { click() }
    }
    private fun input(hint: String, lines: Int = 2) = EditText(this).apply {
        this.hint = hint; setHintTextColor(Color.GRAY); setTextColor(Color.WHITE); minLines = lines; gravity = Gravity.TOP
        background = GradientDrawable().apply { setColor(Color.parseColor("#1C1C1C")); cornerRadius = dp(12).toFloat()
            setStroke(dp(1), Color.parseColor("#333333")) }
        setPadding(dp(12), dp(10), dp(12), dp(10))
    }
    private fun spinner(items: List<String>, selected: Int, onPick: (Int) -> Unit) = Spinner(this).apply {
        adapter = object : ArrayAdapter<String>(this@MainActivity, android.R.layout.simple_spinner_dropdown_item, items) {
            override fun getView(p: Int, c: View?, parent: ViewGroup) =
                (super.getView(p, c, parent) as TextView).apply { setTextColor(Color.WHITE) }
        }
        setSelection(selected)
        onItemSelectedListener = object : AdapterView.OnItemSelectedListener {
            override fun onItemSelected(a: AdapterView<*>?, v: View?, pos: Int, id: Long) = onPick(pos)
            override fun onNothingSelected(a: AdapterView<*>?) {}
        }
    }

    private fun build() {
        root = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(16), dp(20), dp(16), dp(40)) }
        val scroll = ScrollView(this).apply { setBackgroundColor(Color.parseColor("#0B0B0B")); addView(root) }
        setContentView(scroll)

        root.addView(text("INFERNI TRANSLATOR", 16f, orange, true).apply { letterSpacing = 0.2f })
        status = text("", 13f, Color.parseColor("#AAAAAA"))
        root.addView(status)

        // Reading their messages
        root.addView(heading("THEIR MESSAGE"))
        val c1 = card(); root.addView(c1)
        quickIn = input("Paste a message, or share one to this app")
        quickOut = text("", 16f)
        c1.addView(quickIn)
        c1.addView(button("Show in English", true) { translateIn() })
        c1.addView(quickOut)

        // Writing a reply
        root.addView(heading("YOUR REPLY"))
        val c2 = card(); root.addView(c2)
        replyIn = input("Write in English")
        replyOut = text("", 16f).apply { setTextIsSelectable(true) }
        val langs = Prefs.LANGS.map { "${it.second}  ${it.first}" }
        c2.addView(replyIn)
        c2.addView(spinner(langs, Prefs.LANGS.indexOfFirst { it.first == prefs.defaultLang }.coerceAtLeast(0)) {
            prefs.defaultLang = Prefs.LANGS[it].first })
        c2.addView(button("Translate", true) { translateOut() })
        c2.addView(replyOut)
        c2.addView(button("Send in WhatsApp") {
            val t = replyOut.tag as? String ?: return@button
            startActivity(Intent(Intent.ACTION_SEND).setType("text/plain").setPackage("com.whatsapp").putExtra(Intent.EXTRA_TEXT, t)
                .let { if (it.resolveActivity(packageManager) != null) it else Intent.createChooser(Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, t), "Send") })
        })
        c2.addView(button("Copy") {
            val t = replyOut.tag as? String ?: return@button
            getSystemService(ClipboardManager::class.java).setPrimaryClip(ClipData.newPlainText("reply", t))
            Toast.makeText(this, "Copied", Toast.LENGTH_SHORT).show()
        })

        // Settings
        root.addView(heading("SET UP"))
        val c3 = card(); root.addView(c3)
        c3.addView(text("Your PC's address (from Phone access.bat)", 13f, Color.parseColor("#AAAAAA")))
        val server = input("https://your-pc.your-tailnet.ts.net:8443", 1).apply { setText(prefs.server); isSingleLine = true }
        c3.addView(server)
        c3.addView(button("Save and test", true) { prefs.server = server.text.toString(); refreshStatus(test = true) })
        c3.addView(button("Allow reading notifications") {
            startActivity(Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS)) })
        c3.addView(text("Reply style", 13f, Color.parseColor("#AAAAAA")))
        c3.addView(spinner(listOf("Casual (family and friends)", "Polite (older relatives)"),
            if (prefs.style == "polite") 1 else 0) { prefs.style = if (it == 1) "polite" else "family" })
        c3.addView(text("Translate messages from", 13f, Color.parseColor("#AAAAAA")))
        for ((pkg, name, _) in Prefs.APPS) c3.addView(CheckBox(this).apply {
            text = name; setTextColor(Color.WHITE); isChecked = prefs.watched(pkg)
            setOnCheckedChangeListener { _, on -> prefs.setWatched(pkg, on) } })
        c3.addView(CheckBox(this).apply {
            text = "Hide the app's own notification when I show the English"; setTextColor(Color.WHITE)
            isChecked = prefs.hideOriginal; setOnCheckedChangeListener { _, on -> prefs.hideOriginal = on } })

        // Per-chat languages
        root.addView(heading("CHATS"))
        chatsBox = card(); root.addView(chatsBox)
        refreshChats()
    }

    private fun refreshChats() {
        chatsBox.removeAllViews()
        val chats = prefs.chats()
        if (chats.isEmpty()) { chatsBox.addView(text("Chats appear here after their first message. Tap one to change its reply language.", 13f, Color.parseColor("#AAAAAA"))); return }
        for (chat in chats) chatsBox.addView(text("$chat  →  ${prefs.langFor(chat)}").apply {
            setPadding(0, dp(10), 0, dp(10))
            setOnClickListener { prefs.setLangFor(chat, Prefs.next(prefs.langFor(chat))); refreshChats() } })
    }

    private fun listening(): Boolean {
        val flat = Settings.Secure.getString(contentResolver, "enabled_notification_listeners") ?: return false
        return flat.contains(ComponentName(this, TranslatorService::class.java).flattenToString())
    }

    private fun refreshStatus(test: Boolean = false) {
        val bits = mutableListOf<String>()
        bits += if (listening()) "Reading notifications: on" else "Reading notifications: off (tap Allow below)"
        if (prefs.server.isBlank()) { bits += "PC: not set yet"; status.text = bits.joinToString("\n"); return }
        status.text = (bits + "PC: checking…").joinToString("\n")
        Api.worker.execute {
            val h = Api.health(prefs.server)
            val pc = when {
                h == null -> "PC: can't reach it. Is Start Translator.bat running and Tailscale on?"
                !h.optBoolean("ai") -> "PC: connected, but Gemma is not running"
                else -> "PC: connected, Gemma ready"
            }
            runOnUiThread { status.text = (bits + pc).joinToString("\n"); if (test) Toast.makeText(this, pc, Toast.LENGTH_SHORT).show() }
        }
    }

    private fun translateIn() {
        val t = quickIn.text.toString().trim(); if (t.isEmpty()) return
        quickOut.text = "Translating…"
        Api.worker.execute {
            val r = Api.incoming(prefs.server, t)
            runOnUiThread { quickOut.text = r.english ?: if (r.reachable) "That one is already in English." else "I can't reach your PC." }
        }
    }

    private fun translateOut() {
        val t = replyIn.text.toString().trim(); if (t.isEmpty()) return
        replyOut.text = "Writing it the way they would say it…"; replyOut.tag = null
        Api.worker.execute {
            val r = Api.reply(prefs.server, t, prefs.defaultLang, prefs.style)
            runOnUiThread {
                if (r == null) replyOut.text = "I can't reach your PC, or Gemma is resting."
                else { replyOut.text = "${r.text}\n\nIn English: ${r.back}"; replyOut.tag = r.text }
            }
        }
    }
}
