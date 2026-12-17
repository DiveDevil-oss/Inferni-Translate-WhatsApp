# Inferni Translator for WhatsApp

Translates WhatsApp Web with the local Gemma model: a Chrome extension, a small local server, a phone page and an Android app (parked).

- Python: `.venv\Scripts\python.exe`. Run: `Start Translator.bat` (server on port 8778).
- Tests: `.venv\Scripts\python.exe -m pytest`
- `server/app.py`: the server. `server/translate.py`: prompts and the Ollama call. `server/review.py`: second look at translations, kept 14 days at most. `extension/`: the WhatsApp Web part. `phone/`: phone page. `android/`: the app. `Modelfile` + `Build language model.bat`: the language model.
- `data/<language>-phrases.md`: phrases the owner's family taught it. Don't rewrite them without asking.
- `num_ctx`: `_context_size()` uses the size the model is already loaded with (8192 or more), else 32768 (`OLLAMA_NUM_CTX`), the same as Token Saver. Another size makes Ollama reload the model and hang.
- Rules: never change WhatsApp's page, never send without the owner pressing Enter or tapping, local AI only. The review page stays off Tailscale.
- Made to be shared: no real names, chats or addresses in the code, tests or README. The owner decides when the GitHub repo goes public. `android/keystore/` is the signing key: never commit it.
- Never read: `.env`, `data/review.json` unless asked to review the log (it holds private chats).
