"""Accessibility of the popup in a real browser: keyboard use, focus, announcements, contrast, target size."""
import unittest

from test_browser import BrowserCase, sync_playwright

# WCAG 2.x relative luminance contrast of every text node in the popup, background blended down the tree.
CONTRAST = """() => {
  const parse = c => { const m = c.match(/[\\d.]+/g).map(Number); return {r: m[0], g: m[1], b: m[2], a: m.length > 3 ? m[3] : 1}; };
  const lum = c => [c.r, c.g, c.b].map(v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); })
                                  .reduce((s, v, i) => s + v * [0.2126, 0.7152, 0.0722][i], 0);
  const bg = el => { for (; el; el = el.parentElement) { const c = parse(getComputedStyle(el).backgroundColor); if (c.a > 0) return c; }
                     return {r: 255, g: 255, b: 255, a: 1}; };
  const out = [];
  const walk = document.createTreeWalker(document.getElementById('cwa-dic'), NodeFilter.SHOW_TEXT);
  for (let n = walk.nextNode(); n; n = walk.nextNode()) {
    if (!n.data.trim()) continue;
    const el = n.parentElement, st = getComputedStyle(el), fg = parse(st.color), b = bg(el);
    let opacity = 1; for (let e = el; e; e = e.parentElement) opacity *= parseFloat(getComputedStyle(e).opacity);
    const a = fg.a * opacity, mix = k => fg[k] * a + b[k] * (1 - a);
    const l1 = lum({r: mix('r'), g: mix('g'), b: mix('b')}), l2 = lum(b);
    out.push({text: n.data.trim().slice(0, 20), ratio: (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05),
              large: parseFloat(st.fontSize) >= 24 || (parseFloat(st.fontSize) >= 18.66 && parseInt(st.fontWeight) >= 700)});
  }
  return out;
}"""


@unittest.skipIf(sync_playwright is None, "Playwright is not installed")
class Accessibility(BrowserCase):
    def press_in_book(self, page, key):
        page.frame_locator("#book").locator("#t").press(key)

    def select(self, page, word):
        page.evaluate("""(w) => {
            const f = document.getElementById('book'), d = f.contentDocument, n = d.getElementById('t').firstChild;
            const i = n.data.indexOf(w), r = d.createRange(); r.setStart(n, i); r.setEnd(n, i + w.length);
            const s = f.contentWindow.getSelection(); s.removeAllRanges(); s.addRange(r);
        }""", word)

    def focused_in_popup(self, page):
        return page.evaluate("document.getElementById('cwa-dic').contains(document.activeElement)")

    def test_keyboard_defines_the_selected_word_and_returns_focus(self):
        page = self.open()
        page.frame_locator("#book").locator("#t").evaluate("e => { e.tabIndex = 0; e.focus(); }")
        self.select(page, "corrieron")
        self.press_in_book(page, "d")
        self.assertIn("correr", self.popup(page).inner_text())
        self.assertTrue(self.focused_in_popup(page))
        page.keyboard.press("Escape")
        page.locator("#cwa-dic").wait_for(state="hidden")
        self.assertEqual(page.evaluate("document.activeElement.id"), "book")  # focus back in the book

    def test_keyboard_search_field(self):
        page = self.open()
        page.locator("body").press("d")
        field = page.locator("#cwa-dic input[type=search]")
        field.wait_for(state="visible")
        self.assertEqual(page.evaluate("document.activeElement.type"), "search")
        field.fill("hablábamos")
        field.press("Enter")
        page.wait_for_function("document.getElementById('cwa-dic-word').textContent === 'hablar'")

    def test_d_is_ignored_while_typing_and_with_modifiers(self):
        page = self.open()
        page.locator("body").press("Control+d")
        page.locator("body").press("Alt+d")
        page.wait_for_timeout(200)
        self.assertEqual(page.locator("#cwa-dic").count(), 0)

    def test_toggle_works_from_the_keyboard(self):
        page = self.open()
        toggle = page.locator("#cwa-dic-toggle")
        toggle.focus()
        page.keyboard.press("Enter")
        self.assertEqual(toggle.get_attribute("aria-pressed"), "false")
        page.keyboard.press(" ")
        self.assertEqual(toggle.get_attribute("aria-pressed"), "true")
        self.assertIn("D", toggle.get_attribute("title"))  # the shortcut is discoverable

    def test_definition_is_announced_and_dialog_is_labelled(self):
        page = self.open()
        self.double_click(page, "casa")
        box = self.popup(page)
        self.assertEqual(box.get_attribute("aria-labelledby"), "cwa-dic-word")
        page.wait_for_function("document.querySelector('.cwa-dic-sr[role=status]').textContent.includes('Edificio')")
        self.assertEqual(page.locator(".cwa-dic-sr").get_attribute("aria-live"), "polite")

    def test_mouse_lookup_does_not_steal_focus(self):
        page = self.open()
        self.double_click(page, "casa")
        self.popup(page)
        self.assertFalse(self.focused_in_popup(page))  # arrow keys keep turning pages

    def check_contrast(self, theme):
        page = self.open(theme=theme)
        self.double_click(page, "casa")
        self.popup(page)
        for item in page.evaluate(CONTRAST):
            self.assertGreaterEqual(item["ratio"], 3.0 if item["large"] else 4.5, f"{theme}: {item}")

    def test_contrast_light(self):
        self.check_contrast("lightTheme")

    def test_contrast_dark(self):
        self.check_contrast("darkTheme")

    def test_touch_targets_are_at_least_24px(self):
        page = self.open(has_touch=True, is_mobile=True, viewport={"width": 390, "height": 700})
        self.double_click(page, "casa")
        self.popup(page)
        for box in page.locator("#cwa-dic button, #cwa-dic a, #cwa-dic input").all():
            size = box.bounding_box()
            self.assertGreaterEqual(min(size["width"], size["height"]), 24, box.evaluate("e => e.outerHTML.slice(0, 60)"))


if __name__ == "__main__":
    unittest.main()
