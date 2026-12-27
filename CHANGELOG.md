# Changelog

The newest version is at the top. The number is the extension's version (`extension/manifest.json`) and is a git tag.

## 0.16.1 (2026-12-27)
- Each question to the AI starts about a third of a second sooner (measured on one PC): no detour through "localhost",
  and the security setup is made once instead of every time.
- The AI wakes up when you start typing, not when you press Enter, if no other model is using the graphics card.
- The second look at translations no longer pushes another program's model out of the graphics card.
- Messages that arrive while a reply is being written are translated even when that reply is not sent.

## 0.16.0 (2026-12-22)
- A message you already wrote in the chat's language is sent as it is. When it isn't sure, it still translates.

## 0.15.0 (2026-12-18)
- Inferni Discord Translator on another PC can use this PC's AI through the translator (`/ai`). Only questions to the
  translator's own model get through.
- Hints for Polish 'i tak' and 'siedziec nad', and for Swedish 'sjalv' and 'sa' when they are in the message.

## 0.14.2 (2026-12-17)

- A taught phrase is only used for messages that really contain it, not for every message that shares a word

## 0.14.1 (2026-12-17)

- Uses the size the AI model is already loaded with, so sharing it with another program does not make it reload

## 0.14.0 (2026-12-17)

- Ready to share: no personal names in the code; your own name is an optional setting (`YOUR_NAME`)
- README for new users: what to install, every setting, how to build the Android app
- The Android app builds without the author's signing key
- MIT licence

## 0.13.1 (2026-12-16)

- Uses the same model size as Token Saver, so Ollama does not reload and hang
- Skips link-only messages; Polish "No" is read as yeah; keeps names
- Never sends to another chat and never sends untranslated English
- Checks translations with the local AI; no longer skips German and Dutch
