"""Deterministic renderer for GlyphFuck programs."""

from __future__ import annotations

from dataclasses import dataclass

from .ast import Canvas, DrawOp, DrawOpType, GlyphAnchor, GlyphDef, Program, TransformType


@dataclass(frozen=True)
class RenderResult:
    ascii: str
    canvas: Canvas
    stats: dict[str, int]


def _draw_line(canvas: Canvas, x1: int, y1: int, x2: int, y2: int, char: str) -> int:
    """Draw a Bresenham line and return the number of in-bounds writes."""
    dx = abs(x2 - x1)
    dy = abs(y2 - y1)
    sx = 1 if x1 < x2 else -1
    sy = 1 if y1 < y2 else -1
    err = dx - dy
    count = 0
    x, y = x1, y1

    while True:
        if canvas.set(x, y, char):
            count += 1
        if x == x2 and y == y2:
            break
        e2 = 2 * err
        if e2 > -dy:
            err -= dy
            x += sx
        if e2 < dx:
            err += dx
            y += sy
    return count


def _draw_box(canvas: Canvas, x: int, y: int, width: int, height: int, char: str) -> int:
    """Draw a rectangular outline without double-writing its corners."""
    count = 0
    coords: set[tuple[int, int]] = set()
    for px in range(x, x + width):
        coords.add((px, y))
        coords.add((px, y + height - 1))
    for py in range(y, y + height):
        coords.add((x, py))
        coords.add((x + width - 1, py))
    for px, py in coords:
        if canvas.set(px, py, char):
            count += 1
    return count


def _draw_fill(canvas: Canvas, x: int, y: int, width: int, height: int, char: str) -> int:
    """Fill a rectangle and return the number of in-bounds writes."""
    count = 0
    for py in range(y, y + height):
        for px in range(x, x + width):
            if canvas.set(px, py, char):
                count += 1
    return count


