"""Compiler error classes with source location tracking."""


class CompilerError(Exception):
    """Base error for all c2python compiler phases."""

    def __init__(self, message: str, line: int = 0, col: int = 0) -> None:
        self.message = message
        self.line = line
        self.col = col
        loc = f"line {line}, col {col}" if line > 0 else "unknown location"
        super().__init__(f"[{loc}] {message}")


class LexerError(CompilerError):
    """Raised on invalid lexical tokens."""


class ParserError(CompilerError):
    """Raised on syntax errors during parsing."""


class SemanticError(CompilerError):
    """Raised on semantic analysis violations."""
