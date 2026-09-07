"""Behavioral tests for GlyphFuck."""

from __future__ import annotations

from pathlib import Path

import pytest

from glyphfuck import ParseError, parse, render, validate
from glyphfuck.ast import Canvas, DrawOpType
from glyphfuck.renderer import RenderResult
from glyphfuck.validation import ValidationIssue, ValidationResult


def lines(source: str) -> list[str]:
    return render(parse(source)).ascii.splitlines()


def test_simple_canvas_is_exact_rectangle():
    result = render(parse("canvas 10 5"))
    assert result.canvas.width == 10
    assert result.canvas.height == 5
    assert result.ascii == "\n".join([" " * 10] * 5)


def test_point():
    assert lines("canvas 10 5\npoint 5 2 X")[2][5] == "X"


def test_line_bresenham_hits_endpoints():
    out = lines("canvas 10 5\nline 0 0 9 4 X")
    assert out[0][0] == "X"
    assert out[4][9] == "X"


def test_box():
    out = lines("canvas 10 5\nbox 1 1 5 3 X")
    assert out[1][1:6] == "XXXXX"
    assert out[3][1:6] == "XXXXX"
    assert out[2][1] == out[2][5] == "X"


def test_fill_is_filled_not_box_alias():
    out = lines('canvas 6 4\nfill 1 1 3 2 "X"')
    assert out[1][1:4] == "XXX"
    assert out[2][1:4] == "XXX"


def test_fill_can_erase_inside_glyph():
    program = parse(
        '''
canvas 6 5
glyph O 6 5
  fill 0 0 6 5 "#"
  fill 1 1 4 3 " "
end
glyph O 0 0
'''
    )
    out = render(program).ascii.splitlines()
    assert out[0] == "######"
    assert out[1] == "#    #"
    assert out[4] == "######"


def test_glyph_definition_and_legacy_placement_are_distinguished():
    program = parse(
        '''
canvas 20 5
glyph A 3 3
  line 0 0 2 0 #
  line 0 0 0 2 #
  line 0 2 2 2 #
end
glyph A 0 0
render
'''
    )
    assert "A" in program.glyphs
    assert len(program.ops) == 1
    assert program.ops[0].op_type == DrawOpType.GLYPH


def test_glyph_must_be_defined_before_legacy_placement():
    with pytest.raises(ParseError):
        parse("canvas 10 5\nglyph A 0 0\nrender")


def test_unterminated_glyph_reports_error():
    with pytest.raises(ParseError, match="Unterminated glyph"):
        parse("canvas 10 5\nglyph A 2 2\npoint 0 0 X")


def test_text_with_custom_glyphs():
    program = parse(
        '''
canvas 10 5
glyph I 3 5
  line 0 0 2 0 "#"
  line 1 0 1 4 "#"
  line 0 4 2 4 "#"
end
text "I" at 0 0
'''
    )
    out = render(program).ascii.splitlines()
    assert out[0][0:3] == "###"
    assert out[1][1] == "#"
    assert out[4][0:3] == "###"


def test_plain_text_is_contiguous_by_default():
    out = lines('canvas 12 3\ntext "HELLO" at 1 1')
    assert out[1][1:6] == "HELLO"


def test_spaces_in_plain_text_are_transparent():
    out = lines('canvas 8 3\nline 0 1 7 1 X\ntext "A A" at 2 1')
    assert out[1] == "XXAXAXXX"


def test_spacing_applies_to_defined_glyphs():
    program = parse(
        '''
canvas 10 2
glyph A 1 1
  point 0 0 X
end
text "AA" at 0 0 spacing 2
'''
    )
    assert render(program).ascii.splitlines()[0].startswith("X  X")


def test_center_anchor_centers_plain_text():
    out = lines('canvas 11 3\ntext "HELLO" at 5 1 anchor center')
    assert out[1][3:8] == "HELLO"


def test_center_anchor_centers_glyph_vertically():
    program = parse(
        '''
canvas 7 7
glyph I 1 3
  line 0 0 0 2 X
end
text "I" at 3 3 anchor center
'''
    )
    out = render(program).ascii.splitlines()
    assert out[2][3] == "X"
    assert out[4][3] == "X"


def test_baseline_left_places_bottom_row_on_y():
    program = parse(
        '''
canvas 5 5
glyph I 1 3
  line 0 0 0 2 X
end
glyph I 2 4 anchor baseline_left
'''
    )
    out = render(program).ascii.splitlines()
    assert out[2][2] == "X"
    assert out[4][2] == "X"


def test_negative_shift_is_parseable_and_clipped():
    out = lines("canvas 5 2\nline 0 0 4 0 X\nshift -2 0")
    assert out[0] == "XXX  "


