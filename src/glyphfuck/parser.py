"""Lexer and parser for the GlyphFuck DSL."""

from __future__ import annotations

import ast as py_ast
import re
from dataclasses import dataclass

from .ast import (
    DrawOp,
    DrawOpType,
    Expectation,
    ExpectType,
    GlyphAnchor,
    GlyphDef,
    Program,
    Transform,
    TransformType,
)


class ParseError(Exception):
    """Syntax error carrying an exact source location."""

    def __init__(self, message: str, line: int, column: int):
        self.line = line
        self.column = column
        super().__init__(f"Parse error at {line}:{column}: {message}")


@dataclass(frozen=True)
class Token:
    type: str
    value: str
    line: int
    column: int


class Lexer:
    # Keywords must appear before IDENT. GLYPH intentionally has a single token:
    # definition vs placement is resolved by the parser using the symbol table.
    TOKEN_SPEC = [
        ("COMMENT", r"\#[^\n]*"),
        ("CANVAS", r"canvas\b"),
        ("FILL", r"fill\b"),
        ("GLYPH", r"glyph\b"),
        ("END", r"end\b"),
        ("POINT", r"point\b"),
        ("LINE", r"line\b"),
        ("BOX", r"box\b"),
        ("TEXT", r"text\b"),
        ("SHIFT", r"shift\b"),
        ("MIRROR_X", r"mirror_x\b"),
        ("MIRROR_Y", r"mirror_y\b"),
        ("ROTATE_90", r"rotate_90\b"),
        ("EXPECT", r"expect\b"),
        ("RENDER", r"render\b"),
        ("WIDTH", r"width\b"),
        ("HEIGHT", r"height\b"),
        ("NO_OVERLAP", r"no_overlap\b"),
        ("GLYPHS_DISTINCT", r"glyphs_distinct\b"),
        ("BOUNDS", r"bounds\b"),
        ("AT", r"at\b"),
        ("ANCHOR", r"anchor\b"),
        ("SPACING", r"spacing\b"),
        ("TOP_LEFT", r"top_left\b"),
        ("CENTER", r"center\b"),
        ("BASELINE_LEFT", r"baseline_left\b"),
        ("STRING", r'"(?:[^"\\]|\\.)*"'),
        ("CHAR", r"'(?:[^'\\]|\\.)'"),
        ("NUMBER", r"-?\d+"),
        ("IDENT", r"[a-zA-Z_][a-zA-Z0-9_]*"),
        ("NEWLINE", r"\r?\n"),
        ("SKIP", r"[ \t]+"),
        ("MISMATCH", r"."),
    ]

    def __init__(self, text: str):
        self.text = text
        self.tokens: list[Token] = []
        self._tokenize()

    def _tokenize(self) -> None:
        line = 1
        column = 1
        regex = "|".join(f"(?P<{name}>{pattern})" for name, pattern in self.TOKEN_SPEC)

        for match in re.finditer(regex, self.text):
            kind = match.lastgroup
            value = match.group()
            assert kind is not None

            if kind == "NEWLINE":
                self.tokens.append(Token(kind, value, line, column))
                line += 1
                column = 1
            elif kind in {"SKIP", "COMMENT"}:
                column += len(value)
            elif kind == "MISMATCH":
                raise ParseError(f"Unexpected character {value!r}", line, column)
            else:
                self.tokens.append(Token(kind, value, line, column))
                column += len(value)

        self.tokens.append(Token("EOF", "", line, column))


