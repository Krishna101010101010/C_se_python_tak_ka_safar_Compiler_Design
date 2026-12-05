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