def test_mirror_x_center():
    out = lines("canvas 5 2\npoint 0 0 X\nmirror_x")
    assert out[0][4] == "X"


def test_mirror_x_explicit_axis():
    out = lines("canvas 7 2\npoint 1 0 X\nmirror_x 3")
    assert out[0][5] == "X"


def test_mirror_y_explicit_axis():
    out = lines("canvas 3 7\npoint 1 1 X\nmirror_y 3")
    assert out[5][1] == "X"


def test_rotate_90_clockwise_swaps_dimensions():
    result = render(parse("canvas 3 2\npoint 0 0 X\nrotate_90"))
    assert (result.canvas.width, result.canvas.height) == (2, 3)
    assert result.canvas.get(1, 0) == "X"


def test_deterministic_render():
    program = parse("canvas 10 5\nline 0 0 9 4 X")
    assert render(program).ascii == render(program).ascii


def test_parser_rejects_missing_dimensions():
    with pytest.raises(ParseError):
        parse("canvas")


def test_parser_rejects_multichar_draw_token():
    with pytest.raises(ParseError, match="exactly one printable character"):
        parse("canvas 5 5\npoint 1 1 hello")


def test_expect_width_height_pass():
    program = parse("canvas 10 5\nexpect width 10\nexpect height 5")
    assert validate(program, render(program)).passed


def test_expect_width_fail():
    program = parse("canvas 10 5\nexpect width 20")
    checked = validate(program, render(program))
    assert not checked.passed
    assert checked.stats["expectations_failed"] == 1


def test_expect_text_is_logical_composition_not_raster_substring():
    program = parse(
        '''
canvas 8 3
glyph A 2 2
  box 0 0 2 2 X
end
text "A" at 0 0
expect text "A"
'''
    )
    result = render(program)
    assert "A" not in result.ascii
    assert validate(program, result).passed


def test_expect_text_fails_when_no_matching_text_op():
    program = parse('canvas 8 3\ntext "A" at 0 0\nexpect text "B"')
    assert not validate(program, render(program)).passed


def test_glyphs_distinct_pass_and_fail():
    passed = parse(
        '''
canvas 5 5
glyph A 1 1
 point 0 0 X
end
glyph B 2 1
 line 0 0 1 0 X
end
expect glyphs_distinct A B
'''
    )
    assert validate(passed, render(passed)).passed

    failed = parse(
        '''
canvas 5 5
glyph A 1 1
 point 0 0 X
end
glyph B 1 1
 point 0 0 Y
end
expect glyphs_distinct A B
'''
    )
    assert not validate(failed, render(failed)).passed


def test_bounds_warning_without_contract():
    program = parse("canvas 5 5\npoint 10 10 X")
    checked = validate(program, render(program))
    assert checked.passed
    assert checked.stats["warnings"] == 1


def test_expect_bounds_upgrades_clipping_to_error():
    program = parse("canvas 5 5\npoint 10 10 X\nexpect bounds")
    checked = validate(program, render(program))
    assert not checked.passed
    assert checked.stats["warnings"] == 0


def test_no_overlap_detects_semantic_placement_collision():
    program = parse(
        '''
canvas 10 3
text "ABC" at 0 0
text "XYZ" at 2 0
expect no_overlap
'''
    )
    assert not validate(program, render(program)).passed


def test_no_overlap_ignores_primitive_connector_touching_box():
    program = parse(
        '''
canvas 10 4
box 0 0 4 3 X
line 3 1 8 1 ">"
text "A" at 1 1
expect no_overlap
'''
    )
    assert validate(program, render(program)).passed


def test_openisy_example_is_structurally_valid_and_stable():
    source = Path("examples/openisy.gf").read_text(encoding="utf-8")
    program = parse(source)
    result = render(program)
    checked = validate(program, result)
    assert checked.passed
    assert len(result.ascii.splitlines()) == 7
    assert result.ascii.splitlines()[1].startswith("###### ####")
    assert result.stats["glyphs_rendered"] == 7


def test_diagram_example_contains_labels_and_validates():
    source = Path("examples/diagram.gf").read_text(encoding="utf-8")
    program = parse(source)
    result = render(program)
    checked = validate(program, result)
    assert checked.passed
    assert "PARSER" in result.ascii
    assert "IR" in result.ascii
    assert "RENDERER" in result.ascii
    assert checked.stats["warnings"] == 0


def test_validation_result_formatting():
    issue = ValidationIssue("error", "Test error")
    result = ValidationResult(passed=False, issues=(issue,), stats={})
    output = result.to_string()
    assert "FAIL" in output
    assert "Test error" in output


def test_render_result_structure():
    canvas = Canvas.create(10, 5)
    result = RenderResult(ascii="test", canvas=canvas, stats={"pixels": 5})
    assert result.ascii == "test"
    assert result.stats["pixels"] == 5
