"""The popup in a real browser (Chromium through Playwright) against the service and a stand-in reader.

Skipped when Playwright is missing: pip install playwright && python -m playwright install chromium
"""
import os
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.parse import urlparse

from support import service

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover
    sync_playwright = None

READER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "e2e", "reader.html")
TEXT_RANGE = """(w) => {
    const f = document.getElementById('book'), d = f.contentDocument, n = d.getElementById('t').firstChild;
    const i = n.data.indexOf(w), r = d.createRange(); r.setStart(n, i); r.setEnd(n, i + w.length);
    return [f, d, r];
}"""


class Bench(service.Handler):
    def do_GET(self):
        path = urlparse(self.path).path
        if path.startswith("/dictionary/"):
            self.path = self.path[len("/dictionary"):]
            return super().do_GET()
        if path == "/read":
            with open(READER, "rb") as fh:
                return self.send(200, fh.read(), "text/html; charset=utf-8")
        return self.send(404, "{}")


@unittest.skipIf(sync_playwright is None, "Playwright is not installed")
class BrowserCase(unittest.TestCase):
    """Starts the bench server and Chromium; subclasses hold the tests."""

    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Bench)
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.playwright = sync_playwright().start()
        cls.browser = cls.playwright.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()
        cls.server.shutdown()

    def open(self, lang="es", theme=None, **context):
        context.setdefault("locale", "en-US")
        self.context = self.browser.new_context(**context)
        if theme:
            self.context.add_init_script(f"localStorage.setItem('calibre.reader.theme', '{theme}')")
        page = self.context.new_page()
        page.goto(f"{self.base}/read?lang={lang}")
        page.wait_for_function("window.__ready === true")
        return page

    def tearDown(self):
        self.context.close()

    def double_click(self, page, word):
        point = page.evaluate(f"""(w) => {{
            const [f, d, r] = ({TEXT_RANGE})(w), a = r.getBoundingClientRect(), b = f.getBoundingClientRect();
            return {{x: b.left + a.left + a.width / 2, y: b.top + a.top + a.height / 2}};
        }}""", word)
        page.mouse.dblclick(point["x"], point["y"])

    def select_and_release(self, page, word, event):
        page.evaluate(f"""([w, ev]) => {{
            const [f, d, r] = ({TEXT_RANGE})(w), s = f.contentWindow.getSelection();
            s.removeAllRanges(); s.addRange(r);
            d.dispatchEvent(ev === 'touchend' ? new TouchEvent('touchend', {{bubbles: true}})
                                              : new MouseEvent('mouseup', {{bubbles: true, detail: 1}}));
        }}""", [word, event])

    def popup(self, page):
        box = page.locator("#cwa-dic")
        box.wait_for(state="visible")
        page.wait_for_function("!/Searching|Buscando/.test(document.querySelector('#cwa-dic').textContent)")
        return box



