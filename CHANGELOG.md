# Changelog

## 0.1.1

Correctness/cleanup release.

- Fixed the `glyph` definition/placement parser collision that made placement lines open new definitions.
- Preserved newline tokens so block boundaries are explicit and unterminated glyphs fail locally.
- Added signed integer support (notably for negative shifts/coordinates).
- Implemented real rectangle `fill` semantics instead of aliasing it to a box outline.
- Fixed glyph pixel statistics and anchor arithmetic.
- Added vertical behavior for centered glyph text and corrected baseline placement.
- Preserved contiguous fallback text while retaining spacing between defined glyphs.
- Made spaces in text transparent instead of destructive.
- Implemented numeric mirror axes and a documented clockwise `rotate_90`.
- Made output an exact rectangle with stable trailing fill characters.
- Implemented meaningful `expect text`, `glyphs_distinct`, `no_overlap`, and `bounds` behavior.
- Converted clipping into warnings unless `expect bounds` makes it a hard contract.
- Fixed the architecture diagram example so labels and connectors render coherently.
- Removed accumulated debug/fix artifacts and generated caches from the release archive.
- Expanded the regression suite to 37 tests.
