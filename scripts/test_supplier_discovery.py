import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parent))
from supplier_common import discover_relevant_category_urls
import scan_supplier_candidates as scan
import generate_cloud_automation_report as panel

CATEGORIES = [{"slug": "gola-polo", "collection": "gola-polo"}]
MENU = '''<a href="/produto-nao-e-categoria">produto</a>
<ul class="rd-navbar-nav categoriesHeader"><li><a href="/gola-polo">Polos</a>
<ul><li><a href="/gola-polo/premium">Premium</a></li></ul></li>
<li><a href="https://outro.example/gola-polo">externo</a></li></ul>
<a href="/gola-polo-produto">produto fora do menu</a>'''


class SupplierDiscoveryTest(unittest.TestCase):
    def test_sitemap_404_reads_real_menu_and_reports_source(self):
        meta = {}
        with patch("supplier_common.fetch_text", side_effect=[HTTPError("url", 404, "missing", None, None), MENU]):
            self.assertEqual(["https://www.catalogopoa.com.br/gola-polo", "https://www.catalogopoa.com.br/gola-polo/premium"], discover_relevant_category_urls(CATEGORIES, meta))
        self.assertEqual("public-category-menu", meta["source"])
        self.assertTrue(meta["warnings"])

    def test_access_denials_never_try_fallback(self):
        for status in (401, 403, 429):
            with self.subTest(status=status), patch("supplier_common.fetch_text", side_effect=HTTPError("url", status, "blocked", None, None)) as fetch:
                with self.assertRaises(HTTPError):
                    discover_relevant_category_urls(CATEGORIES)
                self.assertEqual(1, fetch.call_count)

    def test_empty_menu_is_not_reported_as_no_new_products(self):
        with patch("supplier_common.fetch_text", side_effect=[HTTPError("url", 404, "missing", None, None), "<html>Login</html>"]):
            with self.assertRaises(RuntimeError):
                discover_relevant_category_urls(CATEGORIES)

    def test_failure_saves_fresh_report_and_returns_nonzero(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(scan, "ROOT", Path(directory)), patch.object(scan, "today_slug", return_value="2026-12-17"), patch.object(scan, "parse_products_from_index", return_value=([], "", (0, 0))), patch.object(scan, "parse_site_taxonomy", return_value=(CATEGORIES, [])), patch.object(scan, "discover_relevant_category_urls", side_effect=HTTPError("url", 403, "blocked", None, None)):
            with self.assertRaises(SystemExit):
                scan.main()
            report = json.loads((Path(directory) / "data/fornecedor-varreduras/varredura-fornecedor-2026-12-17.json").read_text(encoding="utf-8"))
            self.assertFalse(report["complete"])
            self.assertIn("403", report["errors"][0]["error"])
            self.assertIn("Leitura incompleta", (Path(directory) / "previews/fornecedor-varreduras/aprovacao-fornecedor-2026-12-17.html").read_text(encoding="utf-8"))

    def test_page_limit_fails_instead_of_silent_partial_coverage(self):
        with patch.object(scan, "fetch_text", return_value="listing"), patch.object(scan, "parse_listing_products", side_effect=[[{"url": "/1"}], [{"url": "/2"}]]):
            with self.assertRaises(RuntimeError):
                scan.scan_category("https://www.catalogopoa.com.br/gola-polo", max_pages=2)

    def test_dashboard_shows_latest_failure_instead_of_old_grouped_success(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            scans = root / "data/fornecedor-varreduras"
            scans.mkdir(parents=True)
            (scans / "varredura-fornecedor-agrupada-2026-12-16.json").write_text(json.dumps({"generatedAt": "2026-12-16T11:00:00Z", "groupCount": 3}), encoding="utf-8")
            (scans / "varredura-fornecedor-2026-12-17.json").write_text(json.dumps({"generatedAt": "2026-12-17T11:00:00Z", "complete": False, "errors": [{"error": "HTTP 403"}]}), encoding="utf-8")
            output = root / "previews/automacoes"
            with patch.object(panel, "ROOT", root), patch.object(panel, "SCANS", scans), patch.object(panel, "SIZES", root / "sizes"), patch.object(panel, "AUTOMATIONS", output):
                panel.main()
            html = (output / "painel-relatorios-diarios.html").read_text(encoding="utf-8")
            self.assertIn("Falha na última varredura", html)
            self.assertIn("HTTP 403", html)


if __name__ == "__main__":
    unittest.main()
