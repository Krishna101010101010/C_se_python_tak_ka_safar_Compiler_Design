"""c2python: A modular C-to-Python compiler and transpiler."""

from .lexer import Lexer, Token, TokenType
from .parser import Parser
from .semantic import SemanticAnalyzer
from .codegen import PythonCodeGenerator
from .preprocessor import preprocess

__all__ = [
    "Lexer",
    "Token",
    "TokenType",
    "Parser",
    "SemanticAnalyzer",
    "PythonCodeGenerator",
    "preprocess",
    "transpile",
]


def transpile(source: str, *, check_semantics: bool = True) -> str:
    """Transpile a C source string into Python 3 source code."""
    cleaned = preprocess(source)
    tokens = Lexer(cleaned).tokenize()
    ast = Parser(tokens).parse()
    expr_types = SemanticAnalyzer().analyze(ast) if check_semantics else None
    return PythonCodeGenerator(expr_types=expr_types).generate(ast)