@unittest.skipIf(sync_playwright is None, "Playwright is not installed")
class Popup(BrowserCase):
    def test_double_click_shows_definition(self):
        page = self.open()
        self.double_click(page, "corrieron")
        box = self.popup(page)
        self.assertIn("correr", box.inner_text())
        self.assertIn("Ir deprisa", box.inner_text())
        self.assertEqual(box.get_attribute("role"), "dialog")

    def test_part_of_speech_tags_are_explained_in_the_interface_language(self):
        page = self.open(locale="es-ES")
        self.double_click(page, "hidalgo")
        text = self.popup(page).inner_text()
        self.assertIn("[también sustantivo]", text)
        self.assertNotIn("[noun]", text)
        self.assertNotIn("adjective]", text)  # repeats the entry's own part of speech, so it is dropped
        self.assertNotIn("también adjetivo", text)
        page = self.open()
        self.double_click(page, "hidalgo")
        self.assertIn("[also a noun]", self.popup(page).inner_text())

    def test_enclitic(self):
        page = self.open()
        self.double_click(page, "dijéronle")
        self.assertIn("decir", self.popup(page).inner_text())

    def test_french_elision_selected_as_one_word(self):
        page = self.open(lang="fr")
        self.double_click(page, "homme")
        self.assertIn("Être humain", self.popup(page).inner_text())

    def test_escape_closes(self):
        page = self.open()
        self.double_click(page, "casa")
        self.popup(page)
        page.keyboard.press("Escape")
        page.locator("#cwa-dic").wait_for(state="hidden")

    def test_turning_the_page_closes(self):
        page = self.open()
        self.double_click(page, "casa")
        self.popup(page)
        page.evaluate("window.__relocated()")
        page.locator("#cwa-dic").wait_for(state="hidden")

    def test_toggle_disables_and_is_remembered(self):
        page = self.open()
        toggle = page.locator("#title-controls #cwa-dic-toggle")
        self.assertEqual(toggle.inner_text(), "Aa?")
        toggle.click()
        self.assertEqual(toggle.get_attribute("aria-pressed"), "false")
        self.double_click(page, "casa")
        page.wait_for_timeout(400)
        self.assertFalse(page.locator("#cwa-dic").is_visible())
        page.reload()
        page.wait_for_function("window.__ready === true")
        self.assertIn("off", page.locator("#cwa-dic-toggle").get_attribute("class"))

    def test_language_buttons_come_from_the_database(self):
        page = self.open()
        self.double_click(page, "casa")
        buttons = self.popup(page).locator(".foot button").all_inner_texts()
        self.assertEqual(buttons, ["EN", "ES", "FR", "DE", "IT", "PT"])

    def test_english_book(self):
        page = self.open(lang="en")
        self.double_click(page, "ran")
        box = self.popup(page)
        self.assertIn("run", box.inner_text())
        self.assertIn("selected", box.locator("button", has_text="EN").get_attribute("class"))

    def test_iso_639_2_book_language(self):
        page = self.open(lang="fre")
        self.double_click(page, "homme")
        self.assertIn("selected", self.popup(page).locator("button", has_text="FR").get_attribute("class"))

    def test_other_language_notice_and_button(self):
        page = self.open()
        self.double_click(page, "anyone")
        box = self.popup(page)
        self.assertIn("(found in English)", box.inner_text())
        self.assertIn("selected", box.locator("button", has_text="EN").get_attribute("class"))

    def test_switching_language_is_remembered_per_book(self):
        page = self.open()
        self.double_click(page, "casa")
        box = self.popup(page)
        box.locator("button", has_text="EN").click()
        # "casa" is not English: it falls back to Spanish and says so
        page.wait_for_function("document.querySelector('#cwa-dic').textContent.includes('found in Español')")
        self.assertEqual(page.evaluate("localStorage.getItem('cwa.dictionary.lang./book/1')"), "en")

    def test_interface_follows_browser_language(self):
        page = self.open(locale="es-ES")
        self.double_click(page, "casa")
        box = self.popup(page)
        self.assertIn("Web pública", box.inner_text())

    def test_dark_theme(self):
        page = self.open(theme="darkTheme")
        self.double_click(page, "casa")
        self.assertIn("dark", self.popup(page).get_attribute("class"))

    def test_public_website_link(self):
        page = self.open()
        self.double_click(page, "casa")
        link = self.popup(page).locator("a", has_text="Public website")
        self.assertEqual(link.get_attribute("href"), "https://dle.rae.es/casa")
        self.assertIn("noopener", link.get_attribute("rel"))

    def test_dictionary_text_cannot_inject_html(self):
        page = self.open()
        page.route("**/api/define*", lambda route: route.fulfill(
            content_type="application/json",
            body='{"lang":"es","blocks":[{"word":"<img src=x onerror=window.__xss=1>","via":null,'
                 '"entries":[{"source":"es-es","w":"x","s":[{"g":"<b id=injected>x</b>"}]}]}]}'))
        self.double_click(page, "casa")
        self.popup(page)
        self.assertEqual(page.locator("#cwa-dic img, #injected").count(), 0)
        self.assertIsNone(page.evaluate("window.__xss"))

    def test_service_error(self):
        page = self.open()
        page.route("**/api/define*", lambda route: route.fulfill(status=503, body="{}"))
        self.double_click(page, "casa")
        page.wait_for_function("document.querySelector('#cwa-dic') && "
                               "document.querySelector('#cwa-dic').textContent.includes('Could not reach')")

    def test_touch_long_press_selection(self):
        """What a phone does on long-press: it selects the word, then the finger lifts (touchend)."""
        page = self.open(has_touch=True, is_mobile=True, viewport={"width": 390, "height": 700})
        self.select_and_release(page, "hidalgo", "touchend")
        box = self.popup(page)
        self.assertIn("nobleza", box.inner_text())
        frame = box.bounding_box()
        self.assertLessEqual(frame["x"] + frame["width"], 390)

    def test_multi_word_selection_is_ignored(self):
        page = self.open()
        self.select_and_release(page, "El hidalgo dijéronle", "mouseup")
        page.wait_for_timeout(300)
        self.assertEqual(page.locator("#cwa-dic").count(), 0)


if __name__ == "__main__":
    unittest.main()
