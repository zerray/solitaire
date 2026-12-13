from pathlib import Path
import json
import subprocess
import unittest


SPIDER_HTML = Path(__file__).parents[1] / "spider.html"

# Helpers available to every snippet: build cards and columns tersely.
JS_HELPERS = """
const card = (value, suit = '♠', isFaceUp = true) => ({ value, suit, isFaceUp });
const run = (from, to, suit = '♠') => {
  const cards = [];
  for (let v = from; v >= to; v--) cards.push(card(v, suit));
  return cards;
};
const down = (n) => Array.from({ length: n }, () => card(1, '♣', false));
"""


def run_spider(snippet):
    """Evaluate a JS snippet against spider.html's game script and return its JSON result."""
    html = SPIDER_HTML.read_text()
    script = html.split("<script>", 1)[1].split("// Boot", 1)[0]
    source = script + JS_HELPERS + f"\n__result = JSON.stringify((() => {{ {snippet} }})());"
    node_script = f"""
const vm = require('vm');
const noopElement = {{ addEventListener() {{}}, style: {{}}, dataset: {{}} }};
const context = {{
  window: {{ addEventListener() {{}}, innerWidth: 390, innerHeight: 844 }},
  document: {{ getElementById() {{ return noopElement; }}, documentElement: {{ style: {{ setProperty() {{}} }} }} }},
  localStorage: {{ getItem() {{ return null; }}, setItem() {{}} }},
  setInterval, clearInterval, setTimeout, clearTimeout,
  Math, Date, JSON, Map, Number, Array, Object
}};
vm.runInNewContext({json.dumps(source)}, context);
console.log(context.__result);
"""
    result = subprocess.run(["node", "-e", node_script], capture_output=True, text=True)
    if result.returncode != 0:
        raise AssertionError(result.stderr)
    return json.loads(result.stdout.strip().splitlines()[-1])


