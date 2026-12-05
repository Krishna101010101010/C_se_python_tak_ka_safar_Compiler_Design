"""End-to-end transpilation and execution tests."""

import io
import contextlib

from c2python import transpile


def _run_c(c_source: str) -> tuple[str, int]:
    """Transpile C source to Python, execute it, and return (stdout, exit_code)."""
    py_code = transpile(c_source)
    buf = io.StringIO()
    exit_code = 0
    ns: dict[str, object] = {"__name__": "__main__"}
    with contextlib.redirect_stdout(buf):
        try:
            exec(compile(py_code, "<test>", "exec"), ns)
        except SystemExit as exc:
            exit_code = int(exc.code) if isinstance(exc.code, int) else 0
    return buf.getvalue(), exit_code


def test_hello_and_arithmetic():
    src = """
    #include <stdio.h>
    int main() {
        int a = 7, b = 2;
        int neg = -7;
        printf("%d %d %d\\n", a + b, a / b, neg / b);
        return 0;
    }
    """
    out, code = _run_c(src)
    assert code == 0
    assert out == "9 3 -3\n"


def test_loops_and_continue_in_for():
    src = """
    #include <stdio.h>
    int main() {
        int sum = 0;
        for (int i = 0; i < 10; i++) {
            if (i % 2 == 0) continue;
            sum += i;
        }
        int j = 0;
        do {
            j++;
        } while (j < 3);
        printf("%d %d\\n", sum, j);
        return 0;
    }
    """
    out, code = _run_c(src)
    assert code == 0
    assert out == "25 3\n"


def test_arrays_and_2d_arrays():
    src = """
    #include <stdio.h>
    int main() {
        int arr[5] = {10, 20, 30};
        int mat[2][2];
        mat[0][0] = 1;
        mat[1][1] = 4;
        printf("%d %d %d\\n", arr[1], arr[4], mat[0][0] + mat[1][1]);
        return 0;
    }
    """
    out, code = _run_c(src)
    assert code == 0
    assert out == "20 0 5\n"


def test_structs_typedef_and_switch():
    src = """
    #include <stdio.h>
    typedef struct {
        int x;
        int y;
    } Point;

    int main() {
        Point p;
        p.x = 3;
        p.y = 4;
        int sel = 2;
        switch (sel) {
            case 1:
                printf("one\\n");
                break;
            case 2:
            case 3:
                printf("two_or_three %d\\n", p.x * p.x + p.y * p.y);
                break;
            default:
                printf("other\\n");
                break;
        }
        return 0;
    }
    """
    out, code = _run_c(src)
    assert code == 0
    assert out == "two_or_three 25\n"


def test_ternary_casts_math_and_strings():
    src = """
    #include <stdio.h>
    #include <math.h>
    #include <string.h>

    int main() {
        int x = 16;
        double r = sqrt((double)x);
        int m = (x > 10) ? 100 : 200;
        char *s = "hello";
        printf("%.1f %d %d\\n", r, m, strlen(s));
        return 0;
    }
    """
    out, code = _run_c(src)
    assert code == 0
    assert out == "4.0 100 5\n"


def test_global_variables_and_recursion():
    src = """
    #include <stdio.h>
    int counter = 0;

    int fact(int n) {
        counter++;
        if (n <= 1) return 1;
        return n * fact(n - 1);
    }

    int main() {
        int res = fact(5);
        printf("%d %d\\n", res, counter);
        return 0;
    }
    """
    out, code = _run_c(src)
    assert code == 0
    assert out == "120 5\n"


def test_postfix_and_prefix_in_expressions():
    src = """
    #include <stdio.h>
    int main() {
        int i = 0;
        int a[3] = {10, 20, 30};
        int x = a[i++];
        int y = a[++i];
        printf("%d %d %d\\n", x, y, i);
        return 0;
    }
    """
    out, code = _run_c(src)
    assert code == 0
    assert out == "10 30 2\n"
