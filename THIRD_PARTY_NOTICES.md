# Third-Party Notices & Attributions

`made-in-heaven` uses a **hybrid sourcing model**:
- Custom / lightweight curated skills are maintained or redistributed with their original license & upstream path preserved.
- Larger third-party plugins and desktop tools are installed declaratively from their official upstream repositories rather than vendored here.

We gratefully acknowledge every open-source project featured in `made-in-heaven`:

## 1. agy-fast *(Declarative Upstream)*

- **Repository**: https://github.com/INK-Q/agy-fast
- **Author**: inkwhite (`INK-Q`)
- **License**: MIT License
- **Role**: Zero-dependency local MCP plugin providing batched search, atomic multi-file edits, symbol outlines, concurrent checks, and `SessionStart` workspace snapshots to reduce Antigravity latency and token usage.

## 2. visual-explainer *(Declarative Upstream)*

- **Repository**: https://github.com/nicobailon/visual-explainer
- **Author**: nicobailon
- **License**: MIT License
- **Role**: Self-contained HTML visual explanation skill for architecture diagrams, diff/plan reviews, comparison tables, slide decks, and animated explainers.

## 3. antigravity-context-viewer *(Declarative Upstream)*

- **Repository**: https://github.com/elviscjn-cjn/antigravity-context-viewer
- **Author**: elviscjn-cjn and contributors
- **License**: MIT License
- **Role**: Context window meter, model quota ring, token speed/history heatmap, and optional desktop enhancements for the Antigravity desktop client. Includes optional Simplified Chinese UI localization based on [Antigravity-Chinese-Localization](https://github.com/antigravity-cn-community/Antigravity-Chinese-Localization) (MIT License).

## 4. apple-design *(Redistributed with Original MIT License & Source Path)*

- **Repository**: https://github.com/emilkowalski/skills
- **Original Path**: [`skills/apple-design/SKILL.md`](https://github.com/emilkowalski/skills/blob/main/skills/apple-design/SKILL.md)
- **Author**: Emil Kowalski
- **License**: MIT License — full license preserved at [`modules/skills/apple-design/LICENSE`](modules/skills/apple-design/LICENSE) and upstream metadata at [`modules/skills/apple-design/UPSTREAM.md`](modules/skills/apple-design/UPSTREAM.md).
- **Role**: Apple WWDC fluid interface, physical spring motion, translucent materials, accessibility, and optical typography principles translated for the web.

---

## Original / Repository-Maintained Modules

- **`modules/skills/literature-review`**: Maintained directly in this repository under the root MIT License (Python 3.10+ standard library only).
- **`modules/network/agy-net-guardian`** and **`tools/check-no-secrets.py`**: Maintained directly in this repository under the root MIT License (Python standard library only; `deep-profile` optionally uses PyYAML, which is not bundled). The module drives the *user's own* mihomo-based proxy client through its external-controller API and bundles no third-party code.