def _anchor_offset(glyph: GlyphDef, anchor: GlyphAnchor) -> tuple[int, int]:
    if anchor == GlyphAnchor.CENTER:
        return -(glyph.width // 2), -(glyph.height // 2)
    if anchor == GlyphAnchor.BASELINE_LEFT:
        return 0, -(glyph.height - 1)
    return 0, 0


def _render_glyph_at(
    canvas: Canvas,
    glyph: GlyphDef,
    x: int,
    y: int,
    anchor: GlyphAnchor,
    fg_char: str = "#",
) -> int:
    """Render a glyph at ``(x, y)`` and return in-bounds pixel writes."""
    count = 0
    ox, oy = _anchor_offset(glyph, anchor)

    for op in glyph.ops:
        op_x = x + ox + op.x
        op_y = y + oy + op.y
        op_char = fg_char if op.char == "#" else op.char

        if op.op_type == DrawOpType.POINT:
            count += int(canvas.set(op_x, op_y, op_char))
        elif op.op_type == DrawOpType.LINE:
            count += _draw_line(
                canvas,
                op_x,
                op_y,
                x + ox + op.x2,
                y + oy + op.y2,
                op_char,
            )
        elif op.op_type == DrawOpType.BOX:
            count += _draw_box(canvas, op_x, op_y, op.width, op.height, op_char)
        elif op.op_type == DrawOpType.FILL:
            count += _draw_fill(canvas, op_x, op_y, op.width, op.height, op_char)
    return count


def _text_item_width(ch: str, glyphs: dict[str, GlyphDef]) -> int:
    glyph = glyphs.get(ch)
    return glyph.width if glyph is not None else 1


def _text_width(text: str, glyphs: dict[str, GlyphDef], spacing: int) -> int:
    """Return the horizontal footprint used by text rendering.

    Historical GlyphFuck semantics apply ``spacing`` to defined geometric glyphs,
    while fallback literal characters remain contiguous. This keeps ordinary
    labels readable and preserves explicit spacing for composed glyph alphabets.
    """
    if not text:
        return 0
    width = 0
    for index, ch in enumerate(text):
        width += _text_item_width(ch, glyphs)
        if index != len(text) - 1 and ch in glyphs:
            width += spacing
    return width




def _text_height(text: str, glyphs: dict[str, GlyphDef]) -> int:
    if not text:
        return 0
    return max((glyphs[ch].height if ch in glyphs else 1) for ch in text)


def _render_text(
    canvas: Canvas,
    text: str,
    x: int,
    y: int,
    glyphs: dict[str, GlyphDef],
    anchor: GlyphAnchor,
    spacing: int = 1,
    fg_char: str = "#",
) -> tuple[int, int]:
    """Render text and return ``(pixel_writes, characters_rendered)``."""
    if not text:
        return 0, 0

    if anchor == GlyphAnchor.CENTER:
        current_x = x - (_text_width(text, glyphs, spacing) // 2)
        current_y = y - (_text_height(text, glyphs) // 2)
    elif anchor == GlyphAnchor.BASELINE_LEFT:
        current_x = x
        current_y = y
    else:
        current_x = x
        current_y = y

    writes = 0
    rendered = 0
    for index, ch in enumerate(text):
        glyph = glyphs.get(ch)
        if ch == " ":
            advance = 1
        elif glyph is None:
            writes += int(canvas.set(current_x, current_y, ch))
            advance = 1
        else:
            glyph_anchor = (
                GlyphAnchor.BASELINE_LEFT
                if anchor == GlyphAnchor.BASELINE_LEFT
                else GlyphAnchor.TOP_LEFT
            )
            glyph_y = current_y
            writes += _render_glyph_at(canvas, glyph, current_x, glyph_y, glyph_anchor, fg_char)
            advance = glyph.width
        rendered += 1
        current_x += advance
        if index != len(text) - 1 and ch in glyphs:
            current_x += spacing
    return writes, rendered


def _apply_transforms(canvas: Canvas, transforms: tuple) -> Canvas:
    for transform in transforms:
        if transform.transform_type == TransformType.SHIFT:
            new_canvas = Canvas.create(canvas.width, canvas.height, canvas.fill_char)
            for y in range(canvas.height):
                for x in range(canvas.width):
                    nx = x + transform.x
                    ny = y + transform.y
                    if new_canvas.in_bounds(nx, ny):
                        new_canvas.set(nx, ny, canvas.grid[y][x])
            canvas = new_canvas

        elif transform.transform_type == TransformType.MIRROR_X:
            new_canvas = Canvas.create(canvas.width, canvas.height, canvas.fill_char)
            axis = transform.axis
            for y in range(canvas.height):
                for x in range(canvas.width):
                    nx = (canvas.width - 1 - x) if axis is None else (2 * axis - x)
                    if new_canvas.in_bounds(nx, y):
                        new_canvas.set(nx, y, canvas.grid[y][x])
            canvas = new_canvas

        elif transform.transform_type == TransformType.MIRROR_Y:
            new_canvas = Canvas.create(canvas.width, canvas.height, canvas.fill_char)
            axis = transform.axis
            for y in range(canvas.height):
                for x in range(canvas.width):
                    ny = (canvas.height - 1 - y) if axis is None else (2 * axis - y)
                    if new_canvas.in_bounds(x, ny):
                        new_canvas.set(x, ny, canvas.grid[y][x])
            canvas = new_canvas

        elif transform.transform_type == TransformType.ROTATE_90:
            # Clockwise rotation. Canvas dimensions swap.
            new_canvas = Canvas.create(canvas.height, canvas.width, canvas.fill_char)
            for y in range(canvas.height):
                for x in range(canvas.width):
                    nx = canvas.height - 1 - y
                    ny = x
                    new_canvas.set(nx, ny, canvas.grid[y][x])
            canvas = new_canvas
    return canvas


def render(program: Program) -> RenderResult:
    """Render a GlyphFuck program to an exact rectangular ASCII canvas."""
    canvas = Canvas.create(program.canvas_width, program.canvas_height, program.fill_char)
    stats = {"pixels_drawn": 0, "glyphs_rendered": 0, "transforms_applied": 0}

    for op in program.ops:
        if op.op_type == DrawOpType.POINT:
            stats["pixels_drawn"] += int(canvas.set(op.x, op.y, op.char))
        elif op.op_type == DrawOpType.LINE:
            stats["pixels_drawn"] += _draw_line(canvas, op.x, op.y, op.x2, op.y2, op.char)
        elif op.op_type == DrawOpType.BOX:
            stats["pixels_drawn"] += _draw_box(canvas, op.x, op.y, op.width, op.height, op.char)
        elif op.op_type == DrawOpType.FILL:
            stats["pixels_drawn"] += _draw_fill(canvas, op.x, op.y, op.width, op.height, op.char)
        elif op.op_type == DrawOpType.GLYPH:
            glyph = program.glyphs.get(op.glyph_name)
            if glyph is not None:
                stats["pixels_drawn"] += _render_glyph_at(canvas, glyph, op.x, op.y, op.anchor)
                stats["glyphs_rendered"] += 1
        elif op.op_type == DrawOpType.TEXT:
            writes, chars = _render_text(
                canvas,
                op.text,
                op.x,
                op.y,
                program.glyphs,
                op.anchor,
                op.spacing,
            )
            stats["pixels_drawn"] += writes
            stats["glyphs_rendered"] += chars

    if program.transforms:
        canvas = _apply_transforms(canvas, program.transforms)
        stats["transforms_applied"] = len(program.transforms)

    return RenderResult(ascii=canvas.to_string(), canvas=canvas, stats=stats)
