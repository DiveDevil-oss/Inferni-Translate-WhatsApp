// Talks to the Inferni Translator server on this PC. Nothing goes anywhere else.
const BASE = "http://localhost:8778";

chrome.runtime.onMessage.addListener((msg, _sender, reply) => {
  const opts = msg.body
    ? {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(msg.body)}
    : {};
  fetch(BASE + msg.path, opts)
    .then(r => r.ok ? r.json() : Promise.reject(r.status))
    .then(data => reply({ok: true, data}))
    .catch(() => reply({ok: false}));
  return true; // answer arrives later
});

chrome.action.onClicked.addListener(() => chrome.tabs.create({url: BASE + "/"}));
