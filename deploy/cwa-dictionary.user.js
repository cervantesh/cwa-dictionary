// ==UserScript==
// @name         cwa-dictionary loader
// @namespace    https://github.com/cervantesh/cwa-dictionary
// @version      0.3.1
// @description  Loads the cwa-dictionary popup in the Calibre-Web-Automated EPUB reader, without editing CWA.
// @license      GPL-3.0-or-later
// @match        https://cwa.example.com/read/*
// @grant        none
// @run-at       document-end
// ==/UserScript==
// Change @match to your CWA address (keep /read/*). The service must be reachable at /dictionary/ on that
// same address (see deploy/Caddyfile.example or deploy/nginx.example.conf).
(function () {
  "use strict";
  var script = document.createElement("script");
  script.src = location.origin + "/dictionary/cwa-dictionary.js";
  script.defer = true;
  document.head.appendChild(script);
})();
