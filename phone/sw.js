// Lets the phone install Inferni Translator as an app. Everything still comes live from your PC.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", e => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", () => {});
