# 0001 — Spider Solitaire as a standalone single-file page

## Status

Accepted. The linking consequence is superseded by 0002.

## Context

The project is a single-file Klondike game (`index.html`) with no build step. A Spider Solitaire variant was added. It shares the table look, drawer, themes, timer and undo, but has different rules, a 104-card deck, ten columns and a different layout.

## Decision

- Spider lives in its own self-contained `spider.html`. It copies the shared UI code instead of pulling it out into shared JS or CSS files.
- Both pages use the same theme `localStorage` keys (`ss_table`, `ss_card`, `ss_pattern`), so a theme picked in one game carries over to the other. Spider-only state uses its own keys: `spider_suits`, and `spiderBestTime-<suits>` for the best time per difficulty.
- Dealing from the stock is blocked while any column is empty (classic rule).
- Spider's rule and layout logic lives in pure top-level functions declared before the `// Boot` marker. Tests run that part of the script in Node (`tests/test_spider.py`).

## Consequences

- Each game can still be downloaded and played offline as a single file.
- A fix to the shared UI (drawer, themes, timer) has to be made in both files.
- `index.html` does not link to `spider.html`. `spider.html` links back to Klondike from its drawer footer.
