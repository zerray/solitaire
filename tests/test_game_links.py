from pathlib import Path
import unittest


ROOT = Path(__file__).parents[1]


class GameLinksTest(unittest.TestCase):
    def test_klondike_page_replaces_index(self):
        self.assertTrue((ROOT / "klondike.html").exists())
        self.assertFalse((ROOT / "index.html").exists())

    def test_games_link_to_each_other(self):
        klondike = (ROOT / "klondike.html").read_text()
        spider = (ROOT / "spider.html").read_text()
        self.assertIn('<a href="spider.html">', klondike)
        self.assertIn('<a href="klondike.html">', spider)

    def test_nothing_still_points_at_index_html(self):
        for name in ["klondike.html", "spider.html", "manifest.webmanifest", "README.md"]:
            with self.subTest(file=name):
                self.assertNotIn("index.html", (ROOT / name).read_text())


if __name__ == "__main__":
    unittest.main()
