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

## Experiments & Results

### Experiment 1: Recursive Fibonacci Series with `#define` Macros & `for` Loop
**Command:** `python3 -m c2python examples/fibonacci.c --run`

**C Source (`examples/fibonacci.c`):**
```c
#include <stdio.h>

#define LIMIT 10

int fib(int n) {
    if (n <= 1) {
        return n;
    }
    return fib(n - 1) + fib(n - 2);
}

int main() {
    for (int i = 0; i < LIMIT; i++) {
        printf("fib(%d) = %d\n", i, fib(i));
    }
    return 0;
}
```

**Generated Python:**
```python
import sys

def fib(n):
    if n <= 1:
        return n
    return fib(n - 1) + fib(n - 2)

def main():
    i = 0
    while i < 10:
        print('fib(%d) = %d' % (i, fib(i)))
        i += 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

**Output:**
```text
fib(0) = 0
fib(1) = 1
fib(2) = 1
fib(3) = 2
fib(4) = 3
fib(5) = 5
fib(6) = 8
fib(7) = 13
fib(8) = 21
fib(9) = 34
```

---

### Experiment 2: Bubble Sort on Arrays with Functions
**Command:** `python3 -m c2python examples/sorting.c --run`

**C Source (`examples/sorting.c`):**
```c
#include <stdio.h>

void bubble_sort(int arr[], int n) {
    for (int i = 0; i < n - 1; i++) {
        for (int j = 0; j < n - i - 1; j++) {
            if (arr[j] > arr[j + 1]) {
                int tmp = arr[j];
                arr[j] = arr[j + 1];
                arr[j + 1] = tmp;
            }
        }
    }
}

int main() {
    int nums[] = {64, 34, 25, 12, 22, 11, 90};
    int n = 7;
    bubble_sort(nums, n);
    for (int i = 0; i < n; i++) {
        printf("%d ", nums[i]);
    }
    printf("\n");
    return 0;
}
```

**Generated Python:**
```python
import sys

def bubble_sort(arr, n):
    i = 0
    while i < n - 1:
        j = 0
        while j < n - i - 1:
            if arr[j] > arr[j + 1]:
                tmp = arr[j]
                arr[j] = arr[j + 1]
                arr[j + 1] = tmp
            j += 1
        i += 1

def main():
    nums = [64, 34, 25, 12, 22, 11, 90]
    n = 7
    bubble_sort(nums, n)
    i = 0
    while i < n:
        print('%d ' % (nums[i],), end="")
        i += 1
    print('')
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

**Output:**
```text
11 12 22 25 34 64 90 
```

---

### Experiment 3: Structs, `typedef`, and `switch-case` Statements
**Command:** `python3 -m c2python examples/structs_and_switch.c --run`

**C Source (`examples/structs_and_switch.c`):**
```c
#include <stdio.h>

typedef struct {
    int x;
    int y;
} Point;

int manhattan(Point a, Point b) {
    int dx = a.x - b.x;
    int dy = a.y - b.y;
    if (dx < 0) dx = -dx;
    if (dy < 0) dy = -dy;
    return dx + dy;
}

int main() {
    Point p1;
    p1.x = 2;
    p1.y = 5;
    Point p2;
    p2.x = -1;
    p2.y = 1;

    int dist = manhattan(p1, p2);
    printf("Distance: %d\n", dist);

    int code = 2;
    switch (code) {
        case 1:
            printf("One\n");
            break;
        case 2:
        case 3:
            printf("Two or Three\n");
            break;
        default:
            printf("Other\n");
            break;
    }
    return 0;
}
```

**Generated Python:**
```python
import sys

from dataclasses import dataclass, field

@dataclass
class Point:
    x: int = 0
    y: int = 0

def manhattan(a, b):
    dx = a.x - b.x
    dy = a.y - b.y
    if dx < 0:
        dx = -dx
    if dy < 0:
        dy = -dy
    return dx + dy

def main():
    p1 = Point()
    p1.x = 2
    p1.y = 5
    p2 = Point()
    p2.x = -1
    p2.y = 1
    dist = manhattan(p1, p2)
    print('Distance: %d' % (dist,))
    code = 2
    if code == 1:
        print('One')
    elif code == 2 or code == 3:
        print('Two or Three')
    else:
        print('Other')
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

**Output:**
```text
Distance: 7
Two or Three
```

---

### Experiment 4: Math Functions, Type Casting, Ternary & `do-while` Loop
**Command:** `python3 -m c2python examples/math_and_loops.c --run`

**C Source (`examples/math_and_loops.c`):**
```c
#include <stdio.h>
#include <math.h>

int main() {
    int a = 16, b = 3;
    double root = sqrt((double)a);
    int q = a / b;
    int max_val = (a > b) ? a : b;

    printf("sqrt(%d) = %.2f\n", a, root);
    printf("int_div: %d, max: %d\n", q, max_val);

    int n = 1;
    do {
        printf("step %d\n", n);
        n++;
    } while (n <= 3);

    return 0;
}
```

**Generated Python:**
```python
import sys

import math

def main():
    a = 16
    b = 3
    root = math.sqrt(float(a))
    q = int(a / b)
    max_val = a if a > b else b
    print('sqrt(%d) = %.2f' % (a, root))
    print('int_div: %d, max: %d' % (q, max_val))
    n = 1
    while True:
        print('step %d' % (n,))
        n += 1
        if not (n <= 3):
            break
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

**Output:**
```text
sqrt(16) = 4.00
int_div: 5, max: 16
step 1
step 2
step 3
```

## Running Tests

```bash
pytest -v
```

Result: **16 passed in 0.05s** (`tests/test_compiler_phases.py` and `tests/test_end_to_end.py`).
