"""Lexical analyzer (tokenizer) for C source code."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto

from .errors import LexerError


class TokenType(Enum):
    # Literals & Identifiers
    IDENT = auto()
    INT_LIT = auto()
    FLOAT_LIT = auto()
    CHAR_LIT = auto()
    STRING_LIT = auto()

    # Keywords
    AUTO = auto()
    BREAK = auto()
    CASE = auto()
    CHAR = auto()
    CONST = auto()
    CONTINUE = auto()
    DEFAULT = auto()
    DO = auto()
    DOUBLE = auto()
    ELSE = auto()
    ENUM = auto()
    EXTERN = auto()
    FLOAT = auto()
    FOR = auto()
    GOTO = auto()
    IF = auto()
    INT = auto()
    LONG = auto()
    REGISTER = auto()
    RETURN = auto()
    SHORT = auto()
    SIGNED = auto()
    SIZEOF = auto()
    STATIC = auto()
    STRUCT = auto()
    SWITCH = auto()
    TYPEDEF = auto()
    UNION = auto()
    UNSIGNED = auto()
    VOID = auto()
    VOLATILE = auto()
    WHILE = auto()
    BOOL = auto()
    TRUE = auto()
    FALSE = auto()
    NULL = auto()

    # Operators
    PLUS = auto()
    MINUS = auto()
    STAR = auto()
    SLASH = auto()
    PERCENT = auto()
    PLUS_PLUS = auto()
    MINUS_MINUS = auto()

    EQ = auto()
    NEQ = auto()
    LT = auto()
    GT = auto()
    LE = auto()
    GE = auto()

    AND = auto()
    OR = auto()
    NOT = auto()

    AMP = auto()
    PIPE = auto()
    CARET = auto()
    TILDE = auto()
    LSHIFT = auto()
    RSHIFT = auto()

    ASSIGN = auto()
    PLUS_ASSIGN = auto()
    MINUS_ASSIGN = auto()
    STAR_ASSIGN = auto()
    SLASH_ASSIGN = auto()
    PERCENT_ASSIGN = auto()
    AMP_ASSIGN = auto()
    PIPE_ASSIGN = auto()
    CARET_ASSIGN = auto()
    LSHIFT_ASSIGN = auto()
    RSHIFT_ASSIGN = auto()

    QUESTION = auto()
    COLON = auto()
    DOT = auto()
    ARROW = auto()

    # Punctuation
    LPAREN = auto()
    RPAREN = auto()
    LBRACE = auto()
    RBRACE = auto()
    LBRACKET = auto()
    RBRACKET = auto()
    COMMA = auto()
    SEMICOLON = auto()

    EOF = auto()


KEYWORDS: dict[str, TokenType] = {
    "auto": TokenType.AUTO,
    "break": TokenType.BREAK,
    "case": TokenType.CASE,
    "char": TokenType.CHAR,
    "const": TokenType.CONST,
    "continue": TokenType.CONTINUE,
    "default": TokenType.DEFAULT,
    "do": TokenType.DO,
    "double": TokenType.DOUBLE,
    "else": TokenType.ELSE,
    "enum": TokenType.ENUM,
    "extern": TokenType.EXTERN,
    "float": TokenType.FLOAT,
    "for": TokenType.FOR,
    "goto": TokenType.GOTO,
    "if": TokenType.IF,
    "int": TokenType.INT,
    "long": TokenType.LONG,
    "register": TokenType.REGISTER,
    "return": TokenType.RETURN,
    "short": TokenType.SHORT,
    "signed": TokenType.SIGNED,
    "sizeof": TokenType.SIZEOF,
    "static": TokenType.STATIC,
    "struct": TokenType.STRUCT,
    "switch": TokenType.SWITCH,
    "typedef": TokenType.TYPEDEF,
    "union": TokenType.UNION,
    "unsigned": TokenType.UNSIGNED,
    "void": TokenType.VOID,
    "volatile": TokenType.VOLATILE,
    "while": TokenType.WHILE,
    "bool": TokenType.BOOL,
    "_Bool": TokenType.BOOL,
    "true": TokenType.TRUE,
    "false": TokenType.FALSE,
    "NULL": TokenType.NULL,
}

MULTI_CHAR_OPS: list[tuple[str, TokenType]] = [
    ("<<=", TokenType.LSHIFT_ASSIGN),
    (">>=", TokenType.RSHIFT_ASSIGN),
    ("++", TokenType.PLUS_PLUS),
    ("--", TokenType.MINUS_MINUS),
    ("->", TokenType.ARROW),
    ("<<", TokenType.LSHIFT),
    (">>", TokenType.RSHIFT),
    ("<=", TokenType.LE),
    (">=", TokenType.GE),
    ("==", TokenType.EQ),
    ("!=", TokenType.NEQ),
    ("&&", TokenType.AND),
    ("||", TokenType.OR),
    ("+=", TokenType.PLUS_ASSIGN),
    ("-=", TokenType.MINUS_ASSIGN),
    ("*=", TokenType.STAR_ASSIGN),
    ("/=", TokenType.SLASH_ASSIGN),
    ("%=", TokenType.PERCENT_ASSIGN),
    ("&=", TokenType.AMP_ASSIGN),
    ("|=", TokenType.PIPE_ASSIGN),
    ("^=", TokenType.CARET_ASSIGN),
]

SINGLE_CHAR_TOKENS: dict[str, TokenType] = {
    "+": TokenType.PLUS,
    "-": TokenType.MINUS,
    "*": TokenType.STAR,
    "/": TokenType.SLASH,
    "%": TokenType.PERCENT,
    "<": TokenType.LT,
    ">": TokenType.GT,
    "!": TokenType.NOT,
    "&": TokenType.AMP,
    "|": TokenType.PIPE,
    "^": TokenType.CARET,
    "~": TokenType.TILDE,
    "=": TokenType.ASSIGN,
    "?": TokenType.QUESTION,
    ":": TokenType.COLON,
    ".": TokenType.DOT,
    "(": TokenType.LPAREN,
    ")": TokenType.RPAREN,
    "{": TokenType.LBRACE,
    "}": TokenType.RBRACE,
    "[": TokenType.LBRACKET,
    "]": TokenType.RBRACKET,
    ",": TokenType.COMMA,
    ";": TokenType.SEMICOLON,
}

ESCAPE_MAP: dict[str, str] = {
    "n": "\n",
    "t": "\t",
    "r": "\r",
    "0": "\0",
    "\\": "\\",
    "'": "'",
    '"': '"',
    "a": "\a",
    "b": "\b",
    "f": "\f",
    "v": "\v",
}


@dataclass(frozen=True)
class Token:
    """A lexical token with type, lexeme, literal value, and source position."""

    type: TokenType
    lexeme: str
    value: object
    line: int
    col: int

    def __repr__(self) -> str:
        return f"Token({self.type.name}, {self.lexeme!r}, line={self.line}, col={self.col})"


class Lexer:
    """Converts C source text into a stream of Tokens."""

    def __init__(self, source: str) -> None:
        self.source = source
        self.pos = 0
        self.line = 1
        self.col = 1
        self.length = len(source)

    def _peek(self, offset: int = 0) -> str:
        idx = self.pos + offset
        return self.source[idx] if idx < self.length else ""

    def _advance(self) -> str:
        ch = self.source[self.pos]
        self.pos += 1
        if ch == "\n":
            self.line += 1
            self.col = 1
        else:
            self.col += 1
        return ch

    def _read_escape(self, line: int, col: int) -> str:
        if self.pos >= self.length:
            raise LexerError("Unterminated escape sequence", line, col)
        esc = self._advance()
        if esc in ESCAPE_MAP:
            return ESCAPE_MAP[esc]
        if esc == "x":
            hex_digits = ""
            while self._peek() in "0123456789abcdefABCDEF" and len(hex_digits) < 2:
                hex_digits += self._advance()
            if not hex_digits:
                raise LexerError("Invalid \\x escape sequence", line, col)
            return chr(int(hex_digits, 16))
        if esc in "01234567":
            oct_digits = esc
            while self._peek() in "01234567" and len(oct_digits) < 3:
                oct_digits += self._advance()
            return chr(int(oct_digits, 8))
        return esc

    def _read_string(self) -> Token:
        start_line, start_col = self.line, self.col
        self._advance()  # opening "
        chars: list[str] = []
        raw_parts: list[str] = ['"']
        while self.pos < self.length:
            ch = self._peek()
            if ch == '"':
                self._advance()
                raw_parts.append('"')
                return Token(TokenType.STRING_LIT, "".join(raw_parts), "".join(chars), start_line, start_col)
            if ch == "\n":
                raise LexerError("Unterminated string literal", start_line, start_col)
            if ch == "\\":
                self._advance()
                raw_parts.append("\\")
                decoded = self._read_escape(start_line, start_col)
                chars.append(decoded)
                raw_parts.append(decoded)
            else:
                chars.append(self._advance())
                raw_parts.append(chars[-1])
        raise LexerError("Unterminated string literal", start_line, start_col)

    def _read_char(self) -> Token:
        start_line, start_col = self.line, self.col
        self._advance()  # opening '
        if self.pos >= self.length or self._peek() == "\n":
            raise LexerError("Unterminated char literal", start_line, start_col)
        if self._peek() == "\\":
            self._advance()
            val = self._read_escape(start_line, start_col)
        else:
            val = self._advance()
        if self._peek() != "'":
            raise LexerError("Expected closing quote for char literal", start_line, start_col)
        self._advance()
        return Token(TokenType.CHAR_LIT, repr(val), val, start_line, start_col)

    def _read_number(self) -> Token:
        start_line, start_col = self.line, self.col
        start_pos = self.pos
        is_float = False

        if self._peek() == "0" and self._peek(1) in ("x", "X"):
            self._advance()
            self._advance()
            if not (self._peek() and self._peek() in "0123456789abcdefABCDEF"):
                raise LexerError("Invalid hexadecimal literal", start_line, start_col)
            while self._peek() and self._peek() in "0123456789abcdefABCDEF":
                self._advance()
            lexeme = self.source[start_pos:self.pos]
            while self._peek() in "uUlL":
                self._advance()
            return Token(TokenType.INT_LIT, self.source[start_pos:self.pos], int(lexeme, 16), start_line, start_col)

        if self._peek() == "0" and self._peek(1) in ("b", "B"):
            self._advance()
            self._advance()
            if self._peek() not in ("0", "1"):
                raise LexerError("Invalid binary literal", start_line, start_col)
            while self._peek() in ("0", "1"):
                self._advance()
            lexeme = self.source[start_pos:self.pos]
            while self._peek() in "uUlL":
                self._advance()
            return Token(TokenType.INT_LIT, self.source[start_pos:self.pos], int(lexeme, 2), start_line, start_col)

        while self._peek().isdigit():
            self._advance()

        if self._peek() == "." and (self._peek(1).isdigit() or self.pos > start_pos):
            is_float = True
            self._advance()
            while self._peek().isdigit():
                self._advance()

        if self._peek() in ("e", "E"):
            is_float = True
            self._advance()
            if self._peek() in ("+", "-"):
                self._advance()
            if not self._peek().isdigit():
                raise LexerError("Invalid exponent in float literal", start_line, start_col)
            while self._peek().isdigit():
                self._advance()

        num_text = self.source[start_pos:self.pos]
        if is_float:
            if self._peek() in ("f", "F", "l", "L"):
                self._advance()
            return Token(TokenType.FLOAT_LIT, self.source[start_pos:self.pos], float(num_text), start_line, start_col)

        # Octal or decimal
        while self._peek() in "uUlL":
            self._advance()
        if len(num_text) > 1 and num_text.startswith("0") and all(c in "01234567" for c in num_text):
            val = int(num_text, 8)
        else:
            val = int(num_text, 10)
        return Token(TokenType.INT_LIT, self.source[start_pos:self.pos], val, start_line, start_col)

    def _read_ident(self) -> Token:
        start_line, start_col = self.line, self.col
        start_pos = self.pos
        while self._peek() and (self._peek().isalnum() or self._peek() == "_"):
            self._advance()
        lexeme = self.source[start_pos:self.pos]
        tok_type = KEYWORDS.get(lexeme, TokenType.IDENT)
        val: object = lexeme
        if tok_type == TokenType.TRUE:
            val = True
        elif tok_type == TokenType.FALSE:
            val = False
        elif tok_type == TokenType.NULL:
            val = None
        return Token(tok_type, lexeme, val, start_line, start_col)

    def tokenize(self) -> list[Token]:
        """Scan the entire source and return a list of Tokens ending with EOF."""
        tokens: list[Token] = []
        while self.pos < self.length:
            ch = self._peek()
            if ch.isspace():
                self._advance()
                continue

            start_line, start_col = self.line, self.col

            if ch == '"':
                tokens.append(self._read_string())
                continue
            if ch == "'":
                tokens.append(self._read_char())
                continue
            if ch.isdigit() or (ch == "." and self._peek(1).isdigit()):
                tokens.append(self._read_number())
                continue
            if ch.isalpha() or ch == "_":
                tokens.append(self._read_ident())
                continue

            matched = False
            for op_str, tok_type in MULTI_CHAR_OPS:
                if self.source.startswith(op_str, self.pos):
                    for _ in op_str:
                        self._advance()
                    tokens.append(Token(tok_type, op_str, op_str, start_line, start_col))
                    matched = True
                    break
            if matched:
                continue

            if ch in SINGLE_CHAR_TOKENS:
                self._advance()
                tokens.append(Token(SINGLE_CHAR_TOKENS[ch], ch, ch, start_line, start_col))
                continue

            raise LexerError(f"Unexpected character {ch!r}", start_line, start_col)

        tokens.append(Token(TokenType.EOF, "", None, self.line, self.col))
        return tokens
