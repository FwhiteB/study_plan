#include <algorithm>
#include <cmath>
#include <iomanip>
#include <iostream>

constexpr int SIZE = 5;
constexpr int ACTION_COUNT = 4;
constexpr double GAMMA = 0.9;
constexpr double EPS = 1e-8;
constexpr double ACTION_PROB = 1.0 / ACTION_COUNT;

constexpr int DX[ACTION_COUNT] = {0, 0, 1, -1};
constexpr int DY[ACTION_COUNT] = {-1, 1, 0, 0};

struct Transition {
    int nx;
    int ny;
    double reward;
};

Transition transition(int x, int y, int action) {
    if (x == 1 && y == 0) {
        return {1, 4, 10.0};
    }
    if (x == 3 && y == 0) {
        return {3, 2, 5.0};
    }

    const int nx = x + DX[action];
    const int ny = y + DY[action];

    if (nx < 0 || nx >= SIZE || ny < 0 || ny >= SIZE) {
        return {x, y, -1.0};
    }
    return {nx, ny, 0.0};
}

int main() {
    double V[SIZE][SIZE] = {};
    double newV[SIZE][SIZE] = {};

    while (true) {
        double delta = 0.0;

        for (int y = 0; y < SIZE; ++y) {
            for (int x = 0; x < SIZE; ++x) {
                double value = 0.0;
                for (int action = 0; action < ACTION_COUNT; ++action) {
                    const Transition t = transition(x, y, action);
                    value += ACTION_PROB *
                             (t.reward + GAMMA * V[t.ny][t.nx]);
                }
                newV[y][x] = value;
                delta = std::max(delta, std::abs(value - V[y][x]));
            }
        }

        for (int y = 0; y < SIZE; ++y) {
            for (int x = 0; x < SIZE; ++x) {
                V[y][x] = newV[y][x];
            }
        }
        if (delta < EPS) {
            break;
        }
    }

    std::cout << std::fixed << std::setprecision(2);
    for (int y = 0; y < SIZE; ++y) {
        for (int x = 0; x < SIZE; ++x) {
            std::cout << std::setw(8) << V[y][x];
        }
        std::cout << '\n';
    }
    return 0;
}
