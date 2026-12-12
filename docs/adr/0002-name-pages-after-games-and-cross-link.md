# 0002 — Name game pages after their game and cross-link them

## Status

Accepted. Supersedes the linking consequence of 0001.

## Context

The repo has two games. Klondike lived in `index.html`, but its canonical URL was already `https://zerray.me/klondike.html`. Only Spider linked to Klondike, so players opening Klondike had no way to find Spider.

## Decision

- Klondike is renamed from `index.html` to `klondike.html`, matching its canonical URL. Each game page is named after its game.
- `manifest.webmanifest` stays Klondike's manifest, with `start_url` set to `./klondike.html`.
- Each game links to the other from its drawer footer.

## Consequences

- The repo has no `index.html`. Opening the site root, such as the GitHub Pages URL, no longer serves a game.
- Old links to `index.html` stop working.
