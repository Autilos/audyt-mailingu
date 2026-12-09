"""raport_pdf.py: cytat Markdown („> ...”) jako ramka w PDF, bez surowego „> ”; plik identyczny w obu skillach."""
import importlib.util
import os
import unittest

KORZEN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLIKI = [os.path.join(KORZEN, "skills", s, "scripts", "raport_pdf.py") for s in ("audyt-getresponse", "audyt-mailerlite")]


def wczytaj(sciezka):
    spec = importlib.util.spec_from_file_location("raport_pdf_" + os.path.basename(os.path.dirname(os.path.dirname(sciezka))), sciezka)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestCytat(unittest.TestCase):
    def test_identyczne_w_obu_skillach(self):
        a, b = (open(p, encoding="utf-8").read() for p in PLIKI)
        self.assertEqual(a, b)

    def test_adnotacja_pokazowa_bez_znaku_cytatu(self):
        md = "# Audyt\n\n> **Raport pokazowy — dane zmyślone.** Fikcyjny sklep\n> z herbatą.\n\nDalej akapit.\n"
        for p in PLIKI:
            h = wczytaj(p).md_na_html(md)
            self.assertIn("<blockquote><p><strong>Raport pokazowy — dane zmyślone.</strong> Fikcyjny sklep z herbatą.</p></blockquote>", h)
            self.assertNotIn("&gt;", h)
            self.assertIn("<p>Dalej akapit.</p>", h)


if __name__ == "__main__":
    unittest.main()
