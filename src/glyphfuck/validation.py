"""Structural validation for GlyphFuck programs."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
from typing import Optional

from .ast import Canvas, DrawOp, DrawOpType, Expectation, ExpectType, GlyphAnchor, GlyphDef, Program
from .renderer import RenderResult, _render_glyph_at, _text_height, _text_width


@dataclass(frozen=True)
class ValidationIssue:
    severity: str  # "error" | "warning"
    message: str
    expectation: Optional[Expectation] = None


@dataclass(frozen=True)
class ValidationResult:
    passed: bool
    issues: tuple[ValidationIssue, ...]
    stats: dict[str, object]

    def to_string(self) -> str:
        lines = ["GlyphFuck Check", "PASS" if self.passed else "FAIL"]
        if self.issues:
            lines.append("Issues:")
            for issue in self.issues:
                lines.append(f"  {issue.severity.upper()}: {issue.message}")
        else:
            lines.append("All checks passed.")
        lines.append("")
        for key, value in self.stats.items():
            lines.append(f"  {key}: {value}")
        return "\n".join(lines)


def _glyph_pixels(glyph: GlyphDef) -> frozenset[tuple[int, int]]:
    canvas = Canvas.create(glyph.width, glyph.height, " ")
    _render_glyph_at(canvas, glyph, 0, 0, GlyphAnchor.TOP_LEFT)
    return frozenset(
        (x, y)
        for y, row in enumerate(canvas.grid)
        for x, char in enumerate(row)
        if char != canvas.fill_char
    )


def _check_glyphs_distinct(program: Program, exp: Expectation) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    missing = [name for name in exp.glyph_names if name not in program.glyphs]
    if missing:
        issues.append(
            ValidationIssue(
                "error",
                f"glyphs_distinct references undefined glyph(s): {', '.join(missing)}",
                exp,
            )
        )
        return issues

    normalized: dict[str, tuple[int, int, frozenset[tuple[int, int]]]] = {}
    for name in exp.glyph_names:
        glyph = program.glyphs[name]
        normalized[name] = (glyph.width, glyph.height, _glyph_pixels(glyph))

    for left, right in combinations(exp.glyph_names, 2):
        if normalized[left] == normalized[right]:
            issues.append(
                ValidationIssue(
                    "error",
                    f"Glyphs {left!r} and {right!r} are structurally identical",
                    exp,
                )
            )
    return issues


def _op_bounds(op: DrawOp, program: Program) -> tuple[int, int, int, int] | None:
    """Return inclusive source-space bounds for a top-level operation."""
    if op.op_type == DrawOpType.POINT:
        return op.x, op.y, op.x, op.y
    if op.op_type == DrawOpType.LINE:
        return min(op.x, op.x2), min(op.y, op.y2), max(op.x, op.x2), max(op.y, op.y2)
    if op.op_type in {DrawOpType.BOX, DrawOpType.FILL}:
        return op.x, op.y, op.x + op.width - 1, op.y + op.height - 1
    if op.op_type == DrawOpType.GLYPH:
        glyph = program.glyphs.get(op.glyph_name)
        if glyph is None:
            return None
        if op.anchor == GlyphAnchor.CENTER:
            x0 = op.x - glyph.width // 2
            y0 = op.y - glyph.height // 2
        elif op.anchor == GlyphAnchor.BASELINE_LEFT:
            x0 = op.x
            y0 = op.y - (glyph.height - 1)
        else:
            x0, y0 = op.x, op.y
        return x0, y0, x0 + glyph.width - 1, y0 + glyph.height - 1
    if op.op_type == DrawOpType.TEXT:
        width = _text_width(op.text, program.glyphs, op.spacing)
        if width == 0:
            return None
        x0 = op.x - width // 2 if op.anchor == GlyphAnchor.CENTER else op.x
        height = _text_height(op.text, program.glyphs) or 1
        if op.anchor == GlyphAnchor.CENTER:
            y0 = op.y - height // 2
        elif op.anchor == GlyphAnchor.BASELINE_LEFT:
            y0 = op.y - (height - 1)
        else:
            y0 = op.y
        return x0, y0, x0 + width - 1, y0 + height - 1
    return None


def _bounds_issues(program: Program, severity: str) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    for index, op in enumerate(program.ops):
        bounds = _op_bounds(op, program)
        if bounds is None:
            continue
        x0, y0, x1, y1 = bounds
        if x0 < 0 or y0 < 0 or x1 >= program.canvas_width or y1 >= program.canvas_height:
            issues.append(
                ValidationIssue(
                    severity,
                    (
                        f"Operation {index} ({op.op_type.value}) exceeds canvas bounds: "
                        f"[{x0},{y0}]..[{x1},{y1}] vs "
                        f"0..{program.canvas_width - 1},0..{program.canvas_height - 1}"
                    ),
                )
            )

    for name, glyph in program.glyphs.items():
        for index, op in enumerate(glyph.ops):
            local = Program(canvas_width=glyph.width, canvas_height=glyph.height)
            bounds = _op_bounds(op, local)
            if bounds is None:
                continue
            x0, y0, x1, y1 = bounds
            if x0 < 0 or y0 < 0 or x1 >= glyph.width or y1 >= glyph.height:
                issues.append(
                    ValidationIssue(
                        severity,
                        f"Glyph {name!r} operation {index} exceeds its {glyph.width}x{glyph.height} bounds",
                    )
                )
    return issues


def _placement_masks(program: Program) -> list[tuple[str, frozenset[tuple[int, int]]]]:
    """Rasterize only semantic text/glyph placements for overlap checking.

    Primitive geometry (lines/boxes) is deliberately excluded: connectors commonly
    touch box borders by design. ``expect no_overlap`` therefore means semantic
    placements do not collide with each other, not that no pixel is ever rewritten.
    """
    masks: list[tuple[str, frozenset[tuple[int, int]]]] = []

    for index, op in enumerate(program.ops):
        if op.op_type not in {DrawOpType.GLYPH, DrawOpType.TEXT}:
            continue
        canvas = Canvas.create(program.canvas_width, program.canvas_height, " ")
        if op.op_type == DrawOpType.GLYPH:
            glyph = program.glyphs.get(op.glyph_name)
            if glyph is None:
                continue
            _render_glyph_at(canvas, glyph, op.x, op.y, op.anchor)
            label = f"glyph {op.glyph_name}#{index}"
        else:
            # Render this one text operation with the public renderer semantics.
            from .renderer import _render_text

            _render_text(canvas, op.text, op.x, op.y, program.glyphs, op.anchor, op.spacing)
            label = f"text {op.text!r}#{index}"
        pixels = frozenset(
            (x, y)
            for y, row in enumerate(canvas.grid)
            for x, char in enumerate(row)
            if char != canvas.fill_char
        )
        masks.append((label, pixels))
    return masks


def _check_no_overlap(program: Program, exp: Expectation) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    masks = _placement_masks(program)
    for (left_name, left), (right_name, right) in combinations(masks, 2):
        collision = left & right
        if collision:
            sample = sorted(collision)[:5]
            issues.append(
                ValidationIssue(
                    "error",
                    f"Semantic placements overlap: {left_name} vs {right_name} at {sample}",
                    exp,
                )
            )
    return issues


def _check_text(program: Program, exp: Expectation) -> list[ValidationIssue]:
    """Validate semantic text composition, not literal raster contents.

    Custom glyphs render as geometry, so ``expect text \"OPENISY\"`` cannot mean
    that the literal ASCII substring must appear in the final raster. It means the
    program contains a text placement for that exact logical string.
    """
    if any(op.op_type == DrawOpType.TEXT and op.text == exp.value for op in program.ops):
        return []
    return [
        ValidationIssue(
            "error",
            f"Expected logical text placement {exp.value!r} was not found",
            exp,
        )
    ]


def validate(program: Program, result: RenderResult) -> ValidationResult:
    issues: list[ValidationIssue] = []

    # Always surface clipping risks as warnings. `expect bounds` upgrades the same
    # condition to a failing contract.
    warning_bounds = _bounds_issues(program, "warning")
    issues.extend(warning_bounds)

    expectation_passes = 0
    expectation_failures = 0
    for exp in program.expectations:
        before = len([issue for issue in issues if issue.severity == "error"])
        if exp.expect_type == ExpectType.WIDTH:
            if result.canvas.width != exp.expected_width:
                issues.append(
                    ValidationIssue(
                        "error",
                        f"Expected width {exp.expected_width}, got {result.canvas.width}",
                        exp,
                    )
                )
        elif exp.expect_type == ExpectType.HEIGHT:
            if result.canvas.height != exp.expected_height:
                issues.append(
                    ValidationIssue(
                        "error",
                        f"Expected height {exp.expected_height}, got {result.canvas.height}",
                        exp,
                    )
                )
        elif exp.expect_type == ExpectType.TEXT:
            issues.extend(_check_text(program, exp))
        elif exp.expect_type == ExpectType.NO_OVERLAP:
            issues.extend(_check_no_overlap(program, exp))
        elif exp.expect_type == ExpectType.GLYPHS_DISTINCT:
            issues.extend(_check_glyphs_distinct(program, exp))
        elif exp.expect_type == ExpectType.BOUNDS:
            # Remove duplicate warnings for this contract and report errors instead.
            issues = [issue for issue in issues if issue not in warning_bounds]
            issues.extend(_bounds_issues(program, "error"))

        after = len([issue for issue in issues if issue.severity == "error"])
        if after == before:
            expectation_passes += 1
        else:
            expectation_failures += 1

    errors = [issue for issue in issues if issue.severity == "error"]
    stats: dict[str, object] = {
        "canvas": f"{result.canvas.width}x{result.canvas.height}",
        "glyphs_defined": len(program.glyphs),
        "operations": len(program.ops),
        "transforms": len(program.transforms),
        "expectations": len(program.expectations),
        "expectations_passed": expectation_passes,
        "expectations_failed": expectation_failures,
        "warnings": len([issue for issue in issues if issue.severity == "warning"]),
        "pixels_drawn": result.stats.get("pixels_drawn", 0),
    }
    return ValidationResult(passed=not errors, issues=tuple(issues), stats=stats)
