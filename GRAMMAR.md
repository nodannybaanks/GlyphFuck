# GlyphFuck grammar and semantics (0.1.1)

This document describes the parser contract implemented by the package. It is intentionally small and operational rather than a claim of a formal language proof.

## Lexical rules

- Identifiers: `[A-Za-z_][A-Za-z0-9_]*`
- Integers: signed decimal integers (`-12`, `0`, `42`)
- Text: double-quoted Python-style string literals
- Draw characters: one printable character, quoted or a one-character identifier
- `#` starts a comment outside a quoted literal
- Newlines delimit glyph headers and glyph-body operations

## Program

```ebnf
program      = { statement | newline } EOF ;
statement    = canvas | glyph_definition | glyph_placement | draw
             | transform | expectation | "render" ;

canvas       = "canvas" integer integer [ "fill" string ] ;

glyph_definition
             = "glyph" identifier positive_integer positive_integer [ anchor ] newline
               { glyph_draw newline }
               "end" ;

glyph_placement
             = "glyph" defined_identifier integer integer [ anchor ] ;

glyph_draw   = point | line | box | fill ;
draw         = point | line | box | fill | text ;

point        = "point" integer integer [ draw_char ] ;
line         = "line" integer integer integer integer [ draw_char ] ;
box          = "box" integer integer positive_integer positive_integer [ draw_char ] ;
fill         = "fill" integer integer positive_integer positive_integer draw_char ;

text         = "text" string [ "at" ] integer integer
               { anchor | spacing } ;
anchor       = "anchor" ( "top_left" | "center" | "baseline_left" ) ;
spacing      = "spacing" nonnegative_integer ;

transform    = "shift" integer integer
             | "mirror_x" [ integer ]
             | "mirror_y" [ integer ]
             | "rotate_90" ;

expectation  = "expect" "width" integer
             | "expect" "height" integer
             | "expect" "text" string
             | "expect" "no_overlap"
             | "expect" "glyphs_distinct" identifier identifier { identifier }
             | "expect" "bounds" ;
```

## Determinism

Given the same source text and GlyphFuck version, parsing and rendering are deterministic. The renderer clips writes outside the canvas. The final text representation is rectangular: every row preserves exactly the canvas width, including trailing fill characters.

## Fill

`box` draws only the perimeter. `fill` writes every cell in the specified rectangle. This distinction is represented explicitly in the AST (`DrawOpType.BOX` vs `DrawOpType.FILL`).

## Text

If a character has a matching glyph definition, that geometry is rendered. Otherwise the literal character is written directly. Literal spaces are transparent advances; they do not erase existing geometry.

`spacing N` is inserted after defined geometric glyphs, matching the historical behavior of the project. Fallback literal text remains contiguous.

## Transforms

Transforms apply in source order after all draw operations.

- `shift dx dy`: translates the raster, clipping at canvas edges.
- `mirror_x`: reflects around the canvas vertical centerline.
- `mirror_x n`: reflects x around coordinate `n` (`x' = 2n - x`).
- `mirror_y`: reflects around the canvas horizontal centerline.
- `mirror_y n`: reflects y around coordinate `n` (`y' = 2n - y`).
- `rotate_90`: rotates clockwise and swaps canvas width/height.

## Validation boundary

Validation is structural. It does not perform OCR or aesthetic judgment.

`expect text` refers to a logical text-placement operation, which is necessary because custom glyph geometry does not contain its glyph names as literal raster text.
