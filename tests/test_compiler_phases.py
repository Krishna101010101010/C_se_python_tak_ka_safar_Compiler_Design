"""Unit tests for preprocessor, lexer, parser, and semantic analyzer."""

import pytest

from c2python.errors import LexerError, ParserError, SemanticError
from c2python.lexer import Lexer, TokenType
from c2python.parser import Parser
from c2python.preprocessor import preprocess
from c2python.semantic import SemanticAnalyzer


def test_preprocessor_macros_and_comments():
    src = """
    #include <stdio.h>
    #define MAX 42 // inline comment
    /* multi-line
       comment */
    int x = MAX;
    char *s = "// not a comment";
    """
    out = preprocess(src)
    assert "int x = 42;" in out
    assert '"// not a comment"' in out
    assert "multi-line" not in out


def test_preprocessor_ifdef():
    src = """
    #define FEATURE
    #ifdef FEATURE
    int a = 1;
    #else
    int a = 2;
    #endif
    #ifndef MISSING
    int b = 3;
    #endif
    """
    out = preprocess(src)
    assert "int a = 1;" in out
    assert "int a = 2;" not in out
    assert "int b = 3;" in out


def test_lexer_literals_and_operators():
    tokens = Lexer('0x1F 0b1010 3.14f "hi\\n" \'a\' ++ -> <<=').tokenize()
    types = [t.type for t in tokens[:-1]]
    assert types == [
        TokenType.INT_LIT,
        TokenType.INT_LIT,
        TokenType.FLOAT_LIT,
        TokenType.STRING_LIT,
        TokenType.CHAR_LIT,
        TokenType.PLUS_PLUS,
        TokenType.ARROW,
        TokenType.LSHIFT_ASSIGN,
    ]
    assert tokens[0].value == 31
    assert tokens[1].value == 10
    assert tokens[3].value == "hi\n"
    assert tokens[4].value == "a"


def test_lexer_unterminated_string():
    with pytest.raises(LexerError):
        Lexer('"unterminated').tokenize()


def test_parser_precedence_and_control_flow():
    src = """
    int main() {
        int x = 1 + 2 * 3;
        if (x > 5 && x != 0) {
            return x;
        } else {
            return 0;
        }
    }
    """
    ast = Parser(Lexer(src).tokenize()).parse()
    assert len(ast.declarations) == 1


def test_parser_syntax_error():
    with pytest.raises(ParserError):
        Parser(Lexer("int main( { }").tokenize()).parse()


def test_semantic_undeclared_var():
    src = """
    int main() {
        return y;
    }
    """
    ast = Parser(Lexer(src).tokenize()).parse()
    with pytest.raises(SemanticError, match="Undeclared identifier 'y'"):
        SemanticAnalyzer().analyze(ast)


def test_semantic_duplicate_var():
    src = """
    int main() {
        int x = 1;
        int x = 2;
        return x;
    }
    """
    ast = Parser(Lexer(src).tokenize()).parse()
    with pytest.raises(SemanticError, match="Redeclaration of 'x'"):
        SemanticAnalyzer().analyze(ast)


def test_semantic_break_outside_loop():
    src = """
    int main() {
        break;
        return 0;
    }
    """
    ast = Parser(Lexer(src).tokenize()).parse()
    with pytest.raises(SemanticError, match="break"):
        SemanticAnalyzer().analyze(ast)
