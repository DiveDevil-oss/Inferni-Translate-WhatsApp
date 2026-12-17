package com.infernicantavit.translator

import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.Executors

/** Talks to Inferni Translator on your PC (over Tailscale). Nothing goes anywhere else. */
object Api {
    val worker = Executors.newSingleThreadExecutor()

    private fun call(server: String, path: String, body: JSONObject? = null): JSONObject? {
        if (server.isBlank()) return null
        return try {
            val c = URL(server + path).openConnection() as HttpURLConnection
            c.connectTimeout = 8000
            c.readTimeout = 90000
            if (body != null) {
                c.requestMethod = "POST"
                c.doOutput = true
                c.setRequestProperty("Content-Type", "application/json; charset=utf-8")
                c.outputStream.use { it.write(body.toString().toByteArray(Charsets.UTF_8)) }
            }
            if (c.responseCode != 200) return null
            JSONObject(c.inputStream.bufferedReader(Charsets.UTF_8).readText())
        } catch (e: Exception) {
            null
        }
    }

    fun health(server: String) = call(server, "/health")

    /** Their message in English, or null if it was already English / the PC can't be reached. */
    data class Incoming(val english: String?, val reachable: Boolean, val language: String? = null)

    fun incoming(server: String, text: String): Incoming {
        val r = call(server, "/incoming", JSONObject().put("text", text)) ?: return Incoming(null, false)
        if (r.optBoolean("skip") || r.optBoolean("resting")) return Incoming(null, true)
        return Incoming(r.optString("english").ifBlank { null }, true, r.optString("language").ifBlank { null })
    }

    data class Reply(val text: String, val back: String)

    fun reply(server: String, text: String, lang: String, style: String): Reply? {
        val r = call(server, "/reply", JSONObject().put("text", text).put("lang", lang).put("style", style)) ?: return null
        val t = r.optString("text")
        if (t.isBlank() || r.optBoolean("resting")) return null
        return Reply(t, r.optString("back").ifBlank { text })
    }
}
