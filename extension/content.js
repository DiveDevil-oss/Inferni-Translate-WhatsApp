// Inferni Translator for WhatsApp Web: one T switch.
// T on:  English appears beside each message in another language, and what you type in WhatsApp's box
//        goes out in natural Polish, German or Swedish when you press Enter (Shift+Enter = new line).
// T off: WhatsApp works exactly as normal.
// Safety: it never changes WhatsApp's page. Translations are drawn on Inferni's own see-through layer on top,
// and your reply goes into the message box the same way a paste does.
(() => {
  // After the extension is reloaded, this old copy stops quietly (refresh WhatsApp to load the new one).
  const alive = () => { try { return !!chrome.runtime?.id; } catch { return false; } };
  const ask = (path, body) => new Promise(res => {
    if (!alive()) { stop(); return res(null); }
    try { chrome.runtime.sendMessage({path, body}, r => res(r && r.ok ? r.data : null)); }
    catch { res(null); }
  });
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
  const wait = ms => new Promise(r => setTimeout(r, ms));
  const LANGS = [["Polish", "PL"], ["German", "DE"], ["Swedish", "SV"], ["Dutch", "NL"], ["Flemish", "BE-NL"],
                 ["Belgian French", "BE-FR"], ["Romanian", "RO"]];

  const state = {on: false, style: "family", langs: {}};
  const save = () => { if (alive()) chrome.storage.local.set({on: state.on, style: state.style, langs: state.langs}); else stop(); };
  let chatKey = "", offline = false, sending = false, last = null;
  const lang = () => state.langs[chatKey] || "Polish";
  const lang_ = lang;

  // ---------------------------------------------------------------- Inferni's own layer (shadow DOM)
  const host = document.createElement("inferni-translator");
  host.style.cssText = "position:fixed;inset:0;z-index:2147483000;pointer-events:none;";
  const root = host.attachShadow({mode: "open"});
  const css = document.createElement("link");
  css.rel = "stylesheet"; css.href = chrome.runtime.getURL("panel.css");
  const layer = el("div", "layer");      // translation labels
  const dock = el("div", "dock");        // T and language buttons, status
  root.append(css, layer, dock);
  document.documentElement.append(host);

  // ---------------------------------------------------------------- reading the open chat (read only)
  const chatName = () => { const h = document.querySelector("#main header"); return h ? (h.innerText || "").split("\n")[0].trim() : ""; };
  const composer = () => document.querySelector("#main footer [contenteditable='true']") ||
                         document.querySelector("#main [contenteditable='true'][role='textbox']");

  // Their messages sit on the left of the chat, yours on the right.
  function messages() {
    const p = pane(); if (!p) return [];
    const mid = (p.left + p.right) / 2;
    const out = [];
    for (const box of document.querySelectorAll("#main [data-pre-plain-text]")) {
      const r = box.getBoundingClientRect();
      if (!r.width) continue;
      let mine;
      if (box.closest(".message-out")) mine = true;
      else if (box.closest(".message-in")) mine = false;
      else mine = !(r.left < mid && (r.left - p.left) < (p.right - r.right));
      out.push({box, mine});
    }
    return out;
  }

  // Plain English needs no AI: skip it straight away.
  // "Was", "is", "we" and "will" are also German or Dutch, so they never decide on their own. Unsure = ask the AI.
  const SHARED = /^(is|was|we|will|of|my|for|be|have|can)$/i;
  const NOT_EN = /\b(ik|je|jij|het|een|niet|en|van|dat|wat|ich|du|nicht|und|das|ist|der|jag|och|att|det|som|nie|tak|jest|co|mam|tu|pas|et|les|est|nu|da|si|este|ce)\b/i;
  const EN_WORDS = /\b(the|and|you|is|are|it's|i'm|of|that|this|what|how|for|with|have|was|we|but|thanks|please|yes|hello|love|will|can|just|my|your|be)\b/gi;
  function looksEnglish(text) {
    if (/[ąęćłńśźżäöüßåÄÖÜÅĄĘĆŁŃŚŹŻ]/.test(text)) return false;
    const words = text.split(/\s+/).length;
    const found = text.match(EN_WORDS) || [], hits = found.length;
    if (NOT_EN.test(text) || found.every(w => SHARED.test(w))) return false;
    return hits >= Math.max(1, Math.ceil(words * 0.25));
  }

  // Your message is clearly in the chat's language already: it can go out as it is. Unsure = translate, so English never
  // slips through. Common words without accents, and none of them are English.
  const COMMON = Object.fromEntries(Object.entries({
    Polish: "dzieki jest nie czesc gdzie dobra dobry dobrze siema jak prosze idziemy kiedy teraz tak sie masz ze juz bede jutro dzis dzisiaj tylko bardzo moze ty mnie ci wiem",
    German: "ich nicht und ist wir ihr mit auf danke bitte heute nein kein keine wo wer wie bist hast schon genau gerne komm kommst kommt der das ein eine du sie es aber auch noch morgen dann ja mir dir habe kann wann uns zu gut",
    Swedish: "tack hej jag inte och det vad kommer nu ar du vi att som en ett pa med har imorgon idag mycket ocksa ja nej",
    Dutch: "het een zijn wij jij je niet voor naar ik bedankt goed doei hoi gaan gaat ook geen waar lekker maar heb bent ja nog wel kom komt vandaag morgen jullie mijn deze hebben",
    French: "merci bonjour bonsoir salut je suis est une avec vous nous oui pas c'est j'ai quoi les des que qui tu moi toi mais dans sur bien aussi demain aujourd'hui tres ca le la un et",
    Romanian: "buna multumesc este sunt unde haide acum si nu ce da sa te cu pentru mai bine maine azi foarte esti",
  }).map(([lang, words]) => [lang, new Set(words.split(" "))]));
  function alreadyIn(text, lang) {
    const own = COMMON[{Flemish: "Dutch", "Belgian French": "French"}[lang] || lang];
    const words = text.replace(/https?:\/\/\S+/g, " ").toLowerCase().replace(/’/g, "'").replace(/ł/g, "l")
      .normalize("NFD").replace(/\p{M}/gu, "").match(/\p{L}+(?:'\p{L}+)?/gu) || [];
    if (!own || !words.length) return false;
    const count = known => words.filter(w => known.has(w)).length, hits = count(own);
    const others = Math.max(...Object.values(COMMON).filter(known => known !== own).map(count));
    const english = (words.join(" ").match(EN_WORDS) || []).filter(w => !SHARED.test(w)).length;
    if (words.length <= 3) return !english && hits * 2 >= words.length && hits >= others;
    return hits >= 2 && hits > english * 2 && hits * 4 >= words.length && hits > others;
  }

  // What you sent through Inferni, so your own messages show your exact English.
  let sentLog = {};
  const textOf = box => { const s = box.querySelector("span.selectable-text"); return s ? (s.innerText || "").trim() : ""; };

  const translations = new Map(); // text -> {english} | "wait" | "skip"
  const labels = new Map();       // box element -> label element
  let busy = false;

  function pane() {
    const main = document.querySelector("#main");
    if (!main) return null;
    const r = main.getBoundingClientRect();
    const head = main.querySelector("header"), foot = main.querySelector("footer");
    return {left: r.left, right: r.right, top: head ? head.getBoundingClientRect().bottom : r.top,
            bottom: foot ? foot.getBoundingClientRect().top : r.bottom};
  }

  // While T is on, WhatsApp's bubbles are made a little narrower (a stylesheet only, no change to its page),
  // so their English fits beside them: theirs on the left, English in the middle, yours on the right.
  const narrow = document.createElement("style");
  let narrowW = 0;
  function setNarrow(on, W = 0) {
    const cap = Math.round(W * 0.27);
    if (on && cap > 150 && cap !== narrowW) { narrowW = cap; narrow.textContent = `#main [data-pre-plain-text]{max-width:${cap}px!important}`; }
    if (on && !narrow.isConnected) document.head.append(narrow);
    if (!on && narrow.isConnected) narrow.remove();
  }

  function draw() {
    const p = state.on ? pane() : null;
    setNarrow(state.on, p ? p.right - p.left : 0);
    const seen = new Set();
    const placed = [];
    if (p) {
      const W = p.right - p.left;
      const midL = p.left + W * 0.32, midR = p.left + W * 0.68;
      for (const {box, mine} of messages()) {
        const text = textOf(box);
        const t = mine && sentLog[text] ? {english: sentLog[text]} : translations.get(text);
        if (!t || t === "skip") continue;
        const bubble = box.getBoundingClientRect();
        if (bubble.bottom < p.top || bubble.top > p.bottom) continue;
        let lab = labels.get(box);
        if (!lab) { lab = el("div", "tr"); labels.set(box, lab); layer.append(lab); }
        lab.classList.toggle("mine", mine);
        lab.classList.toggle("wait", t === "wait");
        lab.textContent = t === "wait" ? "Translating…" : t.english;
        // Theirs: from the bubble's right edge to two-thirds across. Yours: from a third across to your bubble.
        const left = mine ? Math.min(midL, bubble.left - 190) : bubble.right + 12;
        const right = mine ? bubble.left - 12 : Math.max(midR, bubble.right + 190);
        const width = Math.max(180, right - left);
        lab.style.maxWidth = width + "px";
        lab.style.width = "";
        if (mine) { lab.style.left = ""; lab.style.right = (innerWidth - right) + "px"; }
        else { lab.style.right = ""; lab.style.left = left + "px"; }
        lab.style.top = bubble.top + "px";
        seen.add(box);
        placed.push({lab, top: Math.max(p.top + 4, bubble.top)});
      }
      // Keep labels from sitting on top of each other.
      let floor = -Infinity;
      for (const item of placed) {
        const top = Math.max(item.top, floor + 4);
        item.lab.style.top = top + "px";
        floor = top + item.lab.offsetHeight;
      }
    }
    for (const [box, lab] of labels) if (!seen.has(box)) { lab.remove(); labels.delete(box); }
  }

  function visibleUntranslated() {
    const p = pane(); if (!p) return null;
    for (const {box, mine} of messages().reverse()) { // newest first
      const r = box.getBoundingClientRect();
      if (r.bottom < p.top || r.top > p.bottom) continue;
      const text = textOf(box);
      if (text.length < 2 || !/\p{L}/u.test(text) || translations.has(text) || (mine && sentLog[text])) continue;
      if (looksEnglish(text)) { translations.set(text, "skip"); continue; }
      return text;
    }
    return null;
  }

  // The last messages of the open chat, so the AI understands names, jokes and what "it" means.
  // The last messages, with the English we already know for them, so the AI understands names, jokes and "it".
  function chatContext(limit = 12, upTo = null) {
    let list = messages().map(m => ({mine: m.mine, text: textOf(m.box)})).filter(m => m.text);
    if (upTo) { const i = list.map(m => m.text).lastIndexOf(upTo); if (i >= 0) list = list.slice(0, i); }
    return list.slice(-limit).map(m => {
      const t = m.mine && sentLog[m.text] ? {english: sentLog[m.text]} : translations.get(m.text);
      const en = t && t !== "skip" && t.english ? t.english : "";
      return en ? {...m, en} : m;
    });
  }

  // Each chat remembers its language, and updates itself from their newest message.
  function matchLang(name, current) {
    const n = (name || "").toLowerCase();
    if (n.includes("flemish") || (n.includes("dutch") && current === "Flemish")) return "Flemish";
    if (n.includes("dutch")) return "Dutch";
    if (n.includes("french")) return "Belgian French";
    for (const [lang] of LANGS) if (n.includes(lang.toLowerCase())) return lang;
    return null;
  }
  function learnLanguage(text, detected) {
    if (!chatKey) return;
    const theirs = messages().filter(m => !m.mine).map(m => textOf(m.box)).filter(Boolean);
    if (theirs[theirs.length - 1] !== text) return; // only their newest message decides
    const lang = matchLang(detected, lang_());
    if (lang && lang !== lang_()) {
      state.langs[chatKey] = lang; save(); buttons();
      status(`${chatKey} writes in ${lang}, so your replies here go out in ${lang} now.`);
    }
  }

  async function pump() {
    if (busy || offline || !state.on || sending) return;
    busy = true;
    for (let text; state.on && !sending && (text = visibleUntranslated());) {
      translations.set(text, "wait"); draw();
      const r = await ask("/incoming", {text, context: chatContext(12, text)});
      if (!r) { translations.delete(text); offline = true; status("The translator on your PC seems to be off. Start it, then press T again."); break; }
      if (r.resting) { translations.delete(text); offline = true; status("The local AI is resting. I will carry on when it wakes."); break; }
      translations.set(text, r.skip || !r.english ? "skip" : r);
      if (!r.skip && r.language) learnLanguage(text, r.language);
      draw();
    }
    busy = false;
    draw();
  }

  function stop() {
    state.on = false;
    try { narrow.remove(); } catch {}
    try { observer.disconnect(); } catch {}
    host.remove();
  }

  // Notice a switch to another chat. Reply ideas and summaries belong to the chat they were made for.
  function syncChat() {
    const k = chatName();
    if (k !== chatKey) { chatKey = k; extra = null; buttons(); }
    return k;
  }

  let frame = 0;
  const redraw = () => { if (!frame) frame = requestAnimationFrame(() => { frame = 0; draw(); placeDock(); }); };
  let t = null;
  const observer = new MutationObserver(() => {
    if (!alive()) return stop();
    redraw();
    clearTimeout(t);
    t = setTimeout(() => { syncChat(); pump(); }, 500);
  });
  observer.observe(document.body, {childList: true, subtree: true, characterData: true});
  addEventListener("scroll", () => { redraw(); clearTimeout(t); t = setTimeout(pump, 400); }, true);
  addEventListener("resize", redraw);

  // ---------------------------------------------------------------- sending: Enter in WhatsApp's own box
  const boxText = c => (c.innerText || "").replace(/\s+/g, " ").trim();

  addEventListener("keydown", e => {
    if (!state.on || e.key !== "Enter" || e.shiftKey || e.isComposing) return;
    const c = composer();
    if (!c || !c.contains(e.target)) return;
    // Only emoji, numbers or links: nothing to translate, let WhatsApp send it as normal.
    if (!/\p{L}/u.test((c.innerText || "").replace(/https?:\/\/\S+/g, ""))) return;
    syncChat();
    if (!sending && alreadyIn(boxText(c), lang_())) return; // already in their language
    e.preventDefault(); e.stopImmediatePropagation();
    if (!sending && boxText(c)) translateAndSend(c, (c.innerText || "").trim());
  }, true);

  // The AI falls asleep after half an hour. Wake it when you start typing, not when you press Enter.
  let woken = 0;
  addEventListener("input", e => {
    if (!state.on || Date.now() - woken < 60000) return;
    const c = composer();
    if (!c || !c.contains(e.target)) return;
    woken = Date.now();
    ask("/wake", {});
  }, true);

  function selectAllIn(c) {
    const range = document.createRange();
    range.selectNodeContents(c);
    const sel = getSelection();
    sel.removeAllRanges(); sel.addRange(range);
  }

  // Letters and numbers only: WhatsApp turns emoji into pictures and may change the spacing.
  const plain = s => s.normalize("NFC").replace(/[0-9#*]\uFE0F?\u20E3/g, "").replace(/[^\p{L}\p{N}]/gu, "");
  const holds = (c, text) => !!plain(text) && plain(c.innerText || "") === plain(text);

  // True only when the box holds exactly the translation: not the English, and not a mix of both.
  // safe() is asked again after every wait, because another chat can be opened at any moment.
  async function put(c, text, safe) {
    const settled = async () => {
      for (let i = 0; i < 4; i++) { await wait(100); if (!safe() || holds(c, text)) return; }
    };
    c.focus();
    selectAllIn(c);
    const dt = new DataTransfer();
    dt.setData("text/plain", text);
    c.dispatchEvent(new ClipboardEvent("paste", {clipboardData: dt, bubbles: true, cancelable: true}));
    await settled();
    if (safe() && !holds(c, text)) {
      c.focus();
      selectAllIn(c);
      document.execCommand("insertText", false, text);
      await settled();
    }
    return safe() && holds(c, text);
  }

  function pressSend(c) {
    const icon = document.querySelector("#main footer [data-icon='send'], #main footer [data-icon='wds-ic-send-filled']");
    const btn = document.querySelector("#main footer button[aria-label='Send']") || (icon && icon.closest("button, [role='button']"));
    if (btn) { btn.click(); return; }
    state.on = false; // let our own Enter through once
    c.dispatchEvent(new KeyboardEvent("keydown", {key: "Enter", code: "Enter", keyCode: 13, which: 13, bubbles: true, cancelable: true}));
    state.on = true;
  }

  const MOVED = "You opened another chat, so I did not send that message.";

  async function translateAndSend(c, en) {
    sending = true;
    const chat = syncChat(), to = lang(), typed = boxText(c);
    status(`Writing it in ${to}…`);
    const r = await ask("/reply", {text: en, style: state.style, lang: to, context: chatContext()});
    sending = false;
    setTimeout(pump, 300); // messages that came in meanwhile
    if (!state.on) return; // T was turned off while waiting: leave the box alone
    if (chatName() !== chat || composer() !== c) return status(MOVED);
    if (!r || !r.text) {
      if (!r) offline = true;
      status(r ? "The local AI is resting. Your message is still in the box; press Enter to try again." :
                 "The translator on your PC seems to be off. Your message is still in the box.");
      return;
    }
    if (boxText(c) !== typed) return status("You changed the message, so I did not send it. Press Enter when it is ready.");
    await deliver(c, en, r.text, r.back, chat, to);
  }

  async function deliver(c, en, text, back, chat, to) {
    const here = () => chatName() === chat && composer() === c;
    const safe = () => state.on && here();
    sending = true;
    const ok = await put(c, text, safe);
    if (ok) pressSend(c); // nothing waits between the last check and this press
    let sent = false;
    for (let i = 0; ok && i < 10; i++) { await wait(150); if (!here() || !boxText(c)) { sent = true; break; } }
    sending = false;
    setTimeout(pump, 300);
    if (!ok) {
      if (!here()) status(MOVED);
      else status("I could not put the translation in the box, so I did not send it. Please check the box first.");
      return;
    }
    const r = {text, back: back || en};
    last = {en, pl: r.text, back: r.back, lang: to};
    if (sent) {
      sentLog[r.text.trim()] = en;
      const keys = Object.keys(sentLog); if (keys.length > 500) delete sentLog[keys[0]];
      if (alive()) chrome.storage.local.set({sentLog});
      draw();
    }
    status(sent ? `Sent in ${last.lang}.` : "It is in the box, but I could not press send. Press the send arrow.", true);
  }

  // ---------------------------------------------------------------- ideas and catch-up
  let extra = null; // a card of reply ideas or a summary
  async function ideas() {
    const chat = syncChat();
    extra = {title: "Thinking of a few replies…"}; buttons();
    const to = lang();
    const r = await ask("/suggest", {context: chatContext(10), style: state.style, lang: to});
    if (syncChat() !== chat) return;
    if (!r) { offline = true; extra = {title: "The translator on your PC seems to be off."}; buttons(); return; }
    extra = r.replies.length ? {title: "Tap one to send it", replies: r.replies, chat, to} : {title: "No ideas this time. Try again in a moment."};
    buttons();
  }
  async function catchUp() {
    const chat = syncChat();
    extra = {title: "Reading the chat…"}; buttons();
    const r = await ask("/summary", {context: chatContext(40)});
    if (syncChat() !== chat) return;
    extra = r && r.summary ? {title: "Catch up", text: r.summary} : {title: "I could not read the chat just now."};
    buttons();
  }
  function extraCard() {
    const card = el("div", "card");
    card.append(el("div", "muted", extra.title));
    if (extra.text) card.append(el("div", "pl", extra.text));
    for (const rep of extra.replies || []) {
      const b = el("button", "idea");
      b.append(el("div", "pl", rep.text), el("div", "back", rep.en));
      b.onclick = async () => {
        const c = composer(); if (!c || sending) return;
        const {chat, to} = extra;
        extra = null; buttons();
        if (syncChat() !== chat) return status(MOVED);
        await deliver(c, rep.en || rep.text, rep.text, rep.en, chat, to);
      };
      card.append(b);
    }
    const close = el("button", null, "Close"); close.onclick = () => { extra = null; buttons(); };
    const row = el("div", "row"); row.append(close); card.append(row);
    return card;
  }

  // ---------------------------------------------------------------- the dock: T, language, status
  let note = null, showLast = false, teaching = false, menuOpen = false;
  let fade = null;
  function status(text, withLast = false) {
    note = text; showLast = withLast; teaching = false; buttons();
    clearTimeout(fade);
    fade = setTimeout(() => { if (!teaching && note === text) { note = null; buttons(); } }, withLast ? 9000 : 15000);
  }

  function placeDock() {
    const head = document.querySelector("#main header");
    if (!head) { dock.style.display = "none"; return; }
    const r = head.getBoundingClientRect();
    dock.style.display = "";
    dock.style.top = (r.top + (r.height - 34) / 2) + "px";
    dock.style.right = (innerWidth - r.right + 190) + "px";
  }

  function buttons() {
    placeDock();
    dock.replaceChildren();
    if (note && state.on) {
      const card = el("div", "card");
      card.append(el("div", "muted", note));
      if (showLast && last && !teaching) {
        card.append(el("div", "pl", last.pl), el("div", "back", "In English: " + (last.back || last.en)));
        const row = el("div", "row");
        const teach = el("button", null, "Teach a better way"); teach.onclick = () => { teaching = true; buttons(); };
        const ok = el("button", null, "OK"); ok.onclick = () => { note = null; buttons(); };
        row.append(teach, ok); card.append(row);
      } else if (teaching && last) {
        card.append(el("div", "muted", `How would they really say it in ${last.lang}? I will remember it.`));
        const a = el("textarea"); a.rows = 2; a.value = last.en;
        const b = el("textarea"); b.rows = 2; b.value = last.pl;
        const row = el("div", "row");
        const s = el("button", "main", "Remember this");
        s.onclick = async () => {
          const r = await ask("/teach", {en: a.value, other: b.value, lang: last.lang});
          status(r ? `Learned. I know ${r.phrases} ${last.lang} phrases now.` : "I could not save that. Is the translator running?");
        };
        const x = el("button", null, "Cancel"); x.onclick = () => { teaching = false; buttons(); };
        row.append(s, x); card.append(a, b, row);
      } else {
        const ok = el("button", null, "OK"); ok.onclick = () => { note = null; buttons(); };
        const row = el("div", "row"); row.append(ok); card.append(row);
      }
      dock.append(card);
    }
    const row = el("div", "btns");
    const T = el("button", state.on ? "t on" : "t", "T");
    T.title = state.on ? "Translation on. Click to turn off." : "Turn translation on";
    T.onclick = () => {
      state.on = !state.on; save(); offline = false; note = null;
      if (state.on) ask("/health").then(h => { if (!h) { offline = true; status("The translator on your PC seems to be off. Double-click Start Translator.bat."); } else pump(); });
      draw(); buttons();
    };
    row.append(T);
    if (state.on) {
      const code = (LANGS.find(l => l[0] === lang()) || LANGS[0])[1];
      const L = el("button", "lang", code);
      L.title = `Replies in ${lang()} for this chat. Click to change.`;
      L.onclick = () => { menuOpen = !menuOpen; buttons(); };
      const S = el("button", "lang", state.style === "polite" ? "Polite" : "Casual");
      S.title = "Casual for family and friends, Polite for older relatives";
      S.onclick = () => { state.style = state.style === "polite" ? "family" : "polite"; save(); buttons(); };
      const I = el("button", "lang", "Ideas");
      I.title = "Three replies you might send";
      I.onclick = ideas;
      const U = el("button", "lang", "Catch up");
      U.title = "What this chat has been about, in English";
      U.onclick = catchUp;
      row.append(L, S, I, U);
    }
    if (state.on && extra) dock.append(extraCard());
    if (state.on && menuOpen) {
      const menu = el("div", "menu");
      for (const [name, code] of LANGS) {
        const b = el("button", name === lang() ? "chip on" : "chip", `${code}  ${name}`);
        b.onclick = () => { state.langs[chatKey] = name; save(); menuOpen = false; buttons(); };
        menu.append(b);
      }
      dock.append(menu);
    }
    dock.append(row);
  }

  // If the translator was not ready yet (for example just after starting the PC), keep checking quietly.
  setInterval(() => {
    if (!alive() || !offline || !state.on) return;
    ask("/health").then(h => { if (h && h.ai !== false) { offline = false; note = null; buttons(); pump(); } });
  }, 5000);

  chatKey = chatName();
  chrome.storage.local.get(["on", "style", "langs", "sentLog"], s => {
    sentLog = s.sentLog || {}; delete s.sentLog;
    Object.assign(state, s);
    buttons(); draw();
    if (state.on) ask("/health").then(h => { offline = !h; if (h) pump(); });
  });
})();
