# c2python — C to Python Compiler & Transpiler

A modular, zero-dependency C-to-Python 3 compiler built in Python, implementing a classic multi-phase compiler pipeline:

1. **Preprocessor** (`c2python/preprocessor.py`): strips `//` and `/* ... */` comments (preserving line numbers), expands `#define` object-like macros, handles `#ifdef`/`#ifndef`/`#else`/`#endif`, and strips `#include` directives.
2. **Lexer** (`c2python/lexer.py`): tokenizes C keywords, identifiers, integer/float/char/string literals (hex, octal, binary, escape sequences), operators, and punctuation with line/column tracking.
3. **Parser** (`c2python/parser.py`): recursive-descent parser producing a typed dataclass AST (`c2python/ast_nodes.py`) covering functions, structs, typedefs, arrays, control flow, and full C operator precedence.
4. **Semantic Analyzer** (`c2python/semantic.py`): scoped symbol table validating declarations, duplicate definitions, loop/switch `break`/`continue` placement, `return` placement, and expression type inference.
5. **Code Generator** (`c2python/codegen.py`): emits clean, idiomatic, executable Python 3 code with C-accurate integer division, `for`/`do-while`/`switch` lowering, `printf`/`scanf`/`math` mapping, `@dataclass` structs, and `if __name__ == "__main__":` entry point.

## Usage

Transpile a C file to stdout:
```bash
python3 -m c2python examples/fibonacci.c
```

Transpile and save to a `.py` file:
```bash
python3 -m c2python examples/fibonacci.c -o fibonacci.py
```

Transpile and run immediately:
```bash
python3 -m c2python examples/fibonacci.c --run
```

Inspect compiler phases:
```bash
python3 -m c2python examples/fibonacci.c --tokens
python3 -m c2python examples/fibonacci.c --ast
```

## Running Tests

```bash
pytest
```
