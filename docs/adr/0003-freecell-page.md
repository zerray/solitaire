# 0003 — FreeCell page

## Status

Accepted. Extends 0001 and 0002 to a third game.

## Decision

- FreeCell lives in its own self-contained `freecell.html`, following 0001. All three games link to each other from their drawer footers.
- Every card is face up, so the page has no card backs and its drawer only offers the table colour, shared through `ss_table`. The best time is stored in `freecellBestTime`.
- A run moves in one gesture, limited to `(free cells + 1) × 2^(empty columns)` cards; an empty target column is not counted.
- Tapping a card moves it to the first legal target: foundation, occupied column, free cell, empty column. Those are all the possible targets, so there is no tap-to-select mode as in the other games.
- Cards go to the foundations automatically only when that alone finishes the game.
