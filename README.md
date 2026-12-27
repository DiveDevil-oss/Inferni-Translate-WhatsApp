# Inferni Translator

Read WhatsApp messages in English, and reply in natural, everyday Polish, German, Swedish, Dutch, Flemish, Belgian French or Romanian.
Everything runs on your own PC with a free local AI (Gemma in Ollama). Your chats never go to a cloud service.
Nothing is sent unless T is on and you press Enter.

> Not made by or connected to WhatsApp or Meta. It only reads what is on your screen and types in the message box,
> but WhatsApp does not support add-ons, so use it at your own risk.

## What you need
- Windows 10 or 11 and Google Chrome
- [Python](https://www.python.org/downloads/) 3.11 or newer (tick **Add python.exe to PATH** when installing)
- [Ollama](https://ollama.com/download), then run this once (about an 8 GB download):
  ```powershell
  ollama pull gemma4:12b
  ```
- A graphics card with about 12 GB of memory for quick answers. With less, use a smaller Gemma model: set
  `OLLAMA_MODEL` and `REPLY_MODEL` in `.env`.

Get the code with the green **Code** button on GitHub → **Download ZIP**, and unzip it to a folder you keep.

## Start it
1. Double-click **Start Translator.bat**. Leave the window open. (First run sets things up.)
2. In Chrome open `chrome://extensions`, turn on **Developer mode** (top right), click **Load unpacked**
   and pick the `extension` folder in here. Do this once.
3. Open https://web.whatsapp.com (refresh it if it was already open).

## Desktop shortcut (WhatsApp in its own window)
The WhatsApp Windows app cannot take add-ons, so Inferni opens WhatsApp in its own app window from Chrome instead,
with the translator built in. It looks and works like the desktop app.
1. Double-click **Start Translator.bat** once (first-time setup), then close it.
2. Double-click **Make desktop shortcuts.bat**.
   It can also start the translator quietly with Windows (it asks; tray icon only, no windows).
3. Use **Inferni WhatsApp** on your desktop: it starts the translator quietly (no black window), adds a small
   Inferni icon by the clock, and opens WhatsApp. The tray icon: double-click opens WhatsApp; right-click for
   Learned phrases, Restart translator, Stop and close. If the translator ever stops, the tray wakes it again.
   **Stop Inferni Translator** switches everything off.
WhatsApp Web only runs in one window at a time, so use this window rather than a Chrome tab.

## Using it
In the chat's top bar there is a **T** button.
- **T on (orange):** the chat becomes three lanes: their messages on the left, the English in the middle
  (orange for theirs, green for yours), your messages on the right. Your own messages show the exact English
  you typed. To make room, bubbles get a little narrower while T is on (just a style, WhatsApp is unchanged). Type in WhatsApp's own box
  in English and press Enter: it goes out in natural Polish, German or Swedish, and the box is clear for the next one.
  A message already in the chat's language is sent as it is. Shift+Enter makes a new line. A small card shows what you sent and what it means in English.
- **Language button (PL, DE, SV, NL, BE-NL, BE-FR, RO):** click it to pick the reply language. Remembered per chat.
- **Ideas:** three short replies that fit the chat, in English and their language. Tap one to send it.
- **Catch up:** a calm summary of the chat in English (what was said, anything they are waiting for).
- The AI always sees the last few messages, so names, jokes and "it" or "there" are understood.
- **Casual / Polite:** Polite is for older relatives or people you do not know well.
- **Teach a better way:** on the sent card. If a friend or relative says "we'd say it like this", save it.
  It goes into `data/<language>-phrases.md` and the AI follows that style from then on.
- **T off (grey):** WhatsApp works exactly as normal.
- Click the extension's icon in Chrome to see everything it has learned.

The extension never changes WhatsApp's page. Labels are drawn on Inferni's own see-through layer, and your reply
goes into the message box the same way a paste does.

## Check translations (free, gets better over time)
Right-click the tray icon → **Check translations** (or open http://localhost:8778/review on this PC).
- About 3 minutes after a chat goes quiet, the local AI takes a second look at what it translated. No paid AI, and it
  only runs while the model is still loaded from your chat.
- Doubtful ones show up with a better version. **Learn this** saves it, **It was fine** clears it. Nothing is learned
  without you. The same AI is checking itself, so ask a native speaker if you are unsure.
- Notes stay in `data/review.json` on this PC for 14 days at most. The page does not open over Tailscale.

## Settings (`.env`, made from `.env.example`)
| Setting | What it does |
|---|---|
| `YOUR_NAME` | Optional. Your first name, so the AI knows when a chat is about you. |
| `FAMILY_LANGUAGE` | The language you reply in until you pick another one (`Polish`). |
| `OLLAMA_MODEL`, `REPLY_MODEL` | The local AI for reading and for replies (`gemma4:12b`). |
| `OLLAMA_URL` | Where Ollama runs (`http://localhost:11434`). |
| `OLLAMA_NUM_CTX` | How much text the AI keeps in mind (32768). Lower it, for example to 8192, if your graphics card runs out of memory. If another program already loaded the model with 8192 or more, that size is used. |
| `TRANSLATOR_PORT` | Leave it at 8778: the extension expects that. |

## Tests
`.venv\Scripts\python.exe -m pytest`

## Better grammar: the Inferni Speaker model
`Modelfile` holds a Polish, German, Swedish, Dutch, Flemish, Belgian French and Romanian grammar and texting-style guide (cases, verbs of motion, du/Sie,
ty/wy, word order, natural phrases, common English mistakes to avoid). Double-click **Build language model.bat**
once: it makes `inferni-speaker` (Gemma 4 12B plus the guide, no download needed) and switches replies to it.
Restart Start Translator.bat afterwards. Edit `Modelfile` and build again any time.

## On your Android phone
1. Install the Tailscale app on the phone and sign in (same account as this PC).
2. On this PC double-click **Phone access.bat** (shares it on your Tailscale network only).
3. On the phone open the address it shows, plus `/phone`, in Chrome. Menu → **Add to Home screen → Install**.

Then:
- **Reading:** in WhatsApp long-press a message → Copy, open Translator and press **Paste**: the English shows.
  Anything you Share to Translator from other apps is translated straight away.
- **Replying:** write in English, pick the language, Translate, then **Send in WhatsApp**: WhatsApp opens with
  the message ready, you pick the chat and tap send.

## Android app (reads and replies from notifications)
The source is in `android/`; build it yourself (see below). Needs **Phone access.bat** running on the PC and Tailscale on the phone.
1. Copy the APK you built to the phone and open it to install (allow "install unknown apps" for your file manager).
2. Android blocks notification access for sideloaded apps at first: Settings → Apps → Inferni Translator →
   ⋮ (top right) → **Allow restricted settings**.
3. Open Inferni Translator: enter your PC's address (from Phone access.bat), **Save and test**, then
   **Allow reading notifications** and switch it on.
Then: when a message arrives in another language you get a quiet card in English. Tap **Reply in PL**, write in
English, send: it is translated on your PC and sent through WhatsApp's own reply button. **Language: PL** changes
the language for that chat. English messages are left alone. Cards are silent (no sound, no pop-up).
To build: `cd android` then `gradlew assembleRelease` (needs the Android SDK and Java 17). The APK is in
`android/app/build/outputs/apk/release`. It is signed with your PC's Android debug key. For your own key, put it in
`android/keystore/` with a `keystore.properties` (`storeFile`, `storePassword`, `keyAlias`, `keyPassword`); git ignores that folder.

## Desktop tray
The tray icon (made by **Make desktop shortcuts.bat**) keeps the translator running. Right-click it for
**Open WhatsApp**, **Learned phrases**, **Restart translator** and **Stop and close**.
After an update to the `server/` folder, pick **Restart translator** (the tray version does not reload on its own),
then press reload ↻ on the extension in `chrome://extensions`.

## Status and what comes next
- Done: WhatsApp Web translator (T toggle, 7 languages, language remembered per chat, Casual/Polite, Teach a better way,
  Ideas, Catch up, chat context), desktop window and tray, phone page, Android app v1.1.
- Next: voice notes. Polish voice notes transcribed on this PC with Whisper and shown in English.
- Rules: never change WhatsApp's page, never send without you pressing Enter or tapping, local AI only.


Version: 0.16.1
## Licence
MIT, see [LICENSE](LICENSE). Use it, change it and share it.
