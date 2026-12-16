/* cwa-dictionary: definition popup for the Calibre-Web-Automated EPUB reader.
 * Double-click (or long-press / select) a word -> its definition from the self-hosted Wiktionary service.
 * Only adds its own listeners; it does not touch the reader's other controls.
 * https://github.com/cervantesh/cwa-dictionary (GPL-3.0-or-later)
 */
(function () {
  "use strict";
  if (window.__cwaDictionary) return;
  window.__cwaDictionary = true;

  var BASE = (function () {
    var s = document.currentScript && document.currentScript.src;
    return s ? s.replace(/cwa-(dictionary|diccionario)\.js.*$/, "") : "/dictionary/";
  })();
  var KEY_ENABLED = "cwa.dictionary.enabled";
  var KEY_LANG = "cwa.dictionary.lang";
  var enabled = localStorage.getItem(KEY_ENABLED) !== "0";
  var bookLang = null;
  var installed = []; // [{code, name, iso}] from /api/languages
  var popup = null;
  var current = { word: "", lang: "" };
  var cache = {};

  // ---------- interface text ----------
  var STRINGS = {
    en: { title: "Definition", close: "Close (Esc)", loading: "Searching…", error: "Could not reach the dictionary.",
          notFound: "Not in the local dictionary.", foundIn: "(found in {lang})", englishDef: "definition in English",
          web: "Public website ↗", webTitle: "Secondary option: opens a public dictionary website (leaves your network)",
          lookIn: "Look up in {lang}", toggle: "Dictionary: double-click a word (click here to turn it on or off)" },
    es: { title: "Definición", close: "Cerrar (Esc)", loading: "Buscando…", error: "No se pudo consultar el diccionario.",
          notFound: "No está en el diccionario local.", foundIn: "(encontrada en {lang})", englishDef: "definición en inglés",
          web: "Web pública ↗", webTitle: "Opción secundaria: abre una web pública de diccionario (sale de tu red)",
          lookIn: "Buscar en {lang}", toggle: "Diccionario: doble clic en una palabra (clic aquí para activarlo o desactivarlo)" },
    fr: { title: "Définition", close: "Fermer (Échap)", loading: "Recherche…", error: "Impossible de joindre le dictionnaire.",
          notFound: "Absent du dictionnaire local.", foundIn: "(trouvé en {lang})", englishDef: "définition en anglais",
          web: "Site public ↗", webTitle: "Option secondaire : ouvre un dictionnaire public (quitte votre réseau)",
          lookIn: "Chercher en {lang}", toggle: "Dictionnaire : double-cliquez sur un mot (cliquez ici pour l'activer ou le désactiver)" },
    de: { title: "Definition", close: "Schließen (Esc)", loading: "Suche…", error: "Wörterbuch nicht erreichbar.",
          notFound: "Nicht im lokalen Wörterbuch.", foundIn: "(gefunden auf {lang})", englishDef: "Definition auf Englisch",
          web: "Öffentliche Website ↗", webTitle: "Zweite Wahl: öffnet ein öffentliches Wörterbuch (verlässt Ihr Netzwerk)",
          lookIn: "Auf {lang} nachschlagen", toggle: "Wörterbuch: Doppelklick auf ein Wort (hier klicken zum Ein- oder Ausschalten)" },
    it: { title: "Definizione", close: "Chiudi (Esc)", loading: "Ricerca…", error: "Impossibile contattare il dizionario.",
          notFound: "Non presente nel dizionario locale.", foundIn: "(trovata in {lang})", englishDef: "definizione in inglese",
          web: "Sito pubblico ↗", webTitle: "Opzione secondaria: apre un dizionario pubblico (esce dalla tua rete)",
          lookIn: "Cerca in {lang}", toggle: "Dizionario: doppio clic su una parola (clic qui per attivarlo o disattivarlo)" },
    pt: { title: "Definição", close: "Fechar (Esc)", loading: "Procurando…", error: "Não foi possível consultar o dicionário.",
          notFound: "Não está no dicionário local.", foundIn: "(encontrada em {lang})", englishDef: "definição em inglês",
          web: "Site público ↗", webTitle: "Opção secundária: abre um dicionário público (sai da sua rede)",
          lookIn: "Procurar em {lang}", toggle: "Dicionário: clique duplo numa palavra (clique aqui para ativar ou desativar)" }
  };
  var UI = STRINGS[String(navigator.language || "en").slice(0, 2).toLowerCase()] || STRINGS.en;
  function t(key, lang) { return UI[key].replace("{lang}", languageName(lang)); }
  function languageName(code) {
    for (var i = 0; i < installed.length; i++) if (installed[i].code === code) return installed[i].name;
    return (code || "").toUpperCase();
  }

  // Public dictionary websites, used only when the reader clicks the link.
  function publicUrl(word, lang) {
    var w = encodeURIComponent(word.toLowerCase());
    if (lang === "es") return "https://dle.rae.es/" + w;
    return "https://" + (lang || "en") + ".wiktionary.org/wiki/" + w;
  }

  // ---------- styles ----------
  var css = document.createElement("style");
  css.textContent = [
    "#cwa-dic{position:fixed;z-index:9999;max-width:min(420px,92vw);max-height:min(55vh,460px);overflow:auto;",
    "background:#fffdf8;color:#222;border:1px solid #c9c2b2;border-radius:8px;box-shadow:0 6px 24px rgba(0,0,0,.25);",
    "font:15px/1.45 Georgia,'Times New Roman',serif;padding:10px 14px 8px;display:none}",
    "#cwa-dic.dark{background:#26272b;color:#e8e6e3;border-color:#44464c}",
    "#cwa-dic .head{display:flex;align-items:baseline;gap:8px;flex-wrap:wrap;margin-bottom:4px}",
    "#cwa-dic .word{font-weight:bold;font-size:18px}",
    "#cwa-dic .ipa{opacity:.7;font-size:13px}",
    "#cwa-dic .via{opacity:.75;font-size:12px;font-style:italic}",
    "#cwa-dic .pos{font-size:12px;text-transform:lowercase;opacity:.8;margin-top:6px;font-variant:small-caps}",
    "#cwa-dic ol{margin:2px 0 4px 20px;padding:0}",
    "#cwa-dic li{margin:2px 0}",
    "#cwa-dic .tag{font-size:11px;opacity:.7;margin-right:4px}",
    "#cwa-dic .example{display:block;font-style:italic;opacity:.75;font-size:13px}",
    "#cwa-dic .foot{display:flex;justify-content:space-between;gap:8px;align-items:center;flex-wrap:wrap;",
    "border-top:1px solid rgba(128,128,128,.3);margin-top:6px;padding-top:5px;font:12px system-ui,sans-serif}",
    "#cwa-dic .foot a,#cwa-dic .foot button{color:inherit;opacity:.8;background:none;border:1px solid rgba(128,128,128,.45);",
    "border-radius:4px;padding:1px 6px;cursor:pointer;text-decoration:none;font:inherit;margin-right:2px}",
    "#cwa-dic .foot button.selected{font-weight:bold;opacity:1;border-color:currentColor}",
    "#cwa-dic .close{margin-left:auto;cursor:pointer;opacity:.6;font:18px system-ui;border:0;background:none;color:inherit}",
    "#cwa-dic .empty{opacity:.8}",
    "#cwa-dic-toggle{cursor:pointer;font:bold 13px system-ui,sans-serif;padding:0 6px;opacity:.85}",
    "#cwa-dic-toggle.off{opacity:.35;text-decoration:line-through}"
  ].join("");
  document.head.appendChild(css);

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text; // never innerHTML: dictionary text is data
    return e;
  }

  function darkTheme() {
    var theme = localStorage.getItem("calibre.reader.theme") || "lightTheme";
    return theme === "darkTheme" || theme === "blackTheme";
  }

  function normalizeLang(value) {
    var v = String(value || "").toLowerCase().split(/[-_]/)[0];
    for (var i = 0; i < installed.length; i++) {
      if (installed[i].code === v || (installed[i].iso || []).indexOf(v) >= 0) return installed[i].code;
    }
    return null;
  }

  function lookupLang() {
    var saved = localStorage.getItem(KEY_LANG + "." + (window.calibre && window.calibre.bookUrl));
    return saved || bookLang || normalizeLang(navigator.language) || (installed[0] && installed[0].code) || "en";
  }

  // ---------- popup ----------
  function createPopup() {
    popup = el("div");
    popup.id = "cwa-dic";
    popup.setAttribute("role", "dialog");
    popup.setAttribute("aria-label", UI.title);
    document.body.appendChild(popup);
    document.addEventListener("keydown", function (e) { if (e.key === "Escape") close(); });
    document.addEventListener("mousedown", function (e) { if (popup && !popup.contains(e.target)) close(); }, true);
  }

  function close() { if (popup) popup.style.display = "none"; }

  function place(rect) {
    popup.classList.toggle("dark", darkTheme());
    popup.style.display = "block";
    var vw = window.innerWidth, vh = window.innerHeight;
    var w = popup.offsetWidth, h = popup.offsetHeight;
    var x = Math.min(Math.max(8, rect.left + rect.width / 2 - w / 2), vw - w - 8);
    var y = rect.bottom + 10;
    if (y + h > vh - 8) y = Math.max(8, rect.top - h - 10);
    popup.style.left = x + "px";
    popup.style.top = y + "px";
  }

  function render(word, lang, data, rect) {
    popup.textContent = "";
    var blocks = (data && data.blocks) || [];
    var head = el("div", "head");
    head.appendChild(el("span", "word", blocks.length ? blocks[0].word : word));
    if (blocks.length && blocks[0].entries[0].i) head.appendChild(el("span", "ipa", blocks[0].entries[0].i));
    var x = el("button", "close", "×");
    x.title = UI.close;
    x.setAttribute("aria-label", UI.close);
    x.onclick = close;
    head.appendChild(x);
    popup.appendChild(head);

    if (data === "loading") {
      popup.appendChild(el("div", "empty", UI.loading));
    } else if (data === "error") {
      popup.appendChild(el("div", "empty", UI.error));
    } else if (!blocks.length) {
      popup.appendChild(el("div", "empty", UI.notFound));
    } else {
      if (data.notice === "other_language") popup.appendChild(el("div", "via", t("foundIn", data.lang)));
      blocks.forEach(function (b, i) {
        if (b.via) popup.appendChild(el("div", "via", "«" + b.via + "» → " + b.word));
        else if (i > 0) popup.appendChild(el("div", "word", b.word));
        b.entries.forEach(function (e) {
          var english = /-en$/.test(e.source) && e.source !== "en-en";
          popup.appendChild(el("div", "pos", (e.p || "") + (english ? " · " + UI.englishDef : "")));
          var ol = el("ol");
          e.s.forEach(function (s) {
            var li = el("li");
            (s.t || []).forEach(function (tag) { li.appendChild(el("span", "tag", "[" + tag + "]")); });
            li.appendChild(document.createTextNode(s.g));
            (s.e || []).forEach(function (ex) { li.appendChild(el("span", "example", ex)); });
            ol.appendChild(li);
          });
          popup.appendChild(ol);
        });
      });
    }

    var foot = el("div", "foot");
    var group = el("span");
    var shown = (data && data.lang) || lang;
    installed.forEach(function (l) {
      var b = el("button", l.code === shown ? "selected" : "", l.code.toUpperCase());
      b.title = t("lookIn", l.code);
      b.setAttribute("aria-pressed", l.code === shown ? "true" : "false");
      b.onclick = function (ev) {
        ev.stopPropagation();
        localStorage.setItem(KEY_LANG + "." + (window.calibre && window.calibre.bookUrl), l.code);
        query(word, l.code, rect);
      };
      group.appendChild(b);
    });
    foot.appendChild(group);
    var web = el("a", "", UI.web);
    web.href = publicUrl(word, shown);
    web.target = "_blank";
    web.rel = "noopener noreferrer";
    web.title = UI.webTitle;
    foot.appendChild(web);
    foot.appendChild(el("span", "", "Wiktionary · CC BY-SA"));
    popup.appendChild(foot);
    place(rect);
  }

  function query(word, lang, rect) {
    if (!popup) createPopup();
    current = { word: word, lang: lang };
    var key = lang + "|" + word.toLowerCase();
    if (cache[key]) return render(word, lang, cache[key], rect);
    render(word, lang, "loading", rect);
    fetch(BASE + "api/define?lang=" + encodeURIComponent(lang) + "&word=" + encodeURIComponent(word), { credentials: "same-origin" })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (d) {
        cache[key] = d;
        if (current.word === word && current.lang === lang) render(word, lang, d, rect);
      })
      .catch(function () { if (current.word === word) render(word, lang, "error", rect); });
  }

  // ---------- epub.js integration ----------
  var WORD = /^[\p{L}\p{M}][\p{L}\p{M}'’\-]{0,39}$/u;
  var LETTER = /[\p{L}\p{M}'’\-]/u;

  function trim(text) {
    return String(text || "").replace(/^[^\p{L}\p{M}]+|[^\p{L}\p{M}]+$/gu, "");
  }

  function rectOnPage(range, contents) {
    var r = range.getBoundingClientRect();
    var frame = contents && contents.document && contents.document.defaultView && contents.document.defaultView.frameElement;
    var f = frame ? frame.getBoundingClientRect() : { left: 0, top: 0 };
    return { left: r.left + f.left, top: r.top + f.top, width: r.width, height: r.height, bottom: r.bottom + f.top };
  }

  function onSelection(contents) {
    if (!enabled) return;
    var win = contents.window || contents.document.defaultView;
    var sel = win.getSelection();
    if (!sel || sel.rangeCount === 0) return;
    var word = trim(sel.toString());
    if (!WORD.test(word)) return; // single words only
    query(word, lookupLang(), rectOnPage(sel.getRangeAt(0), contents));
  }

  // Whole word under the pointer (does not depend on how the browser selects on double-click)
  function wordAtPoint(doc, x, y) {
    var range = null;
    if (doc.caretRangeFromPoint) range = doc.caretRangeFromPoint(x, y);
    else if (doc.caretPositionFromPoint) {
      var p = doc.caretPositionFromPoint(x, y);
      if (p) { range = doc.createRange(); range.setStart(p.offsetNode, p.offset); }
    }
    if (!range || range.startContainer.nodeType !== 3) return null;
    var node = range.startContainer, text = node.data, i = range.startOffset, a = i, b = i;
    if (a > 0 && !LETTER.test(text[a] || "") && LETTER.test(text[a - 1])) { a--; b--; }
    while (a > 0 && LETTER.test(text[a - 1])) a--;
    while (b < text.length && LETTER.test(text[b])) b++;
    if (b <= a) return null;
    var r = doc.createRange();
    r.setStart(node, a);
    r.setEnd(node, b);
    return r;
  }

  function attach(contents) {
    var doc = contents.document;
    if (doc.__cwaDictionary) return;
    doc.__cwaDictionary = true;
    var timer = null;
    doc.addEventListener("dblclick", function (e) {
      if (!enabled) return;
      var r = wordAtPoint(doc, e.clientX, e.clientY);
      if (!r) return;
      var sel = (contents.window || doc.defaultView).getSelection();
      sel.removeAllRanges();
      sel.addRange(r);
      clearTimeout(timer);
      onSelection(contents);
    });
    doc.addEventListener("mouseup", function (e) {
      if (e.detail >= 2) return; // double-click is handled by dblclick
      clearTimeout(timer); timer = setTimeout(function () { onSelection(contents); }, 30);
    });
    doc.addEventListener("touchend", function () { clearTimeout(timer); timer = setTimeout(function () { onSelection(contents); }, 350); });
    doc.addEventListener("mousedown", close);
    doc.addEventListener("keydown", function (e) { if (e.key === "Escape") close(); });
  }

  function addToggle() {
    var controls = document.getElementById("title-controls");
    if (!controls || document.getElementById("cwa-dic-toggle")) return;
    var b = el("a", enabled ? "" : "off", "Aa?");
    b.id = "cwa-dic-toggle";
    b.title = UI.toggle;
    b.setAttribute("role", "button");
    b.setAttribute("aria-pressed", enabled ? "true" : "false");
    b.onclick = function () {
      enabled = !enabled;
      localStorage.setItem(KEY_ENABLED, enabled ? "1" : "0");
      b.classList.toggle("off", !enabled);
      b.setAttribute("aria-pressed", enabled ? "true" : "false");
      if (!enabled) close();
    };
    controls.insertBefore(b, controls.firstChild);
  }

  function start() {
    var rendition = window.reader && window.reader.rendition;
    if (!rendition) return setTimeout(start, 300);
    addToggle();
    var languages = fetch(BASE + "api/languages", { credentials: "same-origin" })
      .then(function (r) { return r.ok ? r.json() : { languages: [] }; })
      .then(function (d) { installed = d.languages || []; })
      .catch(function () { installed = []; });
    try {
      var metadata = window.reader.book.loaded.metadata;
      Promise.all([metadata, languages]).then(function (res) { bookLang = normalizeLang(res[0] && res[0].language); });
    } catch (e) { /* no metadata: fall back to the interface language */ }
    rendition.hooks.content.register(attach);
    (rendition.getContents ? rendition.getContents() : []).forEach(attach);
    rendition.on("relocated", close);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
