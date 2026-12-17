package com.infernicantavit.translator

import android.app.RemoteInput
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent

/** Your English reply: translated on your PC, then sent through the chat app's own reply button. */
class ReplyReceiver : BroadcastReceiver() {
    override fun onReceive(ctx: Context, intent: Intent) {
        val chat = intent.getStringExtra(Chats.EXTRA_CHAT) ?: return
        val prefs = Prefs(ctx)
        when (intent.action) {
            LANG -> {
                prefs.setLangFor(chat, Prefs.next(prefs.langFor(chat)))
                Chats.show(ctx, chat, chat, "Replies to $chat now go out in ${prefs.langFor(chat)}.\n\n" +
                    (Chats.lastEnglish[chat] ?: ""), Chats.targets.containsKey(chat))
            }
            REPLY -> {
                val english = RemoteInput.getResultsFromIntent(intent)?.getCharSequence(Chats.KEY_REPLY)?.toString()?.trim()
                if (english.isNullOrEmpty()) return
                val target = Chats.targets[chat]
                val lang = prefs.langFor(chat)
                Chats.show(ctx, chat, chat, "Writing it in $lang…\n\nYou: $english", false)
                val pending = goAsync()
                Api.worker.execute {
                    try {
                        val r = Api.reply(prefs.server, english, lang, prefs.style)
                        when {
                            r == null -> Chats.show(ctx, chat, chat,
                                "I couldn't reach your PC, so nothing was sent.\n\nYou: $english", target != null)
                            target == null -> Chats.show(ctx, chat, chat,
                                "Open the chat and reply there, nothing was sent.\n\n${r.text}", false)
                            Chats.sendThroughApp(ctx, target, r.text) -> Chats.show(ctx, chat, "Sent to $chat",
                                "${r.text}\n\nIn English: ${r.back}", true)
                            else -> Chats.show(ctx, chat, chat,
                                "That chat's reply button has expired. Nothing was sent; reply after their next message.\n\n${r.text}", false)
                        }
                    } finally {
                        pending.finish()
                    }
                }
            }
        }
    }

    companion object {
        const val REPLY = "com.infernicantavit.translator.REPLY"
        const val LANG = "com.infernicantavit.translator.LANG"
    }
}
