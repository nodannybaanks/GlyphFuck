# GlyphFuck

**Deterministic ASCII geometry DSL — explicit intent, reproducible rendering, structural checks.**

GlyphFuck exists for cases where a model or human can describe what an ASCII artifact should contain but direct character-by-character generation is too fragile. The DSL makes geometry explicit; the renderer does not guess.

```text
intent
  ↓
GlyphFuck source
  ↓
parser / AST
  ↓
deterministic renderer
  ↓
exact rectangular text canvas
  ↓
structural validation
```

## Quickstart

```bash
python -m pip install -e ".[dev]"
glyphfuck render examples/openisy.gf
glyphfuck check examples/openisy.gf
```

You can also invoke the package directly:

```bash
python -m glyphfuck render examples/diagram.gf
```

## Small example

```glyphfuck
canvas 16 5 fill " "

glyph I 3 5
  line 0 0 2 0 "#"
  line 1 0 1 4 "#"
  line 0 4 2 4 "#"
end

text "III" at 0 0 spacing 1
expect text "III"
render
```

`expect text` is a **logical composition check**: it verifies that the program contains the requested text placement. It does not search the raster for the literal source string, because defined glyphs render as geometry rather than as their names.

## Core syntax

```text
canvas WIDTH HEIGHT [fill "c"]

glyph NAME WIDTH HEIGHT [anchor top_left|center|baseline_left]
  point X Y ["c"]
  line X1 Y1 X2 Y2 ["c"]
  box X Y WIDTH HEIGHT ["c"]
  fill X Y WIDTH HEIGHT "c"
end

# After NAME has been defined, the historical placement syntax is:
glyph NAME X Y [anchor top_left|center|baseline_left]

point X Y ["c"]
line X1 Y1 X2 Y2 ["c"]
box X Y WIDTH HEIGHT ["c"]
fill X Y WIDTH HEIGHT "c"
text "STRING" [at] X Y [anchor ...] [spacing N]

shift DX DY
mirror_x [AXIS]
mirror_y [AXIS]
rotate_90

expect width N
expect height N
expect text "STRING"
expect no_overlap
expect glyphs_distinct A B [C ...]
expect bounds

render
```

Coordinates and shift values may be negative; drawing is clipped unless `expect bounds` makes clipping a failing contract. Draw/fill characters must be exactly one printable Unicode character.

### Historical `glyph` ambiguity

GlyphFuck 0.1 used the same word for definitions and placements. Version 0.1.1 preserves that syntax without silently guessing:

- the first `glyph A ...` defines `A` and must end with `end`;
- after `A` exists, `glyph A X Y` places it;
- forward placement and glyph redefinition are intentionally rejected.

This keeps old files working while preventing the parser from consuming the remainder of a file while searching for a missing `end`.

## Anchors

- `top_left`: `(x, y)` is the top-left of the object.
- `center`: `(x, y)` is the center of the object's raster footprint.
- `baseline_left`: `x` is the left edge and `y` is the bottom row/baseline.

For plain fallback text, characters are contiguous. `spacing N` is applied between defined geometric glyphs.

## Expectations

`expect width N` and `expect height N` check the final rendered canvas dimensions (therefore transforms such as `rotate_90` matter).

`expect text "..."` checks the logical `text` operation, not a literal substring in a geometric raster.

`expect glyphs_distinct ...` rasterizes the named glyph definitions and fails when two have identical geometry and dimensions.

`expect no_overlap` checks collisions between semantic `text`/`glyph` placements. Primitive geometry such as arrows touching box borders is deliberately excluded; those contacts are often intentional.

`expect bounds` upgrades any source-space clipping risk to an error. Without the contract, clipping remains deterministic and is reported as a warning by `check`.

## CLI

```bash
glyphfuck render FILE.gf
glyphfuck render FILE.gf -o output.txt
glyphfuck check FILE.gf
glyphfuck ast FILE.gf
glyphfuck glyphs FILE.gf
glyphfuck fmt FILE.gf
glyphfuck fmt FILE.gf --write
glyphfuck --version
```

`fmt` is conservative in 0.1.1: it validates the source, normalizes line endings, and removes trailing whitespace. It does not rewrite AST structure.

## Included examples

### OPENISY

`examples/openisy.gf` defines geometric glyphs for `OPENISY`, composes them, and validates size, logical text, non-overlap, and distinct `I/S/Y` geometry.

```bash
glyphfuck render examples/openisy.gf
glyphfuck check examples/openisy.gf
```

### Architecture diagram

`examples/diagram.gf` demonstrates boxes, labels, connectors, anchors, and bounds validation.

```bash
glyphfuck render examples/diagram.gf
glyphfuck check examples/diagram.gf
```

## Development

```bash
python -m pip install -e ".[dev]"
pytest -q
```

The 0.1.1 package ships with a regression suite covering parser ambiguity, fill semantics, glyph rendering, anchors, transforms, clipping, logical text expectations, distinctness, overlap, examples, and deterministic output.

## Design boundary

GlyphFuck does **not** claim to judge whether ASCII art is aesthetically good or semantically recognizable to a human. It provides deterministic geometry and explicit structural contracts that a human, model, snapshot test, OCR system, or other evaluator can inspect.

## License

MIT