class DeckTest(unittest.TestCase):
    def test_every_difficulty_uses_104_cards_split_evenly_across_suits(self):
        for suits, expected in [(1, {"♠": 104}), (2, {"♠": 52, "♥": 52}),
                                (4, {"♠": 26, "♥": 26, "♦": 26, "♣": 26})]:
            with self.subTest(suits=suits):
                summary = run_spider(f"""
                    const deck = createDeck({suits});
                    const bySuit = {{}};
                    deck.forEach(c => bySuit[c.suit] = (bySuit[c.suit] || 0) + 1);
                    const perRank = {{}};
                    deck.forEach(c => perRank[c.suit + c.value] = (perRank[c.suit + c.value] || 0) + 1);
                    return {{
                        size: deck.length,
                        uniqueIds: new Set(deck.map(c => c.id)).size,
                        bySuit,
                        rankCounts: [...new Set(Object.values(perRank))],
                        anyFaceUp: deck.some(c => c.isFaceUp),
                        colors: [...new Set(deck.map(c => c.suit + c.color))].sort(),
                    }};
                """)
                self.assertEqual(summary["size"], 104)
                self.assertEqual(summary["uniqueIds"], 104)
                self.assertEqual(summary["bySuit"], expected)
                self.assertEqual(summary["rankCounts"], [8 // suits])
                self.assertFalse(summary["anyFaceUp"])
                for entry in summary["colors"]:
                    self.assertIn(entry, ["♠black", "♣black", "♥red", "♦red"])

    def test_shuffle_returns_a_permutation_without_mutating_input(self):
        result = run_spider("""
            const deck = createDeck(4);
            const before = deck.map(c => c.id);
            const shuffled = shuffle(deck);
            return {
                unchanged: deck.map(c => c.id).join() === before.join(),
                sameCards: [...shuffled.map(c => c.id)].sort().join() === [...before].sort().join(),
                newArray: shuffled !== deck,
            };
        """)
        self.assertEqual(result, {"unchanged": True, "sameCards": True, "newArray": True})


class DealTest(unittest.TestCase):
    def test_initial_deal_builds_ten_columns_and_a_50_card_stock(self):
        result = run_spider("""
            const deck = createDeck(2);
            const piles = dealInitial(deck);
            const all = [...piles.stock, ...piles.tableau.flat()];
            return {
                sizes: piles.tableau.map(c => c.length),
                stock: piles.stock.length,
                foundations: piles.foundations.length,
                allCardsOnce: new Set(all).size === 104 && all.length === 104,
                topsFaceUp: piles.tableau.every(c => c[c.length - 1].isFaceUp),
                othersFaceDown: piles.tableau.every(c => c.slice(0, -1).every(x => !x.isFaceUp)),
                stockFaceDown: piles.stock.every(c => !c.isFaceUp),
            };
        """)
        self.assertEqual(result["sizes"], [6, 6, 6, 6, 5, 5, 5, 5, 5, 5])
        self.assertEqual(result["stock"], 50)
        self.assertEqual(result["foundations"], 0)
        self.assertTrue(result["allCardsOnce"])
        self.assertTrue(result["topsFaceUp"])
        self.assertTrue(result["othersFaceDown"])
        self.assertTrue(result["stockFaceDown"])

    def test_cannot_deal_with_an_empty_column_or_empty_stock(self):
        result = run_spider("""
            const full = () => Array.from({ length: 10 }, () => [card(5)]);
            const withEmpty = full(); withEmpty[3] = [];
            return [
                canDeal({ stock: down(10), tableau: full() }),
                canDeal({ stock: down(10), tableau: withEmpty }),
                canDeal({ stock: [], tableau: full() }),
            ];
        """)
        self.assertEqual(result, [True, False, False])

    def test_deal_row_puts_one_face_up_card_on_every_column(self):
        result = run_spider("""
            const stock = Array.from({ length: 20 }, (_, i) => ({ value: (i % 13) + 1, suit: '♠', isFaceUp: false, n: i }));
            const piles = { stock, tableau: Array.from({ length: 10 }, () => [card(9)]), foundations: [] };
            const dealt = dealRow(piles);
            return {
                dealt: dealt.map(c => c.n),
                stock: piles.stock.length,
                heights: piles.tableau.map(c => c.length),
                tops: piles.tableau.map(c => c[c.length - 1].n),
                faceUp: dealt.every(c => c.isFaceUp),
            };
        """)
        self.assertEqual(result["dealt"], list(range(19, 9, -1)))
        self.assertEqual(result["tops"], list(range(19, 9, -1)))
        self.assertEqual(result["stock"], 10)
        self.assertEqual(result["heights"], [2] * 10)
        self.assertTrue(result["faceUp"])


class MoveRulesTest(unittest.TestCase):
    def test_movable_run_requires_face_up_same_suit_descending_cards(self):
        result = run_spider("""
            const column = [...down(2), card(9, '♥'), ...run(8, 5)];
            const mixed = [card(7), card(6, '♥'), card(5)];
            const gap = [card(7), card(5)];
            const size = (r) => r === null ? null : r.length;
            return {
                wholeRun: size(getMovableRun(column, 3)),
                midRun: size(getMovableRun(column, 5)),
                topOnly: size(getMovableRun(column, 6)),
                brokenBySuit: size(getMovableRun(column, 2)),
                faceDown: size(getMovableRun(column, 1)),
                outOfRange: size(getMovableRun(column, 7)),
                negative: size(getMovableRun(column, -1)),
                mixedSuits: size(getMovableRun(mixed, 0)),
                rankGap: size(getMovableRun(gap, 0)),
            };
        """)
        self.assertEqual(result, {
            "wholeRun": 4, "midRun": 2, "topOnly": 1,
            "brokenBySuit": None, "faceDown": None,
            "outOfRange": None, "negative": None,
            "mixedSuits": None, "rankGap": None,
        })

    def test_run_can_be_placed_on_next_rank_of_any_suit_or_empty_column(self):
        result = run_spider("""
            const r = run(7, 6);
            return {
                empty: canPlaceRun(r, []),
                sameSuit: canPlaceRun(r, [card(8)]),
                otherSuit: canPlaceRun(r, [card(8, '♥')]),
                wrongRank: canPlaceRun(r, [card(9)]),
                lowerRank: canPlaceRun(r, [card(6)]),
                faceDownTop: canPlaceRun(r, [card(8, '♠', false)]),
                emptyRun: canPlaceRun([], []),
            };
        """)
        self.assertEqual(result, {
            "empty": True, "sameSuit": True, "otherSuit": True,
            "wrongRank": False, "lowerRank": False, "faceDownTop": False,
            "emptyRun": False,
        })

    def test_move_run_transfers_cards_and_reveals_the_new_top(self):
        result = run_spider("""
            const piles = { stock: [], foundations: [], tableau: [
                [...down(2), ...run(6, 4)],
                [card(7, '♥')],
            ]};
            const moved = moveRun(piles, 0, 2, 1);
            return {
                moved: moved.map(c => c.value),
                source: piles.tableau[0].map(c => [c.value, c.isFaceUp]),
                target: piles.tableau[1].map(c => c.value),
            };
        """)
        self.assertEqual(result["moved"], [6, 5, 4])
        self.assertEqual(result["source"], [[1, False], [1, True]])
        self.assertEqual(result["target"], [7, 6, 5, 4])


class CompletedRunTest(unittest.TestCase):
    def test_finds_a_king_to_ace_same_suit_run_at_the_end_of_a_column(self):
        result = run_spider("""
            return {
                exact: findCompletedRun(run(13, 1)),
                onTopOfOthers: findCompletedRun([...down(3), card(5, '♥'), ...run(13, 1)]),
                mixedSuit: findCompletedRun([...run(13, 7), ...run(6, 1, '♥')]),
                missingKing: findCompletedRun(run(12, 1)),
                notEndingInAce: findCompletedRun([...run(13, 1), card(9)]),
                empty: findCompletedRun([]),
            };
        """)
        self.assertEqual(result, {
            "exact": 0, "onTopOfOthers": 4, "mixedSuit": -1,
            "missingKing": -1, "notEndingInAce": -1, "empty": -1,
        })

    def test_collect_moves_completed_runs_to_foundations_and_reveals_cards(self):
        result = run_spider("""
            const piles = { stock: [], foundations: [], tableau: [
                [...down(2), ...run(13, 1)],
                run(13, 1, '♥'),
                run(12, 1),
            ]};
            const collected = collectCompletedRuns(piles);
            return {
                collected: collected.length,
                foundations: piles.foundations.map(r => [r.length, r[0].value, r[12].value]),
                heights: piles.tableau.map(c => c.length),
                revealed: piles.tableau[0][1].isFaceUp,
                stillHidden: piles.tableau[0][0].isFaceUp,
            };
        """)
        self.assertEqual(result["collected"], 2)
        self.assertEqual(result["foundations"], [[13, 13, 1], [13, 13, 1]])
        self.assertEqual(result["heights"], [2, 0, 12])
        self.assertTrue(result["revealed"])
        self.assertFalse(result["stillHidden"])


class AutoMoveTest(unittest.TestCase):
    def test_prefers_a_same_suit_target(self):
        target = run_spider("""
            const tableau = [[card(8, '♥')], [card(8, '♠')], [], [card(10), ...run(7, 6)]];
            return findAutoMoveTarget(tableau, 3, 1);
        """)
        self.assertEqual(target, 1)

    def test_falls_back_to_any_suit_then_empty_column(self):
        result = run_spider("""
            const anySuit = [[card(3)], [], [card(8, '♥')], [card(10), ...run(7, 6)]];
            const emptyOnly = [[card(3)], [], [card(10), ...run(7, 6)]];
            return [findAutoMoveTarget(anySuit, 3, 1), findAutoMoveTarget(emptyOnly, 2, 1)];
        """)
        self.assertEqual(result, [2, 1])

    def test_does_not_move_a_whole_column_into_an_empty_one(self):
        result = run_spider("""
            const tableau = [[], run(7, 6), [card(8, '♥')]];
            const onlyEmpty = [[], run(7, 6), [card(3)]];
            return [findAutoMoveTarget(tableau, 1, 0), findAutoMoveTarget(onlyEmpty, 1, 0)];
        """)
        self.assertEqual(result, [2, -1])

    def test_returns_minus_one_for_a_run_that_cannot_move(self):
        target = run_spider("""
            const tableau = [[card(8)], [card(7), card(6, '♥')]];
            return findAutoMoveTarget(tableau, 1, 0);
        """)
        self.assertEqual(target, -1)


class StackOffsetTest(unittest.TestCase):
    def test_uses_natural_offsets_when_the_column_fits(self):
        offsets = run_spider("return getStackOffsets([...down(5), ...run(13, 8)], 100, 10000);")
        self.assertAlmostEqual(offsets["down"], 12)
        self.assertAlmostEqual(offsets["up"], 25)

    def test_squeezes_face_down_cards_first(self):
        # 5 down + 6 up: natural span = 5*12 + 5*25 = 185; budget = 270 - 100 = 170.
        offsets = run_spider("return getStackOffsets([...down(5), ...run(13, 8)], 100, 270);")
        self.assertAlmostEqual(offsets["up"], 25)
        self.assertAlmostEqual(offsets["down"], (170 - 5 * 25) / 5)

    def test_then_squeezes_face_up_cards_down_to_a_readable_minimum(self):
        result = run_spider("""
            const column = [...down(5), ...run(13, 3)];
            return [getStackOffsets(column, 100, 300), getStackOffsets(column, 100, 150)];
        """)
        moderate, tiny = result
        # 5 down at min (4 each) leaves 200 - 20 = 180 for 10 face-up gaps.
        self.assertAlmostEqual(moderate["down"], 4)
        self.assertAlmostEqual(moderate["up"], 18)
        self.assertAlmostEqual(tiny["down"], 4)
        self.assertAlmostEqual(tiny["up"], 17)

    def test_handles_columns_without_face_up_gaps(self):
        result = run_spider("""
            return [getStackOffsets([], 100, 50), getStackOffsets([...down(9), card(5)], 100, 120)];
        """)
        empty, allDown = result
        self.assertAlmostEqual(empty["down"], 12)
        self.assertAlmostEqual(empty["up"], 25)
        self.assertAlmostEqual(allDown["down"], 4)
        self.assertAlmostEqual(allDown["up"], 25)


class LayoutTest(unittest.TestCase):
    def layout(self, *args):
        return run_spider(f"return computeLayout({', '.join(map(str, args))});")

    def test_portrait_phone_uses_a_top_row_and_ten_columns(self):
        lay = self.layout(390, 844, 100, 60, 20)
        w, h = lay["cardW"], lay["cardH"]
        self.assertFalse(lay["landscape"])
        self.assertAlmostEqual(h, w * 1.45)
        self.assertLessEqual(lay["boardWidth"], 370 + 1e-9)
        self.assertEqual(len(lay["tabs"]), 10)
        self.assertEqual(len(lay["founds"]), 8)
        xs = [t["x"] for t in lay["tabs"]]
        for left, right in zip(xs, xs[1:]):
            self.assertGreater(right - left, w)
        self.assertAlmostEqual(xs[-1] + w, lay["boardWidth"])
        self.assertTrue(all(t["y"] > h for t in lay["tabs"]))
        self.assertAlmostEqual(lay["stock"]["x"], xs[-1])
        # The fanned stock must not run into the last foundation slot.
        stock_left = lay["stock"]["x"] - 4 * 0.18 * w
        self.assertGreater(stock_left, lay["founds"][7]["x"] + w)
        self.assertAlmostEqual(lay["tableauMaxHeight"], 844 - 100 - 60 - lay["tabs"][0]["y"])

    def test_desktop_width_is_capped(self):
        lay = self.layout(1920, 1080, 90, 60, 20)
        self.assertLessEqual(lay["boardWidth"], 960 + 1e-9)

    def test_short_desktop_window_shrinks_cards_to_fit_a_reference_column(self):
        lay = self.layout(1366, 600, 90, 60, 20)
        reference_column = 1 + 5 * 0.12 + 10 * 0.25
        self.assertLessEqual(lay["tabs"][0]["y"] + reference_column * lay["cardH"], 600 - 90 - 60 + 1e-9)

    def test_landscape_phone_moves_stock_and_foundations_to_a_reserve_column(self):
        lay = self.layout(844, 390, 58, 6, 16)
        w, h = lay["cardW"], lay["cardH"]
        available = 390 - 58 - 6
        self.assertTrue(lay["landscape"])
        self.assertLessEqual(lay["boardWidth"], 828 + 1e-9)
        self.assertTrue(all(t["y"] == 0 for t in lay["tabs"]))
        tableau_right = lay["tabs"][9]["x"] + w
        self.assertGreater(lay["stock"]["x"], tableau_right)
        self.assertAlmostEqual(lay["stock"]["x"] + w, lay["boardWidth"])
        self.assertTrue(all(f["x"] == lay["stock"]["x"] for f in lay["founds"]))
        stock_bottom = lay["stock"]["y"] + h * (1 + 4 * 0.08)
        self.assertGreater(lay["founds"][0]["y"], stock_bottom)
        self.assertLessEqual(lay["founds"][7]["y"] + h, available + 1e-9)
        reference_column = 1 + 5 * 0.12 + 10 * 0.25
        self.assertLessEqual(reference_column * h, available + 1e-9)
        self.assertAlmostEqual(lay["tableauMaxHeight"], available)


class NewGameConfirmationTest(unittest.TestCase):
    def request_new_game(self, started, won, answer):
        return run_spider(f"""
            const prompts = [];
            let newGames = 0;
            confirm = (message) => {{ prompts.push(message); return {json.dumps(answer)}; }};
            initGame = () => {{ newGames++; }};
            isGameStarted = {json.dumps(started)};
            isGameWon = {json.dumps(won)};
            requestNewGame();
            return {{ prompts: prompts.length, newGames }};
        """)

    def test_starts_immediately_before_the_first_move(self):
        self.assertEqual(self.request_new_game(False, False, False), {"prompts": 0, "newGames": 1})

    def test_starts_immediately_after_a_win(self):
        self.assertEqual(self.request_new_game(True, True, False), {"prompts": 0, "newGames": 1})

    def test_asks_during_a_game_and_keeps_it_when_cancelled(self):
        self.assertEqual(self.request_new_game(True, False, False), {"prompts": 1, "newGames": 0})

    def test_asks_during_a_game_and_restarts_when_confirmed(self):
        self.assertEqual(self.request_new_game(True, False, True), {"prompts": 1, "newGames": 1})

    def test_new_game_button_goes_through_the_confirmation(self):
        html = SPIDER_HTML.read_text()
        self.assertIn('<button class="refresh-btn" onclick="requestNewGame()" title="New Game">', html)


class PageMetadataTest(unittest.TestCase):
    def test_spider_page_supports_home_screen_mode(self):
        html = SPIDER_HTML.read_text()
        self.assertIn('<meta name="apple-mobile-web-app-capable" content="yes">', html)
        self.assertIn('<meta name="apple-mobile-web-app-title" content="Spider">', html)
        self.assertIn('<link rel="canonical" href="https://zerray.me/spider.html">', html)

    def test_spider_page_uses_the_shared_home_screen_icon(self):
        html = SPIDER_HTML.read_text()
        self.assertIn('<link rel="apple-touch-icon" href="klondike-icon.png">', html)
        self.assertTrue((SPIDER_HTML.parent / "klondike-icon.png").exists())


if __name__ == "__main__":
    unittest.main()
