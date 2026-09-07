# GlyphFuck 0.1.1 repair report

## Baseline

The supplied archive was executable but not release-clean. The original regression suite reported **4 failures / 18 tests**. The failures exposed a parser ambiguity around `glyph` plus two example assertions that treated geometric glyph composition as literal raster text.

Additional code inspection found duplicated imports, an unreachable duplicate `GLYPH_KW` token, `fill` being parsed as `BOX`, placeholder validation functions, incomplete renderer statistics, numeric mirror axes parsed but ignored, unsigned-only coordinates, and accumulated one-off debug/fix scripts and caches.

## Corrected

- Rebuilt the lexer/parser boundary while preserving the historical DSL syntax.
- Preserved newline tokens and localized unterminated-glyph errors.
- Resolved `glyph` definition vs placement using the defined-glyph symbol table.
- Added signed integers.
- Added real `FILL` AST/render semantics.
- Enforced one printable draw/fill character.
- Fixed center/baseline anchor arithmetic.
- Fixed defined-glyph spacing while keeping fallback labels contiguous.
- Made literal spaces transparent in text rendering.
- Implemented numeric mirror axes and documented clockwise rotation.
- Preserved exact rectangular output width.
- Implemented structural `expect text`, `glyphs_distinct`, `no_overlap`, and `bounds` checks.
- Converted implicit clipping to warnings; `expect bounds` makes it an error.
- Fixed renderer pixel statistics.
- Repaired the architecture diagram example.
- Added `GRAMMAR.md` and `CHANGELOG.md`.
- Removed generated caches and temporary `debug_*` / `fix_parser*` scripts from the release archive.

## Verification

Final source regression suite:

```text
37 passed
```

Bytecode compilation:

```text
python -m compileall -q src tests
PASS
```

Packaging:

```text
python -m pip wheel . --no-deps --no-build-isolation
Successfully built glyphfuck-0.1.1-py3-none-any.whl
```

The wheel was installed into an isolated target directory and the installed package reported:

```text
glyphfuck 0.1.1
```

Both bundled examples were checked through that installed package:

```text
examples/openisy.gf  -> PASS, 0 warnings
examples/diagram.gf  -> PASS, 0 warnings
```

## Not claimed

- OCR/readability or aesthetic quality is not evaluated.
- A fully canonical AST-rewriting formatter is not implemented; `fmt` is deliberately conservative.
- `ruff` was listed as a dev dependency in the supplied project but was not installed in the execution environment, so a Ruff run is **NOT_DEMONSTRATED** here. Runtime compilation, regression tests, wheel construction, installation, and CLI execution are demonstrated independently.
