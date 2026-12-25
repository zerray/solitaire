from pathlib import Path
import unittest


ROOT = Path(__file__).parents[1]


class GameLinksTest(unittest.TestCase):
    def test_klondike_page_replaces_index(self):
        self.assertTrue((ROOT / "klondike.html").exists())
        self.assertFalse((ROOT / "index.html").exists())

    def test_games_link_to_each_other(self):
        games = ["klondike.html", "spider.html", "freecell.html"]
        for page in games:
            html = (ROOT / page).read_text()
            for other in games:
                with self.subTest(page=page, link=other):
                    self.assertEqual(f'<a href="{other}">' in html, other != page)

    def test_nothing_still_points_at_index_html(self):
        for name in ["klondike.html", "spider.html", "freecell.html", "manifest.webmanifest", "README.md"]:
            with self.subTest(file=name):
                self.assertNotIn("index.html", (ROOT / name).read_text())


if __name__ == "__main__":
    unittest.main()
