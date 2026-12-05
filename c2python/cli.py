"""Command-line interface for c2python."""

from __future__ import annotations

import argparse
import pprint
import sys
from pathlib import Path

from .codegen import PythonCodeGenerator
from .errors import CompilerError
from .lexer import Lexer
from .parser import Parser
from .preprocessor import preprocess
from .semantic import SemanticAnalyzer


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="c2python",
        description="Compile/transpile C source code into executable Python 3.",
    )
    parser.add_argument("input", help="Path to input C file (or '-' for stdin)")
    parser.add_argument("-o", "--output", help="Path to output Python file")
    parser.add_argument("--run", action="store_true", help="Execute the generated Python code")
    parser.add_argument("--tokens", action="store_true", help="Print lexer tokens and exit")
    parser.add_argument("--ast", action="store_true", help="Print parsed AST and exit")
    parser.add_argument("--no-semantic", action="store_true", help="Skip semantic analysis")

    args = parser.parse_args(argv)

    if args.input == "-":
        source = sys.stdin.read()
    else:
        in_path = Path(args.input)
        if not in_path.exists():
            print(f"Error: file not found: {args.input}", file=sys.stderr)
            return 1
        source = in_path.read_text(encoding="utf-8")

    try:
        cleaned = preprocess(source)
        tokens = Lexer(cleaned).tokenize()

        if args.tokens:
            for tok in tokens:
                print(tok)
            return 0

        ast = Parser(tokens).parse()

        if args.ast:
            pprint.pprint(ast, width=100)
            return 0

        expr_types = None
        if not args.no_semantic:
            expr_types = SemanticAnalyzer().analyze(ast)

        py_code = PythonCodeGenerator(expr_types=expr_types).generate(ast)
    except CompilerError as exc:
        print(f"Compilation error: {exc}", file=sys.stderr)
        return 1

    if args.output:
        Path(args.output).write_text(py_code, encoding="utf-8")
    elif not args.run:
        sys.stdout.write(py_code)

    if args.run:
        ns: dict[str, object] = {"__name__": "__main__"}
        try:
            exec(compile(py_code, args.output or "<c2python>", "exec"), ns)
        except SystemExit as se:
            return int(se.code) if isinstance(se.code, int) else 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
