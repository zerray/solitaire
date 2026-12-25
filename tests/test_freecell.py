from pathlib import Path
import json
import subprocess
import unittest


FREECELL_HTML = Path(__file__).parents[1] / "freecell.html"

# Helpers available to every snippet: build cards and piles tersely.
JS_HELPERS = """
const card = (value, suit = '♠') => ({ value, suit, color: COLORS[suit] });
// Alternating-colour run, starting with a black card.
const run = (from, to) => {
  const cards = [];
  for (let v = from; v >= to; v--) cards.push(card(v, (from - v) % 2 ? '♥' : '♠'));
  return cards;
};
const suitPile = (suit, upTo) => Array.from({ length: upTo }, (_, i) => card(i + 1, suit));
const pad = (arr, n) => [...arr, ...Array.from({ length: n - arr.length }, () => [])];
// Unlisted columns are filled with a lone black ace so they are neither empty nor a target.
const board = ({ cells = [], foundations = [], tableau = [], empty = 0 }) => ({
  cells: pad(cells, 4),
  foundations: pad(foundations, 4),
  tableau: [...tableau, ...Array.from({ length: 8 - tableau.length }, (_, i) =>
    i < empty ? [] : [card(1, '♣')])],
});
const fillCells = (n) => Array.from({ length: n }, () => [card(13, '♣')]);
const tab = (index) => ({ type: 'tableau', index });
const cell = (index) => ({ type: 'cells', index });
const found = (index) => ({ type: 'foundations', index });
"""


def run_freecell(snippet):
    """Evaluate a JS snippet against freecell.html's game script and return its JSON result."""
    html = FREECELL_HTML.read_text()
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


class DealTest(unittest.TestCase):
    def test_deals_all_52_cards_into_eight_columns(self):
        result = run_freecell("""
            const deck = createDeck();
            const piles = dealInitial(shuffle(deck));
            return {
                unique: new Set(deck.map(c => c.suit + c.value)).size,
                sizes: piles.tableau.map(c => c.length),
                dealtOnce: new Set(piles.tableau.flat()).size,
                cells: piles.cells, foundations: piles.foundations,
            };
        """)
        self.assertEqual(result, {
            "unique": 52, "sizes": [7, 7, 7, 7, 6, 6, 6, 6], "dealtOnce": 52,
            "cells": [[]] * 4, "foundations": [[]] * 4,
        })


class MovableCardsTest(unittest.TestCase):
    def test_tableau_runs_must_descend_in_alternating_colours(self):
        result = run_freecell("""
            const piles = board({ tableau: [
                [card(2), ...run(9, 6)],
                [card(7, '♠'), card(6, '♣')],
                [card(7), card(5, '♥')],
            ]});
            const size = (col, i) => { const r = getMovableCards(piles, tab(col), i); return r && r.length; };
            return [size(0, 1), size(0, 3), size(0, 4), size(0, 0), size(1, 0), size(2, 0)];
        """)
        self.assertEqual(result, [4, 2, 1, None, None, None])

    def test_cell_cards_move_but_foundation_cards_do_not(self):
        result = run_freecell("""
            const piles = board({ cells: [[card(5)]], foundations: [[card(1)]] });
            return [getMovableCards(piles, cell(0), 0).length, getMovableCards(piles, found(0), 0)];
        """)
        self.assertEqual(result, [1, None])


