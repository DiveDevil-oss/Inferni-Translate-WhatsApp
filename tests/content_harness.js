// Runs the real extension/content.js against a tiny pretend WhatsApp page. Started by test_extension.py.
const fs = require("fs"), path = require("path"), vm = require("vm");
const CODE = fs.readFileSync(path.join(__dirname, "..", "extension", "content.js"), "utf8");
const wait = ms => new Promise(r => setTimeout(r, ms));
const all = [];

class El {
  constructor(tag = "div") { this.tag = tag; this.kids = []; this.style = {}; this.className = ""; this.innerText = ""; this.isConnected = true; all.push(this); }
  append(...k) { this.kids.push(...k); } replaceChildren(...k) { this.kids = k; } remove() {}
  attachShadow() { return new El("shadow"); }
  getBoundingClientRect() { return {left: 0, right: 900, top: 0, bottom: 50, width: 900, height: 50}; }
  contains(x) { return x === this; } focus() {} click() { this.onclick && this.onclick(); }
  querySelector() { return null; }
  get text() { return (this.textContent || "") + this.kids.map(k => k.text || "").join(" "); }
}

// paste: "works" | "ignored" (the box keeps the English) | "appends" (English and translation mixed)
function page({paste = "works", insert = "ignored"} = {}) {
  const w = {chat: "Mum", sent: [], paste, insert, replies: [], listeners: {}, dock: null};
  const newBox = () => {
    const b = new El("box");
    b.dispatchEvent = e => { if (e.type === "paste") w.change(w.paste, e.clipboardData.data); };
    return b;
  };
  w.change = (how, text) => { if (how === "works") w.box.innerText = text; if (how === "appends") w.box.innerText += text; };
  w.box = newBox();
  w.open = (chat, draft = "") => { w.chat = chat; w.box.isConnected = false; w.box = newBox(); w.box.innerText = draft; };
  const header = new El("header"); Object.defineProperty(header, "innerText", {get: () => w.chat + "\nonline"});
  const main = new El("main");
  const send = new El("button"); send.onclick = () => { w.sent.push([w.chat, w.box.innerText]); w.box.innerText = ""; };
  const document = {
    createElement: t => new El(t), documentElement: new El(), head: new El(), body: new El(),
    createRange: () => ({selectNodeContents() {}}), execCommand: (_c, _u, text) => w.change(w.insert, text),
    querySelectorAll: () => [],
    querySelector: q => q === "#main header" ? header : q === "#main" ? main
      : q.includes("contenteditable") ? w.box : q.includes("aria-label='Send'") ? send : null,
  };
  const chrome = {
    runtime: {id: "x", getURL: u => u, sendMessage: ({path: p}, cb) => {
      if (p === "/health") return cb({ok: true, data: {ai: true}});
      w.replies.push(data => cb(data ? {ok: true, data} : {ok: false}));
    }},
    storage: {local: {set() {}, get: (_k, cb) => cb({on: true, style: "family", langs: {Mum: "Polish", Boss: "German"}})}},
  };
  vm.runInNewContext(CODE, {
    document, chrome, setTimeout, clearTimeout, setInterval() {}, console, innerWidth: 900,
    requestAnimationFrame: f => setTimeout(f, 0), getSelection: () => ({removeAllRanges() {}, addRange() {}}),
    MutationObserver: class { observe() {} disconnect() {} },
    DataTransfer: class { setData(_t, d) { this.data = d; } },
    ClipboardEvent: class { constructor(type, o) { Object.assign(this, o, {type}); } },
    KeyboardEvent: class { constructor(type, o) { Object.assign(this, o, {type}); } },
    addEventListener: (n, f) => { w.listeners[n] = f; },
  });
  w.enter = () => w.listeners.keydown({key: "Enter", target: w.box, preventDefault() {}, stopImmediatePropagation() {}});
  w.find = (cls, label) => all.filter(e => e.className === cls && e.text.includes(label)).pop();
  return w;
}

