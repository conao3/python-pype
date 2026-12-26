import argparse
import ast
import io
import os
import pathlib
import re
import sys
import warnings
from types import CodeType

import jinja2

from .lib.subr import NamedTemporaryFifo


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Process text with Perl-style Python one-liners.",
        epilog="Pipe the generated program to python, or use --run to execute it here.",
    )
    parser.add_argument(
        "-e", action="extend", nargs="*", metavar="CODE", help="add Python code"
    )
    parser.add_argument("-n", action="store_true", help="process one record at a time")
    parser.add_argument(
        "-l", action="store_true", help="chomp the input record separator"
    )
    parser.add_argument("-a", action="store_true", help="split each record into fields")
    parser.add_argument("-F", metavar="REGEX", help="use a regular expression with -a")
    parser.add_argument(
        "-p", action="store_true", help="print the record after processing"
    )
    parser.add_argument(
        "-0", "--zero", action="store_true", help="use NUL-separated records"
    )

    parser.add_argument(
        "-m", action="extend", nargs="*", metavar="MODULE", help="import Python modules"
    )
    parser.add_argument(
        "-M",
        action="extend",
        nargs="*",
        metavar="MODULE",
        help="import all from modules",
    )
    parser.add_argument("--input", metavar="FILE", help="read a file instead of stdin")
    parser.add_argument(
        "--encoding", metavar="NAME", help="set the input text encoding"
    )
    parser.add_argument(
        "--errors",
        choices=("strict", "replace", "ignore", "surrogateescape"),
        help="choose how to handle decoding errors (default: strict)",
    )

    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "-c", action="store_true", help="print reusable Python source only"
    )
    mode.add_argument(
        "--run", action="store_true", help="execute directly without a pipe"
    )
    return parser


def expression_continuation_lines(code: str) -> set[int]:
    """Return the 1-indexed lines that start inside a multi-line expression."""
    try:
        with warnings.catch_warnings():
            # Compiling the generated program reports warnings about user code.
            warnings.simplefilter("ignore")
            pending: list[ast.AST] = [ast.parse(code)]
    except (SyntaxError, ValueError):
        # Compiling the generated program reports the error.
        return set()
    lines: set[int] = set()
    while pending:
        node = pending.pop()
        if isinstance(node, ast.expr):
            lines.update(range(node.lineno + 1, (node.end_lineno or node.lineno) + 1))
        else:
            pending.extend(ast.iter_child_nodes(node))
    return lines


def indent_code(code: str, width: int) -> str:
    # Indentation is insignificant inside an expression, but it would change the
    # value of a multi-line string. Split only where Python ends a physical line.
    unindented = expression_continuation_lines(code)
    return "\n".join(
        line if not line or number in unindented else " " * width + line
        for number, line in enumerate(re.split(r"\r\n|\r|\n", code), start=1)
    )


def render_source(args: argparse.Namespace, input_path: str | None) -> str:
    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(pathlib.Path(__file__).parent),
        undefined=jinja2.StrictUndefined,
        keep_trailing_newline=True,
    )
    env.filters["literal"] = ascii
    env.filters["indent_code"] = indent_code
    return env.get_template("template.py.jinja").render(
        args=args, input_path=input_path
    )


def compile_source(source: str, parser: argparse.ArgumentParser) -> CodeType:
    try:
        return compile(source, "<pype>", "exec")
    except SyntaxError as exc:
        parser.error(f"invalid Python code on generated line {exc.lineno}: {exc.msg}")


def write_source(source: str) -> None:
    # Python reads generated source as UTF-8, independently of data encoding.
    sys.stdout.buffer.write(source.encode("utf-8"))
    sys.stdout.buffer.flush()


def relay_stdin(filepath: str) -> None:
    try:
        with open(filepath, "wb") as stream:
            # Copy original bytes and pass chunks along as soon as they are available.
            while chunk := sys.stdin.buffer.read1(65536):
                stream.write(chunk)
                stream.flush()
    except BrokenPipeError:
        # A downstream program may stop after processing only part of stdin.
        pass


def main() -> int:
    parser = make_parser()
    args = parser.parse_args()
    if args.encoding is not None:
        try:
            with io.TextIOWrapper(io.BytesIO(), encoding=args.encoding):
                pass
        except LookupError:
            parser.error(f"unknown text encoding: {args.encoding!r}")
    if args.a and args.F is not None:
        try:
            re.compile(args.F)
        except (OverflowError, re.error) as exc:
            parser.error(f"invalid field separator: {exc}")

    if args.run or args.c or args.input is not None:
        source = render_source(args, args.input)
        if args.run:
            code = compile_source(source, parser)
            # --run explicitly executes the Python provided by the caller.
            exec(code, {"__name__": "__main__", "__file__": "<pype>"})  # noqa: S102
        else:
            write_source(source)
        return 0

    if sys.stdout.isatty():
        parser.error("pipe this command to python, or use --run or -c")

    with NamedTemporaryFifo() as filepath:
        source = render_source(args, filepath)
        compile_source(source, parser)
        write_source(source)
        # The downstream interpreter reads its entire program before executing it.
        os.close(sys.stdout.fileno())
        relay_stdin(filepath)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