class PlacementTest(unittest.TestCase):
    def test_columns_accept_the_next_lower_rank_of_the_other_colour(self):
        result = run_freecell("""
            const piles = board({ tableau: [[card(8, '♠')], []] });
            const can = (c, t) => canPlace(piles, [c], t);
            return [can(card(7, '♥'), tab(0)), can(card(7, '♣'), tab(0)),
                    can(card(6, '♥'), tab(0)), can(card(9, '♥'), tab(0)), can(card(4), tab(1))];
        """)
        self.assertEqual(result, [True, False, False, False, True])

    def test_cells_hold_a_single_card(self):
        result = run_freecell("""
            const piles = board({ cells: [[card(5)]] });
            return [canPlace(piles, [card(4)], cell(1)), canPlace(piles, [card(4, '♥')], cell(0)),
                    canPlace(piles, run(4, 3), cell(1))];
        """)
        self.assertEqual(result, [True, False, False])

    def test_foundations_build_up_by_suit_from_the_ace(self):
        result = run_freecell("""
            const piles = board({ foundations: [suitPile('♠', 3)] });
            const can = (c, i) => canPlace(piles, [c], found(i));
            return [can(card(4, '♠'), 0), can(card(4, '♥'), 0), can(card(5, '♠'), 0),
                    can(card(1, '♥'), 1), can(card(2, '♥'), 1)];
        """)
        self.assertEqual(result, [True, False, False, True, False])

    def test_run_length_is_limited_by_free_cells_and_empty_columns(self):
        result = run_freecell("""
            const limit = (used, empty, toEmpty) =>
                maxRunLength(board({ cells: fillCells(used), empty }), toEmpty);
            return [limit(0, 0, false), limit(4, 0, false), limit(2, 1, false), limit(2, 2, false),
                    limit(2, 1, true), limit(4, 2, true)];
        """)
        # The target column cannot serve as temporary space when it is itself empty.
        self.assertEqual(result, [5, 1, 6, 12, 3, 2])

    def test_too_long_a_run_is_rejected(self):
        result = run_freecell("""
            const at = (used) => {
                const piles = board({ cells: fillCells(used), tableau: [[card(9, '♥')], run(8, 6)] });
                return canPlace(piles, piles.tableau[1], tab(0));
            };
            return [at(2), at(3)];
        """)
        self.assertEqual(result, [True, False])


class AutoMoveTest(unittest.TestCase):
    def test_single_card_preference_order(self):
        result = run_freecell("""
            const src = [card(10), card(3, '♥')];
            const target = (opts) => {
                const piles = board({ ...opts, tableau: [src, ...(opts.tableau || [])] });
                return findAutoMoveTarget(piles, tab(0), 1);
            };
            const others = { tableau: [[], [card(4, '♠')]] };
            return [
                target({ ...others, foundations: [[], suitPile('♥', 2)] }),
                target(others),
                target({ tableau: [[]] }),
                target({ tableau: [[]], cells: fillCells(4) }),
                target({ cells: fillCells(4) }),
            ];
        """)
        self.assertEqual(result, [
            {"type": "foundations", "index": 1},
            {"type": "tableau", "index": 2},
            {"type": "cells", "index": 0},
            {"type": "tableau", "index": 1},
            None,
        ])

    def test_cell_cards_never_shuffle_between_cells(self):
        result = run_freecell("""
            const cells = [[card(9)]];
            return [findAutoMoveTarget(board({ cells }), cell(0), 0),
                    findAutoMoveTarget(board({ cells, empty: 1 }), cell(0), 0)];
        """)
        self.assertEqual(result, [None, {"type": "tableau", "index": 0}])

    def test_whole_columns_do_not_move_to_an_empty_column(self):
        result = run_freecell("""
            const piles = board({ tableau: [run(8, 7), []] });
            return findAutoMoveTarget(piles, tab(0), 0);
        """)
        self.assertIsNone(result)


class MoveTest(unittest.TestCase):
    def test_move_cards_keeps_order(self):
        result = run_freecell("""
            const piles = board({ tableau: [[card(2), ...run(8, 6)], [card(9, '♥')]] });
            moveCards(piles, tab(0), 1, tab(1));
            return piles.tableau.slice(0, 2).map(c => c.map(x => x.value));
        """)
        self.assertEqual(result, [[2], [9, 8, 7, 6]])


