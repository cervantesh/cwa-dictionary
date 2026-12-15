/* cwa-diccionario: ventanita de definición para el lector EPUB de Calibre-Web-Automated.
 * Doble clic (o seleccionar/mantener pulsado) sobre una palabra -> definición de Wiktionary local (servidor propio).
 * Solo añade escuchas propias; no toca otros controles del lector.
 */
(function () {
  "use strict";
  if (window.__cwaDiccionario) return;
  window.__cwaDiccionario = true;

  var BASE = (function () {
    var s = document.currentScript && document.currentScript.src;
    return s ? s.replace(/cwa-diccionario\.js.*$/, "") : "/diccionario/";
  })();
  var CLAVE_ACTIVO = "cwa.diccionario.activo";
  var CLAVE_LANG = "cwa.diccionario.lang";
  var activo = localStorage.getItem(CLAVE_ACTIVO) !== "0";
  var langLibro = null;
  var caja = null;
  var ultimo = { palabra: "", lang: "" };
  var cache = {};

  // ---------- estilos ----------
  var css = document.createElement("style");
  css.textContent = [
    "#cwa-dic{position:fixed;z-index:9999;max-width:min(420px,92vw);max-height:min(55vh,460px);overflow:auto;",
    "background:#fffdf8;color:#222;border:1px solid #c9c2b2;border-radius:8px;box-shadow:0 6px 24px rgba(0,0,0,.25);",
    "font:15px/1.45 Georgia,'Times New Roman',serif;padding:10px 14px 8px;display:none}",
    "#cwa-dic.oscuro{background:#26272b;color:#e8e6e3;border-color:#44464c}",
    "#cwa-dic .cab{display:flex;align-items:baseline;gap:8px;flex-wrap:wrap;margin-bottom:4px}",
    "#cwa-dic .pal{font-weight:bold;font-size:18px}",
    "#cwa-dic .ipa{opacity:.7;font-size:13px}",
    "#cwa-dic .via{opacity:.75;font-size:12px;font-style:italic}",
    "#cwa-dic .pos{font-size:12px;text-transform:lowercase;opacity:.8;margin-top:6px;font-variant:small-caps}",
    "#cwa-dic ol{margin:2px 0 4px 20px;padding:0}",
    "#cwa-dic li{margin:2px 0}",
    "#cwa-dic .tag{font-size:11px;opacity:.7;margin-right:4px}",
    "#cwa-dic .ej{display:block;font-style:italic;opacity:.75;font-size:13px}",
    "#cwa-dic .pie{display:flex;justify-content:space-between;gap:8px;align-items:center;border-top:1px solid rgba(128,128,128,.3);",
    "margin-top:6px;padding-top:5px;font:12px system-ui,sans-serif}",
    "#cwa-dic .pie a,#cwa-dic .pie button{color:inherit;opacity:.8;background:none;border:1px solid rgba(128,128,128,.45);",
    "border-radius:4px;padding:1px 6px;cursor:pointer;text-decoration:none;font:inherit}",
    "#cwa-dic .pie button.sel{font-weight:bold;opacity:1;border-color:currentColor}",
    "#cwa-dic .x{margin-left:auto;cursor:pointer;opacity:.6;font:18px system-ui;border:0;background:none;color:inherit}",
    "#cwa-dic .nada{opacity:.8}",
    "#cwa-dic-boton{cursor:pointer;font:bold 13px system-ui,sans-serif;padding:0 6px;opacity:.85}",
    "#cwa-dic-boton.apagado{opacity:.35;text-decoration:line-through}"
  ].join("");
  document.head.appendChild(css);

  function el(tag, cls, txt) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (txt != null) e.textContent = txt;
    return e;
  }

  function oscuro() {
    var t = localStorage.getItem("calibre.reader.theme") || "lightTheme";
    return t === "darkTheme" || t === "blackTheme";
  }

  function normLang(l) {
    l = String(l || "").toLowerCase();
    if (/^(es|spa)/.test(l)) return "es";
    if (/^(en|eng)/.test(l)) return "en";
    return null;
  }

  function langActual() {
    return localStorage.getItem(CLAVE_LANG + "." + (window.calibre && window.calibre.bookUrl)) || langLibro || "es";
  }

  // ---------- ventanita ----------
  function crearCaja() {
    caja = el("div");
    caja.id = "cwa-dic";
    caja.setAttribute("role", "dialog");
    caja.setAttribute("aria-label", "Definición");
    document.body.appendChild(caja);
    document.addEventListener("keydown", function (e) { if (e.key === "Escape") cerrar(); });
    document.addEventListener("mousedown", function (e) { if (caja && !caja.contains(e.target)) cerrar(); }, true);
  }

  function cerrar() { if (caja) caja.style.display = "none"; }

  function colocar(rect) {
    caja.classList.toggle("oscuro", oscuro());
    caja.style.display = "block";
    var vw = window.innerWidth, vh = window.innerHeight;
    var w = caja.offsetWidth, h = caja.offsetHeight;
    var x = Math.min(Math.max(8, rect.left + rect.width / 2 - w / 2), vw - w - 8);
    var y = rect.bottom + 10;
    if (y + h > vh - 8) y = Math.max(8, rect.top - h - 10);
    caja.style.left = x + "px";
    caja.style.top = y + "px";
  }

  function pintar(palabra, lang, datos, rect) {
    caja.textContent = "";
    var cab = el("div", "cab");
    var bloques = (datos && datos.bloques) || [];
    cab.appendChild(el("span", "pal", bloques.length ? bloques[0].palabra : palabra));
    if (bloques.length && bloques[0].entradas[0].i) cab.appendChild(el("span", "ipa", bloques[0].entradas[0].i));
    var x = el("button", "x", "×");
    x.title = "Cerrar (Esc)";
    x.onclick = cerrar;
    cab.appendChild(x);
    caja.appendChild(cab);

    if (datos === "cargando") {
      caja.appendChild(el("div", "nada", "Buscando…"));
    } else if (datos === "error") {
      caja.appendChild(el("div", "nada", "No se pudo consultar el diccionario."));
    } else if (!bloques.length) {
      caja.appendChild(el("div", "nada", lang === "en" ? "No está en el diccionario local." : "No está en el diccionario local."));
    } else {
      if (datos.aviso === "otra_lengua") caja.appendChild(el("div", "via", datos.lang === "en" ? "(encontrada en inglés)" : "(encontrada en español)"));
      bloques.forEach(function (b, i) {
        if (b.via) caja.appendChild(el("div", "via", "«" + b.via + "» → " + b.palabra));
        else if (i > 0) caja.appendChild(el("div", "pal", b.palabra));
        b.entradas.forEach(function (e) {
          var pos = el("div", "pos", (e.p || "") + (e.fuente === "es-en" ? " · definición en inglés" : ""));
          caja.appendChild(pos);
          var ol = el("ol");
          e.s.forEach(function (s) {
            var li = el("li");
            (s.t || []).forEach(function (t) { li.appendChild(el("span", "tag", "[" + t + "]")); });
            li.appendChild(document.createTextNode(s.g));
            (s.e || []).forEach(function (t) { li.appendChild(el("span", "ej", t)); });
            ol.appendChild(li);
          });
          caja.appendChild(ol);
        });
      });
    }

    var pie = el("div", "pie");
    var grupo = el("span");
    var langMostrada = (datos && datos.lang) || lang;
    ["es", "en"].forEach(function (l) {
      var b = el("button", l === langMostrada ? "sel" : "", l.toUpperCase());
      b.title = l === "es" ? "Buscar en el diccionario español" : "Look up in the English dictionary";
      b.onclick = function (ev) {
        ev.stopPropagation();
        localStorage.setItem(CLAVE_LANG + "." + (window.calibre && window.calibre.bookUrl), l);
        consultar(palabra, l, rect);
      };
      grupo.appendChild(b);
    });
    pie.appendChild(grupo);
    var web = el("a", "", "Web pública ↗");
    web.href = lang === "en"
      ? "https://en.wiktionary.org/wiki/" + encodeURIComponent(palabra.toLowerCase())
      : "https://dle.rae.es/" + encodeURIComponent(palabra.toLowerCase());
    web.target = "_blank";
    web.rel = "noopener noreferrer";
    web.title = "Opción secundaria: abre una web pública de diccionario (sale de tu red)";
    pie.appendChild(web);
    pie.appendChild(el("span", "", "Wiktionary · CC BY-SA"));
    caja.appendChild(pie);
    colocar(rect);
  }

  function consultar(palabra, lang, rect) {
    if (!caja) crearCaja();
    ultimo = { palabra: palabra, lang: lang };
    var k = lang + "|" + palabra.toLowerCase();
    if (cache[k]) return pintar(palabra, lang, cache[k], rect);
    pintar(palabra, lang, "cargando", rect);
    fetch(BASE + "api/definir?lang=" + lang + "&w=" + encodeURIComponent(palabra), { credentials: "same-origin" })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (d) {
        cache[k] = d;
        if (ultimo.palabra === palabra && ultimo.lang === lang) pintar(palabra, lang, d, rect);
      })
      .catch(function () { if (ultimo.palabra === palabra) pintar(palabra, lang, "error", rect); });
  }

  // ---------- conexión con epub.js ----------
  var PALABRA = /^[\p{L}\p{M}][\p{L}\p{M}'’\-]{0,39}$/u;

  function limpiar(t) {
    return String(t || "").replace(/^[^\p{L}\p{M}]+|[^\p{L}\p{M}]+$/gu, "");
  }

  function rectEnPagina(range, contents) {
    var r = range.getBoundingClientRect();
    var frame = contents && contents.document && contents.document.defaultView && contents.document.defaultView.frameElement;
    var f = frame ? frame.getBoundingClientRect() : { left: 0, top: 0 };
    return { left: r.left + f.left, top: r.top + f.top, width: r.width, height: r.height, bottom: r.bottom + f.top };
  }

  function alSeleccionar(contents) {
    if (!activo) return;
    var win = contents.window || contents.document.defaultView;
    var sel = win.getSelection();
    if (!sel || sel.rangeCount === 0) return;
    var palabra = limpiar(sel.toString());
    if (!PALABRA.test(palabra)) return; // solo palabras sueltas
    consultar(palabra, langActual(), rectEnPagina(sel.getRangeAt(0), contents));
  }

  // Palabra completa bajo el puntero (no depende de cómo el navegador selecciona con doble clic)
  var LETRA = /[\p{L}\p{M}'’\-]/u;
  function palabraEnPunto(doc, x, y) {
    var rango = null;
    if (doc.caretRangeFromPoint) rango = doc.caretRangeFromPoint(x, y);
    else if (doc.caretPositionFromPoint) {
      var p = doc.caretPositionFromPoint(x, y);
      if (p) { rango = doc.createRange(); rango.setStart(p.offsetNode, p.offset); }
    }
    if (!rango || rango.startContainer.nodeType !== 3) return null;
    var nodo = rango.startContainer, txt = nodo.data, i = rango.startOffset, a = i, b = i;
    if (a > 0 && !LETRA.test(txt[a] || "") && LETRA.test(txt[a - 1])) { a--; b--; }
    while (a > 0 && LETRA.test(txt[a - 1])) a--;
    while (b < txt.length && LETRA.test(txt[b])) b++;
    if (b <= a) return null;
    var r = doc.createRange();
    r.setStart(nodo, a);
    r.setEnd(nodo, b);
    return r;
  }

  function enganchar(contents) {
    var doc = contents.document;
    if (doc.__cwaDic) return;
    doc.__cwaDic = true;
    var t = null;
    doc.addEventListener("dblclick", function (e) {
      if (!activo) return;
      var r = palabraEnPunto(doc, e.clientX, e.clientY);
      if (!r) return;
      var sel = (contents.window || doc.defaultView).getSelection();
      sel.removeAllRanges();
      sel.addRange(r);
      clearTimeout(t);
      alSeleccionar(contents);
    });
    doc.addEventListener("mouseup", function (e) {
      if (e.detail >= 2) return; // el doble clic lo atiende dblclick
      clearTimeout(t); t = setTimeout(function () { alSeleccionar(contents); }, 30);
    });
    doc.addEventListener("touchend", function () { clearTimeout(t); t = setTimeout(function () { alSeleccionar(contents); }, 350); });
    doc.addEventListener("mousedown", cerrar);
    doc.addEventListener("keydown", function (e) { if (e.key === "Escape") cerrar(); });
  }

  function botonTitulo() {
    var ctr = document.getElementById("title-controls");
    if (!ctr || document.getElementById("cwa-dic-boton")) return;
    var b = el("a", activo ? "" : "apagado", "Aa?");
    b.id = "cwa-dic-boton";
    b.title = "Diccionario: doble clic en una palabra (clic aquí para activar o desactivar)";
    b.onclick = function () {
      activo = !activo;
      localStorage.setItem(CLAVE_ACTIVO, activo ? "1" : "0");
      b.classList.toggle("apagado", !activo);
      if (!activo) cerrar();
    };
    ctr.insertBefore(b, ctr.firstChild);
  }

  function iniciar() {
    var r = window.reader && window.reader.rendition;
    if (!r) return setTimeout(iniciar, 300);
    botonTitulo();
    try {
      var book = window.reader.book;
      book.loaded.metadata.then(function (m) { langLibro = normLang(m && m.language); });
    } catch (e) { /* sin metadatos: español por defecto */ }
    r.hooks.content.register(enganchar);
    (r.getContents ? r.getContents() : []).forEach(enganchar);
    r.on("relocated", cerrar);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", iniciar);
  else iniciar();
})();
