from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path

from scripts import enhance_archive


class TestEnhanceArchive(unittest.TestCase):
    def test_homepage_metadata_and_idempotency(self) -> None:
        raw = (
            "<!DOCTYPE html><html><head>"
            '<meta charset="utf-8">'
            '<meta name="p:domain_verify" content="9859bae79f23dfe069d1146571083aaf">'
            "<title>Grimoire</title>"
            '<meta name="description" content="A pseudo magic collection.">'
            '<script defer src="https://antics-api.turtletech.us/antics.js"></script>'
            "</head><body>"
            '<header class="header gridHead headContent"><h1>Grimoire</h1></header>'
            "<article><p>Historical content</p></article>"
            "</body></html>"
        )
        once = enhance_archive.enhance_html(raw, "index.html")
        twice = enhance_archive.enhance_html(once, "index.html")
        self.assertEqual(once, twice)
        self.assertIn('<html lang="en">', once)
        self.assertIn('<link rel="canonical" href="https://grimoire.science/">', once)
        self.assertIn('property="og:type" content="website"', once)
        self.assertIn('property="og:image:alt"', once)
        self.assertIn('name="twitter:image:alt"', once)
        self.assertIn('name="p:domain_verify"', once)
        self.assertIn("https://antics-api.turtletech.us/antics.js", once)
        self.assertEqual(len(re.findall(r"<h1\b", once)), 1)

    def test_article_demotes_duplicate_header_h1_and_emits_article_ld(self) -> None:
        raw = (
            "<!DOCTYPE html><html><head>"
            "<title>Metalsmith Math - Grimoire</title>"
            '<meta name="description" content="Math rendering methods">'
            "</head><body>"
            '<header class="header gridHead headContent"><h1>Grimoire</h1></header>'
            "<article><h1>Metalsmith Math</h1><p>Body preserved.</p></article>"
            "</body></html>"
        )
        out = enhance_archive.enhance_html(raw, "metalsmith-math/index.html")
        self.assertEqual(len(re.findall(r"<h1\b", out)), 1)
        self.assertIn("<h1>Metalsmith Math</h1>", out)
        self.assertIn("Body preserved.", out)
        self.assertIn(
            '<link rel="canonical" href="https://grimoire.science/metalsmith-math/">',
            out,
        )
        ld_match = re.search(r'<script type="application/ld\+json">(.*?)</script>', out)
        self.assertIsNotNone(ld_match)
        payload = json.loads(ld_match.group(1))
        self.assertEqual(payload["@type"], "Article")
        self.assertEqual(payload["headline"], "Metalsmith Math")

    def test_article_demotes_extra_body_h1_to_h2(self) -> None:
        raw = (
            "<!DOCTYPE html><html><head>"
            "<title>JGEEBILS - Grimoire</title>"
            "</head><body>"
            '<header class="header gridHead headContent"><h1>Grimoire</h1></header>'
            '<article><h1>JGEEBILS</h1><h1 id="writeup">JGEEBILS Writeup</h1></article>'
            "</body></html>"
        )
        out = enhance_archive.enhance_html(raw, "jgeebils/index.html")
        self.assertEqual(len(re.findall(r"<h1\b", out)), 1)
        self.assertIn("<h1>JGEEBILS</h1>", out)
        self.assertIn('<h2 id="writeup">JGEEBILS Writeup</h2>', out)

    def test_enhance_archive_writes_crawler_files_and_preserves_keybase(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "keybase.txt").write_text("proof\n", encoding="utf-8")
            (root / "index.html").write_text(
                "<!DOCTYPE html><html><head><title>Grimoire</title></head>"
                "<body><h1>Grimoire</h1></body></html>",
                encoding="utf-8",
            )
            post = root / "batch-reactors"
            post.mkdir()
            (post / "index.html").write_text(
                "<!DOCTYPE html><html><head><title>Batch Reactors - Grimoire</title>"
                "</head><body><h1>Batch Reactors</h1></body></html>",
                encoding="utf-8",
            )
            fake_og = root / "src-og.png"
            fake_og.write_bytes(b"\x89PNG\r\n\x1a\n")
            summary = enhance_archive.enhance_archive(root, og_card_src=fake_og)
            self.assertEqual(summary["html_files"], 2)
            self.assertEqual(summary["sitemap_urls"], 2)
            self.assertEqual(
                (root / "keybase.txt").read_text(encoding="utf-8"), "proof\n"
            )
            robots = (root / "robots.txt").read_text(encoding="utf-8")
            self.assertIn(
                "Content-Signal: ai-train=yes, search=yes, ai-input=yes", robots
            )
            sitemap = (root / "sitemap.xml").read_text(encoding="utf-8")
            self.assertIn("<loc>https://grimoire.science/</loc>", sitemap)
            self.assertIn(
                "<loc>https://grimoire.science/batch-reactors/</loc>", sitemap
            )
            self.assertNotIn("index.html</loc>", sitemap)
            self.assertTrue((root / "llms.txt").is_file())
            self.assertTrue((root / "og-card.png").is_file())
            self.assertTrue((root / "_headers").is_file())
            self.assertTrue((root / ".well-known" / "security.txt").is_file())
            self.assertTrue(
                (root / ".well-known" / "agent-skills" / "index.json").is_file()
            )
            self.assertTrue((root / "js" / "sota-agent.js").is_file())
            self.assertTrue((root / "css" / "sota-fonts.css").is_file())
            rendered_index = (root / "index.html").read_text(encoding="utf-8")
            self.assertIn('name="color-scheme" content="light"', rendered_index)
            self.assertIn('src="/js/sota-agent.js"', rendered_index)
            self.assertIn('rel="https://agentskills.io/rel/index"', rendered_index)

    def test_inline_antics_script_removed_for_strict_csp(self) -> None:
        raw = (
            "<!DOCTYPE html><html lang=\"en\"><head><title>Grimoire</title>"
            '<script defer src="https://antics-api.turtletech.us/antics.js"></script>'
            "<script>window.antics=window.antics||{event:function(){}};</script>"
            '<link rel="canonical" href="https://grimoire.science/">'
            "</head><body><h1>Grimoire</h1></body></html>"
        )
        out = enhance_archive.enhance_html(raw, "index.html")
        self.assertNotIn("window.antics=window.antics", out)
        self.assertIn('src="/js/sota-agent.js"', out)
        self.assertEqual(out, enhance_archive.enhance_html(out, "index.html"))


if __name__ == "__main__":
    unittest.main()