class AutoCompleteTest(unittest.TestCase):
    def test_only_when_foundation_moves_alone_finish_the_game(self):
        result = run_freecell("""
            const foundations = [suitPile('♠', 13), suitPile('♥', 11), suitPile('♦', 13), suitPile('♣', 13)];
            const rest = (first, extra = {}) => ({
                cells: pad([], 4), foundations, tableau: pad([first], 8), ...extra });
            const ready = rest([card(13, '♥'), card(12, '♥')]);
            const answers = [
                canAutoComplete(ready),
                canAutoComplete(rest([card(12, '♥'), card(13, '♥')])),
                canAutoComplete(rest([card(12, '♥')], { cells: pad([[card(13, '♥')]], 4) })),
            ];
            return { answers, untouched: ready.tableau[0].length === 2 && foundations[1].length === 11 };
        """)
        self.assertEqual(result, {"answers": [True, False, True], "untouched": True})


class LayoutTest(unittest.TestCase):
    def layout(self, *args):
        return run_freecell(f"return computeLayout({', '.join(map(str, args))});")

    def test_portrait_puts_cells_and_foundations_above_the_columns(self):
        lay = self.layout(390, 844, 100, 60, 20)
        self.assertFalse(lay["landscape"])
        self.assertLessEqual(lay["boardWidth"], 370 + 1e-9)
        xs = [t["x"] for t in lay["tableau"]]
        self.assertEqual([p["x"] for p in lay["cells"] + lay["foundations"]], xs)
        self.assertAlmostEqual(xs[-1] + lay["cardW"], lay["boardWidth"])
        self.assertTrue(all(t["y"] > lay["cardH"] for t in lay["tableau"]))

    def test_landscape_phone_moves_them_beside_the_columns(self):
        for width, height in [(844, 390), (667, 375)]:
            with self.subTest(width=width):
                lay = self.layout(width, height, 58, 6, 16)
                available = height - 58 - 6
                self.assertTrue(lay["landscape"])
                self.assertLessEqual(lay["boardWidth"], width - 16 + 1e-9)
                self.assertTrue(all(t["y"] == 0 for t in lay["tableau"]))
                self.assertGreater(lay["cells"][0]["x"], lay["tableau"][7]["x"] + lay["cardW"])
                self.assertAlmostEqual(lay["cells"][3]["x"] + lay["cardW"], lay["boardWidth"])
                self.assertGreater(lay["foundations"][0]["y"], lay["cardH"])
                self.assertLessEqual(lay["foundations"][0]["y"] + lay["cardH"], available)

    def test_long_columns_are_squeezed_to_a_readable_minimum(self):
        result = run_freecell("return [getStackOffset(5, 100, 1000), getStackOffset(11, 100, 300), getStackOffset(19, 100, 200)];")
        self.assertEqual(result, [25, 20, 17])


class NewGameConfirmationTest(unittest.TestCase):
    def request_new_game(self, started, won, answer):
        return run_freecell(f"""
            let prompts = 0, newGames = 0;
            confirm = () => {{ prompts++; return {json.dumps(answer)}; }};
            initGame = () => {{ newGames++; }};
            isGameStarted = {json.dumps(started)};
            isGameWon = {json.dumps(won)};
            requestNewGame();
            return [prompts, newGames];
        """)

    def test_asks_only_while_a_game_is_in_progress(self):
        self.assertEqual(self.request_new_game(False, False, False), [0, 1])
        self.assertEqual(self.request_new_game(True, True, False), [0, 1])
        self.assertEqual(self.request_new_game(True, False, False), [1, 0])
        self.assertEqual(self.request_new_game(True, False, True), [1, 1])


class PageMetadataTest(unittest.TestCase):
    def test_home_screen_metadata(self):
        html = FREECELL_HTML.read_text()
        self.assertIn('<meta name="apple-mobile-web-app-capable" content="yes">', html)
        self.assertIn('<meta name="apple-mobile-web-app-title" content="FreeCell">', html)
        self.assertIn('<link rel="canonical" href="https://zerray.me/freecell.html">', html)
        self.assertIn('<link rel="apple-touch-icon" href="klondike-icon.png">', html)


if __name__ == "__main__":
    unittest.main()
