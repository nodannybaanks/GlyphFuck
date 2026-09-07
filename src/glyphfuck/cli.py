"""Command-line interface for GlyphFuck."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__, parse, render, validate
from .ast import DrawOpType


def _read_file(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _write_file(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _load(path_text: str):
    path = Path(path_text)
    if not path.is_file():
        raise FileNotFoundError(f"File not found: {path}")
    return parse(_read_file(path))


def cmd_render(args: argparse.Namespace) -> int:
    try:
        result = render(_load(args.file))
        if args.output:
            _write_file(Path(args.output), result.ascii)
        else:
            print(result.ascii)
        return 0
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


def cmd_check(args: argparse.Namespace) -> int:
    try:
        program = _load(args.file)
        rendered = render(program)
        checked = validate(program, rendered)
        print(checked.to_string())
        return 0 if checked.passed else 1
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


def cmd_ast(args: argparse.Namespace) -> int:
    try:
        print(_load(args.file))
        return 0
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


def cmd_fmt(args: argparse.Namespace) -> int:
    # Formatting is intentionally conservative in v0.1: syntax is validated and
    # source text is normalized only for line endings/trailing whitespace.
    path = Path(args.file)
    try:
        source = _read_file(path)
        parse(source)  # refuse to format invalid input
        formatted = "\n".join(line.rstrip() for line in source.replace("\r\n", "\n").split("\n"))
        if source.endswith(("\n", "\r\n")) and not formatted.endswith("\n"):
            formatted += "\n"
        if args.write:
            _write_file(path, formatted)
        else:
            print(formatted, end="" if formatted.endswith("\n") else "\n")
        return 0
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


def cmd_glyphs(args: argparse.Namespace) -> int:
    try:
        program = _load(args.file)
        if not program.glyphs:
            print("No glyphs defined")
            return 0
        for name, glyph in sorted(program.glyphs.items()):
            print(f"glyph {name} {glyph.width} {glyph.height} anchor {glyph.anchor.value}")
            for op in glyph.ops:
                if op.op_type == DrawOpType.POINT:
                    print(f"  point {op.x} {op.y} {op.char!r}")
                elif op.op_type == DrawOpType.LINE:
                    print(f"  line {op.x} {op.y} {op.x2} {op.y2} {op.char!r}")
                elif op.op_type in {DrawOpType.BOX, DrawOpType.FILL}:
                    print(
                        f"  {op.op_type.value} {op.x} {op.y} {op.width} {op.height} {op.char!r}"
                    )
        return 0
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="glyphfuck", description="Deterministic ASCII art DSL")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    p_render = subparsers.add_parser("render", help="Render a .gf file to ASCII")
    p_render.add_argument("file")
    p_render.add_argument("-o", "--output", help="Write output to a file instead of stdout")
    p_render.set_defaults(func=cmd_render)

    p_check = subparsers.add_parser("check", help="Validate a .gf file against expectations")
    p_check.add_argument("file")
    p_check.set_defaults(func=cmd_check)

    p_ast = subparsers.add_parser("ast", help="Print the parsed AST")
    p_ast.add_argument("file")
    p_ast.set_defaults(func=cmd_ast)

    p_fmt = subparsers.add_parser("fmt", help="Normalize line endings/trailing whitespace")
    p_fmt.add_argument("file")
    p_fmt.add_argument("-w", "--write", action="store_true", help="Rewrite the file in place")
    p_fmt.set_defaults(func=cmd_fmt)

    p_glyphs = subparsers.add_parser("glyphs", help="List glyph definitions")
    p_glyphs.add_argument("file")
    p_glyphs.set_defaults(func=cmd_glyphs)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    return args.func(args)