const PL = {text: "Będę o 7 😊", back: "I will be there at 7"};
const CASES = {
  async normal_send() {
    const w = page(); w.box.innerText = "I'll be there at 7"; w.enter(); w.replies[0](PL); await wait(700);
    return w.sent;
  },
  async emoji_shown_as_picture() {
    const w = page(); w.change = (_h, t) => { w.box.innerText = t.replace("😊", ""); };
    w.box.innerText = "I'll be there at 7"; w.enter(); w.replies[0](PL); await wait(700);
    return w.sent;
  },
  async chat_switched_while_translating() {
    const w = page(); w.box.innerText = "Love you"; w.enter(); w.open("Boss", "Draft for boss"); w.replies[0](PL); await wait(1200);
    return [w.sent, w.box.innerText];
  },
  async same_box_reused_for_other_chat() {
    const w = page(); w.box.innerText = "Love you"; w.enter(); w.chat = "Boss"; w.replies[0](PL); await wait(1200);
    return [w.sent, w.box.innerText];
  },
  async chat_switched_while_pasting() {
    const w = page(); w.box.innerText = "Love you"; w.enter(); w.replies[0](PL); await wait(20);
    w.open("Boss", "Draft for boss"); await wait(1200);
    return [w.sent, w.box.innerText];
  },
  async message_edited_while_translating() {
    const w = page(); w.box.innerText = "See you at 7"; w.enter(); w.box.innerText = "See you at 8"; w.replies[0](PL); await wait(1200);
    return [w.sent, w.box.innerText];
  },
  async box_still_english() {
    const w = page({paste: "ignored"}); w.box.innerText = "Love you"; w.enter(); w.replies[0](PL); await wait(1200);
    return [w.sent, w.box.innerText];
  },
  async box_holds_a_mix() {
    const w = page({paste: "appends"}); w.box.innerText = "Love you"; w.enter(); w.replies[0](PL); await wait(1200);
    return w.sent;
  },
  async second_way_of_typing_works() {
    const w = page({paste: "ignored", insert: "works"}); w.box.innerText = "Love you"; w.enter(); w.replies[0](PL); await wait(1200);
    return w.sent;
  },
  async translator_off_keeps_message() {
    const w = page(); w.box.innerText = "Love you"; w.enter(); w.replies[0](null); await wait(300);
    return [w.sent, w.box.innerText];
  },
  async only_their_language_goes_out_untouched() {
    const left = [], asked = [];
    for (const text of ["Będę jutro", "Ja", "Tak, wiem że to jutro", "Love you", "u comin l8r", "co-op?", "What does nie ma mean", "Ich bin heute da"]) {
      const w = page(); w.box.innerText = text; w.enter(); (w.replies.length ? asked : left).push(text);
    }
    return [left, asked];
  },
  async typing_wakes_the_ai_once() {
    const w = page(); w.listeners.input({target: new El("search")}); const elsewhere = w.replies.length;
    w.listeners.input({target: w.box}); w.listeners.input({target: w.box});
    return [elsewhere, w.replies.length];
  },
  async idea_sends_in_its_chat() {
    const w = page(); w.find("lang", "Ideas").click(); w.replies[0]({replies: [{text: "Kocham cię", en: "Love you"}]});
    await wait(20); w.find("idea", "Kocham").click(); await wait(700);
    return w.sent;
  },
  async idea_never_goes_to_another_chat() {
    const w = page(); w.find("lang", "Ideas").click(); w.replies[0]({replies: [{text: "Kocham cię", en: "Love you"}]});
    await wait(20); const idea = w.find("idea", "Kocham"); w.open("Boss"); idea.click(); await wait(1200);
    return w.sent;
  },
};

(async () => {
  const out = {};
  for (const [name, run] of Object.entries(CASES)) { all.length = 0; out[name] = await run(); }
  console.log(JSON.stringify(out));
  process.exit(0);
})();
