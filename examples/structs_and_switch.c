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
