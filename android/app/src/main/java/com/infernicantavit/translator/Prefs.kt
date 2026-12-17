package com.infernicantavit.translator

import android.content.Context

/** Settings, kept on the phone. */
class Prefs(context: Context) {
    private val p = context.getSharedPreferences("inferni", Context.MODE_PRIVATE)

    var server: String
        get() = p.getString("server", "") ?: ""
        set(v) = p.edit().putString("server", v.trim().trimEnd('/')).apply()

    var defaultLang: String
        get() = p.getString("lang", "Polish") ?: "Polish"
        set(v) = p.edit().putString("lang", v).apply()

    var style: String
        get() = p.getString("style", "family") ?: "family"
        set(v) = p.edit().putString("style", v).apply()

    var hideOriginal: Boolean
        get() = p.getBoolean("hideOriginal", false)
        set(v) = p.edit().putBoolean("hideOriginal", v).apply()

    fun watched(pkg: String): Boolean = p.getBoolean("app:$pkg", APPS.first { it.first == pkg }.third)
    fun setWatched(pkg: String, on: Boolean) = p.edit().putBoolean("app:$pkg", on).apply()

    fun langFor(chat: String): String = p.getString("chat:$chat", null) ?: defaultLang
    fun setLangFor(chat: String, lang: String) {
        p.edit().putString("chat:$chat", lang).apply()
        val chats = p.getStringSet("chats", emptySet())!!.toMutableSet().apply { add(chat) }
        p.edit().putStringSet("chats", chats).apply()
    }
    fun rememberChat(chat: String) {
        val chats = p.getStringSet("chats", emptySet())!!
        if (chat !in chats) p.edit().putStringSet("chats", chats + chat).apply()
    }
    fun chats(): List<String> = p.getStringSet("chats", emptySet())!!.sorted()

    companion object {
        val LANGS = listOf(
            "Polish" to "PL", "German" to "DE", "Swedish" to "SV", "Dutch" to "NL",
            "Flemish" to "BE-NL", "Belgian French" to "BE-FR", "Romanian" to "RO",
        )
        fun code(lang: String) = LANGS.firstOrNull { it.first == lang }?.second ?: lang
        /** Their language as the AI names it, matched to ours. Dutch stays Flemish for Belgian chats. */
        fun match(name: String?, current: String): String? {
            val n = name?.lowercase() ?: return null
            if ("flemish" in n || ("dutch" in n && current == "Flemish")) return "Flemish"
            if ("dutch" in n) return "Dutch"
            if ("french" in n) return "Belgian French"
            return LANGS.firstOrNull { it.first.lowercase() in n }?.first
        }
        fun next(lang: String): String {
            val i = LANGS.indexOfFirst { it.first == lang }
            return LANGS[(i + 1).mod(LANGS.size)].first
        }

        /** package, name, on by default */
        val APPS = listOf(
            Triple("com.whatsapp", "WhatsApp", true),
            Triple("com.whatsapp.w4b", "WhatsApp Business", true),
            Triple("com.facebook.orca", "Messenger", true),
            Triple("org.thoughtcrime.securesms", "Signal", true),
            Triple("com.google.android.apps.messaging", "Google Messages", true),
            Triple("com.samsung.android.messaging", "Samsung Messages", true),
        )
    }
}
