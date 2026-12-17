package com.infernicantavit.translator

import android.app.Notification
import android.os.Bundle
import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification

/** Reads new chat messages from the apps you choose, and shows them in English. Reads only, never sends by itself. */
class TranslatorService : NotificationListenerService() {
    private val seen = LinkedHashSet<String>()

    override fun onNotificationPosted(sbn: StatusBarNotification) {
        val prefs = Prefs(this)
        if (sbn.packageName == packageName) return
        if (Prefs.APPS.none { it.first == sbn.packageName } || !prefs.watched(sbn.packageName)) return
        val n = sbn.notification
        if (n.flags and Notification.FLAG_GROUP_SUMMARY != 0) return
        val msg = latestMessage(n.extras) ?: return
        val chat = (n.extras.getCharSequence(Notification.EXTRA_CONVERSATION_TITLE)
            ?: n.extras.getCharSequence(Notification.EXTRA_TITLE))?.toString()?.trim() ?: return
        if (chat.isBlank() || msg.text.isBlank()) return
        if (Regex("^\\d+ new messages?$|^Checking for new messages|^WhatsApp Web is currently active").containsMatchIn(msg.text)) return

        val dedupe = "$chat|${msg.text}"
        synchronized(seen) {
            if (!seen.add(dedupe)) return
            if (seen.size > 300) seen.remove(seen.first())
        }

        val withInput = n.actions?.filter { !it.remoteInputs.isNullOrEmpty() }.orEmpty()
        val reply = withInput.firstOrNull { it.semanticAction == Notification.Action.SEMANTIC_ACTION_REPLY } ?: withInput.firstOrNull()
        if (reply != null) Chats.targets[chat] = Chats.Target(chat, sbn.packageName, reply, sbn.key)
        prefs.rememberChat(chat)

        // Only emoji, numbers or links: nothing to translate.
        if (!Regex("\\p{L}").containsMatchIn(msg.text.replace(Regex("https?://\\S+"), ""))) return
        val key = sbn.key
        Api.worker.execute {
            val r = Api.incoming(prefs.server, msg.text)
            if (r.english == null) return@execute // already English, or PC not reachable: stay quiet
            // Each chat remembers its language and updates itself from their newest message.
            Prefs.match(r.language, prefs.langFor(chat))?.let { if (it != prefs.langFor(chat)) prefs.setLangFor(chat, it) }
            val who = if (msg.sender.isNullOrBlank() || msg.sender == chat) chat else "${msg.sender} · $chat"
            Chats.lastEnglish[chat] = r.english
            Chats.show(this, chat, who, "${r.english}\n\n${msg.text}", reply != null)
            if (prefs.hideOriginal) try { cancelNotification(key) } catch (_: Exception) {}
        }
    }

    data class Msg(val text: String, val sender: String?)

    private fun latestMessage(extras: Bundle): Msg? {
        @Suppress("DEPRECATION")
        val arr = extras.getParcelableArray(Notification.EXTRA_MESSAGES)
        if (!arr.isNullOrEmpty()) {
            val last = arr.last() as? Bundle
            if (last != null) {
                val text = last.getCharSequence("text")?.toString()
                @Suppress("DEPRECATION")
                val person = last.getParcelable<android.app.Person>("sender_person")
                val sender = person?.name?.toString() ?: last.getCharSequence("sender")?.toString()
                if (!text.isNullOrBlank()) return Msg(text, sender)
            }
        }
        val text = (extras.getCharSequence(Notification.EXTRA_BIG_TEXT) ?: extras.getCharSequence(Notification.EXTRA_TEXT))?.toString()
        return if (text.isNullOrBlank()) null else Msg(text, null)
    }
}
