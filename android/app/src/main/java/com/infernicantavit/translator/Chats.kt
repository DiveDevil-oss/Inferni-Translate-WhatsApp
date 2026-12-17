package com.infernicantavit.translator

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.RemoteInput
import android.content.Context
import android.content.Intent

/** The reply button of each chat's latest message, so a reply can go back through that app. */
object Chats {
    data class Target(val chat: String, val pkg: String, val action: Notification.Action, val notifKey: String)

    val targets = java.util.concurrent.ConcurrentHashMap<String, Target>()
    val lastEnglish = java.util.concurrent.ConcurrentHashMap<String, String>()

    const val CHANNEL = "translations"
    const val KEY_REPLY = "reply_en"
    const val EXTRA_CHAT = "chat"

    fun id(chat: String) = 1000 + (chat.hashCode() and 0x0fffffff)

    fun channel(ctx: Context) {
        val nm = ctx.getSystemService(NotificationManager::class.java)
        if (nm.getNotificationChannel(CHANNEL) == null) {
            // Low importance: shows quietly, never makes a sound or pops up.
            val ch = NotificationChannel(CHANNEL, "Translations", NotificationManager.IMPORTANCE_LOW)
            ch.description = "Messages in English, shown quietly"
            ch.setSound(null, null)
            ch.enableVibration(false)
            nm.createNotificationChannel(ch)
        }
    }

    /** Show (or update) the quiet English card for one chat. */
    fun show(ctx: Context, chat: String, title: String, body: String, canReply: Boolean) {
        channel(ctx)
        val prefs = Prefs(ctx)
        val lang = prefs.langFor(chat)
        val b = Notification.Builder(ctx, CHANNEL)
            .setSmallIcon(R.drawable.ic_note)
            .setColor(0xFFE8631C.toInt())
            .setContentTitle(title)
            .setContentText(body)
            .setStyle(Notification.BigTextStyle().bigText(body))
            .setOnlyAlertOnce(true)
            .setShowWhen(true)
            .setGroup("inferni-" + chat)
            .setContentIntent(PendingIntent.getActivity(ctx, 0, Intent(ctx, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE))
        if (canReply) {
            val input = RemoteInput.Builder(KEY_REPLY).setLabel("Write in English, sends in ${Prefs.code(lang)}").build()
            val replyIntent = PendingIntent.getBroadcast(ctx, id(chat),
                Intent(ctx, ReplyReceiver::class.java).setAction(ReplyReceiver.REPLY).putExtra(EXTRA_CHAT, chat),
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_MUTABLE)
            b.addAction(Notification.Action.Builder(null, "Reply in ${Prefs.code(lang)}", replyIntent)
                .addRemoteInput(input).setAllowGeneratedReplies(false).build())
        }
        val langIntent = PendingIntent.getBroadcast(ctx, id(chat) + 1,
            Intent(ctx, ReplyReceiver::class.java).setAction(ReplyReceiver.LANG).putExtra(EXTRA_CHAT, chat),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
        b.addAction(Notification.Action.Builder(null, "Language: ${Prefs.code(lang)}", langIntent).build())
        ctx.getSystemService(NotificationManager::class.java).notify(id(chat), b.build())
    }

    /** Put our text into the other app's own reply box and press its send, like a smartwatch does. */
    fun sendThroughApp(ctx: Context, target: Target, text: String): Boolean = try {
        val inputs = target.action.remoteInputs ?: emptyArray()
        val results = android.os.Bundle()
        for (ri in inputs) results.putCharSequence(ri.resultKey, text)
        val intent = Intent()
        RemoteInput.addResultsToIntent(inputs, intent, results)
        target.action.actionIntent.send(ctx, 0, intent)
        true
    } catch (e: Exception) {
        false
    }
}
