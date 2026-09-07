"""AST nodes for the GlyphFuck DSL."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class GlyphAnchor(Enum):
    TOP_LEFT = "top_left"
    CENTER = "center"
    BASELINE_LEFT = "baseline_left"


class DrawOpType(Enum):
    POINT = "point"
    LINE = "line"
    BOX = "box"
    FILL = "fill"
    GLYPH = "glyph"
    TEXT = "text"


@dataclass(frozen=True)
class DrawOp:
    op_type: DrawOpType
    x: int
    y: int
    char: str = "#"
    width: int = 0
    height: int = 0
    x2: int = 0
    y2: int = 0
    glyph_name: str = ""
    text: str = ""
    anchor: GlyphAnchor = GlyphAnchor.TOP_LEFT
    spacing: int = 1


class TransformType(Enum):
    SHIFT = "shift"
    MIRROR_X = "mirror_x"
    MIRROR_Y = "mirror_y"
    ROTATE_90 = "rotate_90"


@dataclass(frozen=True)
class Transform:
    transform_type: TransformType
    x: int = 0
    y: int = 0
    axis: Optional[int] = None


@dataclass(frozen=True)
class GlyphDef:
    name: str
    width: int
    height: int
    ops: tuple[DrawOp, ...] = ()
    anchor: GlyphAnchor = GlyphAnchor.TOP_LEFT


class ExpectType(Enum):
    WIDTH = "width"
    HEIGHT = "height"
    TEXT = "text"
    NO_OVERLAP = "no_overlap"
    GLYPHS_DISTINCT = "glyphs_distinct"
    BOUNDS = "bounds"


@dataclass(frozen=True)
class Expectation:
    expect_type: ExpectType
    value: str = ""
    expected_width: int = 0
    expected_height: int = 0
    glyph_names: tuple[str, ...] = ()


@dataclass(frozen=True)
class Program:
    canvas_width: int = 80
    canvas_height: int = 24
    fill_char: str = " "
    glyphs: dict[str, GlyphDef] = field(default_factory=dict)
    ops: tuple[DrawOp, ...] = ()
    transforms: tuple[Transform, ...] = ()
    expectations: tuple[Expectation, ...] = ()


@dataclass(frozen=True)
class Canvas:
    width: int
    height: int
    grid: list[list[str]]
    fill_char: str = " "

    @classmethod
    def create(cls, width: int, height: int, fill: str = " ") -> "Canvas":
        if width <= 0 or height <= 0:
            raise ValueError("canvas width and height must be positive")
        if len(fill) != 1 or not fill.isprintable():
            raise ValueError("canvas fill must be exactly one printable character")
        grid = [[fill for _ in range(width)] for _ in range(height)]
        return cls(width, height, grid, fill)

    def in_bounds(self, x: int, y: int) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height

    def set(self, x: int, y: int, char: str) -> bool:
        if len(char) != 1 or not char.isprintable():
            raise ValueError("draw character must be exactly one printable character")
        if self.in_bounds(x, y):
            self.grid[y][x] = char
            return True
        return False

    def get(self, x: int, y: int) -> Optional[str]:
        if self.in_bounds(x, y):
            return self.grid[y][x]
        return None

    def to_string(self) -> str:
        """Return an exact rectangular rendering, preserving every canvas column."""
        return "\n".join("".join(row) for row in self.grid)