class Parser:
    def __init__(self, text: str):
        self.tokens = Lexer(text).tokens
        self.pos = 0
        self.glyphs: dict[str, GlyphDef] = {}

    def current(self) -> Token:
        return self.tokens[self.pos]

    def advance(self) -> Token:
        token = self.current()
        if token.type != "EOF":
            self.pos += 1
        return token

    def expect(self, token_type: str) -> Token:
        token = self.current()
        if token.type != token_type:
            raise ParseError(
                f"Expected {token_type}, got {token.type} ({token.value!r})",
                token.line,
                token.column,
            )
        return self.advance()

    def _skip_newlines(self) -> None:
        while self.current().type == "NEWLINE":
            self.advance()

    @staticmethod
    def _decode_literal(token: Token) -> str:
        try:
            value = py_ast.literal_eval(token.value)
        except (SyntaxError, ValueError) as exc:
            raise ParseError("Invalid quoted literal", token.line, token.column) from exc
        if not isinstance(value, str):
            raise ParseError("Expected a string literal", token.line, token.column)
        return value

    def _draw_char(self, default: str = "#") -> str:
        token = self.current()
        if token.type in {"STRING", "CHAR"}:
            self.advance()
            char = self._decode_literal(token)
        elif token.type == "IDENT":
            char = self.advance().value
        else:
            return default
        if len(char) != 1 or not char.isprintable():
            raise ParseError(
                "draw character must be exactly one printable character",
                token.line,
                token.column,
            )
        return char

    def _anchor(self) -> GlyphAnchor:
        token = self.current()
        mapping = {
            "TOP_LEFT": GlyphAnchor.TOP_LEFT,
            "CENTER": GlyphAnchor.CENTER,
            "BASELINE_LEFT": GlyphAnchor.BASELINE_LEFT,
        }
        anchor = mapping.get(token.type)
        if anchor is None:
            raise ParseError(f"Invalid anchor {token.value!r}", token.line, token.column)
        self.advance()
        return anchor

    def parse(self) -> Program:
        canvas_width = 80
        canvas_height = 24
        fill_char = " "
        ops: list[DrawOp] = []
        transforms: list[Transform] = []
        expectations: list[Expectation] = []

        while self.current().type != "EOF":
            self._skip_newlines()
            token = self.current()
            if token.type == "EOF":
                break

            if token.type == "CANVAS":
                canvas_width, canvas_height, fill_char = self._parse_canvas()
            elif token.type == "GLYPH":
                # The historical syntax uses the same leading keyword for both:
                #   glyph A 3 5 ... end   (definition)
                #   glyph A 10 2          (placement)
                # A glyph name becomes placeable only after its definition. This
                # keeps existing files compatible and makes the ambiguity explicit.
                name_token = self.tokens[self.pos + 1] if self.pos + 1 < len(self.tokens) else token
                if name_token.type == "IDENT" and name_token.value in self.glyphs:
                    ops.append(self._parse_glyph_placement())
                else:
                    glyph = self._parse_glyph_definition()
                    if glyph.name in self.glyphs:
                        raise ParseError(
                            f"Glyph {glyph.name!r} is already defined",
                            token.line,
                            token.column,
                        )
                    self.glyphs[glyph.name] = glyph
            elif token.type in {"POINT", "LINE", "BOX", "FILL", "TEXT"}:
                ops.append(self._parse_draw_op())
            elif token.type in {"SHIFT", "MIRROR_X", "MIRROR_Y", "ROTATE_90"}:
                transforms.append(self._parse_transform())
            elif token.type == "EXPECT":
                expectations.append(self._parse_expect())
            elif token.type == "RENDER":
                self.advance()  # render is an explicit end-of-source marker/no-op in the AST
            else:
                raise ParseError(
                    f"Unexpected token {token.type} ({token.value!r})",
                    token.line,
                    token.column,
                )

        if canvas_width <= 0 or canvas_height <= 0:
            raise ParseError("canvas width and height must be positive", 1, 1)

        return Program(
            canvas_width=canvas_width,
            canvas_height=canvas_height,
            fill_char=fill_char,
            glyphs=dict(self.glyphs),
            ops=tuple(ops),
            transforms=tuple(transforms),
            expectations=tuple(expectations),
        )

    def _parse_canvas(self) -> tuple[int, int, str]:
        token = self.expect("CANVAS")
        width = int(self.expect("NUMBER").value)
        height = int(self.expect("NUMBER").value)
        if width <= 0 or height <= 0:
            raise ParseError("canvas width and height must be positive", token.line, token.column)

        fill_char = " "
        if self.current().type == "FILL":
            self.advance()
            fill_token = self.expect("STRING")
            fill_char = self._decode_literal(fill_token)
            if len(fill_char) != 1 or not fill_char.isprintable():
                raise ParseError(
                    "canvas fill must be exactly one printable character",
                    fill_token.line,
                    fill_token.column,
                )
        return width, height, fill_char

    def _parse_glyph_definition(self) -> GlyphDef:
        start = self.expect("GLYPH")
        name = self.expect("IDENT").value
        width = int(self.expect("NUMBER").value)
        height = int(self.expect("NUMBER").value)
        if width <= 0 or height <= 0:
            raise ParseError("glyph width and height must be positive", start.line, start.column)

        anchor = GlyphAnchor.TOP_LEFT
        if self.current().type == "ANCHOR":
            self.advance()
            anchor = self._anchor()

        # A definition is block-structured. Preserve newlines so an accidental
        # placement cannot silently consume the rest of the source.
        if self.current().type not in {"NEWLINE", "EOF"}:
            token = self.current()
            raise ParseError("Expected end of glyph header line", token.line, token.column)
        self._skip_newlines()

        ops: list[DrawOp] = []
        while self.current().type not in {"END", "EOF"}:
            if self.current().type in {"POINT", "LINE", "BOX", "FILL"}:
                ops.append(self._parse_draw_op())
                if self.current().type not in {"NEWLINE", "END", "EOF"}:
                    token = self.current()
                    raise ParseError("Expected end of glyph operation line", token.line, token.column)
                self._skip_newlines()
            else:
                token = self.current()
                raise ParseError(
                    f"Unexpected token inside glyph {name!r}: {token.type} ({token.value!r})",
                    token.line,
                    token.column,
                )

        if self.current().type == "EOF":
            token = self.current()
            raise ParseError(f"Unterminated glyph {name!r}; expected 'end'", token.line, token.column)
        self.expect("END")
        return GlyphDef(name=name, width=width, height=height, ops=tuple(ops), anchor=anchor)

    def _parse_glyph_placement(self) -> DrawOp:
        self.expect("GLYPH")
        name_token = self.expect("IDENT")
        name = name_token.value
        if name not in self.glyphs:
            raise ParseError(
                f"Glyph {name!r} must be defined before it can be placed",
                name_token.line,
                name_token.column,
            )
        x = int(self.expect("NUMBER").value)
        y = int(self.expect("NUMBER").value)
        anchor = self.glyphs[name].anchor
        if self.current().type == "ANCHOR":
            self.advance()
            anchor = self._anchor()
        return DrawOp(DrawOpType.GLYPH, x, y, glyph_name=name, anchor=anchor)

    def _parse_draw_op(self) -> DrawOp:
        token = self.current()
        if token.type == "POINT":
            self.advance()
            x = int(self.expect("NUMBER").value)
            y = int(self.expect("NUMBER").value)
            return DrawOp(DrawOpType.POINT, x, y, char=self._draw_char())

        if token.type == "LINE":
            self.advance()
            x1 = int(self.expect("NUMBER").value)
            y1 = int(self.expect("NUMBER").value)
            x2 = int(self.expect("NUMBER").value)
            y2 = int(self.expect("NUMBER").value)
            return DrawOp(DrawOpType.LINE, x1, y1, char=self._draw_char(), x2=x2, y2=y2)

        if token.type in {"BOX", "FILL"}:
            self.advance()
            x = int(self.expect("NUMBER").value)
            y = int(self.expect("NUMBER").value)
            width = int(self.expect("NUMBER").value)
            height = int(self.expect("NUMBER").value)
            if width <= 0 or height <= 0:
                raise ParseError("box/fill width and height must be positive", token.line, token.column)
            op_type = DrawOpType.BOX if token.type == "BOX" else DrawOpType.FILL
            return DrawOp(op_type, x, y, char=self._draw_char(), width=width, height=height)

        if token.type == "TEXT":
            self.advance()
            text_token = self.expect("STRING")
            text = self._decode_literal(text_token)
            if self.current().type == "AT":
                self.advance()
            x = int(self.expect("NUMBER").value)
            y = int(self.expect("NUMBER").value)
            anchor = GlyphAnchor.TOP_LEFT
            spacing = 1
            # Allow anchor/spacing in either order.
            seen: set[str] = set()
            while self.current().type in {"ANCHOR", "SPACING"}:
                if self.current().type == "ANCHOR":
                    if "anchor" in seen:
                        t = self.current()
                        raise ParseError("anchor specified more than once", t.line, t.column)
                    seen.add("anchor")
                    self.advance()
                    anchor = self._anchor()
                else:
                    if "spacing" in seen:
                        t = self.current()
                        raise ParseError("spacing specified more than once", t.line, t.column)
                    seen.add("spacing")
                    self.advance()
                    spacing_token = self.expect("NUMBER")
                    spacing = int(spacing_token.value)
                    if spacing < 0:
                        raise ParseError("spacing must be >= 0", spacing_token.line, spacing_token.column)
            return DrawOp(DrawOpType.TEXT, x, y, text=text, anchor=anchor, spacing=spacing)

        raise ParseError(f"Unknown draw operation {token.type}", token.line, token.column)

    def _parse_transform(self) -> Transform:
        token = self.current()
        if token.type == "SHIFT":
            self.advance()
            x = int(self.expect("NUMBER").value)
            y = int(self.expect("NUMBER").value)
            return Transform(TransformType.SHIFT, x=x, y=y)

        if token.type in {"MIRROR_X", "MIRROR_Y"}:
            self.advance()
            axis = None
            if self.current().type == "NUMBER":
                axis = int(self.advance().value)
            transform_type = (
                TransformType.MIRROR_X if token.type == "MIRROR_X" else TransformType.MIRROR_Y
            )
            return Transform(transform_type, axis=axis)

        if token.type == "ROTATE_90":
            self.advance()
            return Transform(TransformType.ROTATE_90)

        raise ParseError(f"Unknown transform {token.type}", token.line, token.column)

    def _parse_expect(self) -> Expectation:
        self.expect("EXPECT")
        token = self.current()
        if token.type == "WIDTH":
            self.advance()
            width = int(self.expect("NUMBER").value)
            return Expectation(ExpectType.WIDTH, expected_width=width)
        if token.type == "HEIGHT":
            self.advance()
            height = int(self.expect("NUMBER").value)
            return Expectation(ExpectType.HEIGHT, expected_height=height)
        if token.type == "TEXT":
            self.advance()
            text_token = self.expect("STRING")
            return Expectation(ExpectType.TEXT, value=self._decode_literal(text_token))
        if token.type == "NO_OVERLAP":
            self.advance()
            return Expectation(ExpectType.NO_OVERLAP)
        if token.type == "GLYPHS_DISTINCT":
            self.advance()
            names: list[str] = []
            while self.current().type == "IDENT":
                names.append(self.advance().value)
            if len(names) < 2:
                raise ParseError(
                    "glyphs_distinct requires at least two glyph names",
                    token.line,
                    token.column,
                )
            return Expectation(ExpectType.GLYPHS_DISTINCT, glyph_names=tuple(names))
        if token.type == "BOUNDS":
            self.advance()
            return Expectation(ExpectType.BOUNDS)
        raise ParseError(f"Unknown expectation {token.type}", token.line, token.column)


def parse(text: str) -> Program:
    """Parse GlyphFuck source into an immutable program AST."""
    return Parser(text).parse()
