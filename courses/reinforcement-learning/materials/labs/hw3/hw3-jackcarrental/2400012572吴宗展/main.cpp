#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string>

namespace jack {

constexpr int MAX_CARS = 20;
constexpr int SIZE = MAX_CARS + 1;
constexpr int MOVE_LIMIT = 5;
constexpr double MOVE_COST = 2.0;
constexpr double RENT_PRICE = 10.0;
constexpr double GAMMA = 0.9;
constexpr double EVALUATION_TOLERANCE = 1e-8;
constexpr double TIE_TOLERANCE = 1e-10;

using Vector = std::array<double, SIZE>;
using Matrix = std::array<Vector, SIZE>;
using Policy = std::array<std::array<int, SIZE>, SIZE>;

// 0..19 是精确取值，20 合并所有 >=20 的取值。
// 库存最多为20，因此合并尾部不会改变实际出租数或下一状态。
Vector poissonBuckets(double mean) {
    Vector probability{};
    probability[0] = std::exp(-mean);
    double sum = probability[0];
    for (int k = 1; k < MAX_CARS; ++k) {
        probability[k] = probability[k - 1] * mean / k;
        sum += probability[k];
    }
    probability[MAX_CARS] = std::max(0.0, 1.0 - sum);
    return probability;
}

struct LocationModel {
    Matrix transition{};  // transition[移车后库存][下一天库存]
    Vector income{};      // 每个移车后库存对应的期望租金

    LocationModel(double request_mean, double return_mean) {
        const Vector requests = poissonBuckets(request_mean);
        const Vector returns = poissonBuckets(return_mean);
        for (int cars = 0; cars < SIZE; ++cars) {
            for (int request = 0; request < SIZE; ++request) {
                const int rented = std::min(cars, request);
                income[cars] += requests[request] * rented * RENT_PRICE;
                for (int returned = 0; returned < SIZE; ++returned) {
                    // 先出租，后还车：当天还的车只能在下一天出租。
                    const int next = std::min(MAX_CARS, cars - rented + returned);
                    transition[cars][next] += requests[request] * returns[returned];
                }
            }
        }
        for (const auto& row : transition) {
            double total = 0.0;
            for (double probability : row) {
                if (!std::isfinite(probability) || probability < 0.0) {
                    throw std::runtime_error("Invalid transition probability");
                }
                total += probability;
            }
            if (std::abs(total - 1.0) > 1e-12) {
                throw std::runtime_error("Transition probabilities must sum to one");
            }
        }
    }
};

struct RentalModel {
    LocationModel a{3.0, 3.0};
    LocationModel b{4.0, 2.0};

    // 与提供的环境保持一致：来源库存限制动作，目的地超出20则截断。
    static int actionLow(int cars_b) { return std::max(-MOVE_LIMIT, -cars_b); }
    static int actionHigh(int cars_a) { return std::min(MOVE_LIMIT, cars_a); }

    Matrix futureValues(const Matrix& value) const {
        Matrix intermediate{};
        Matrix future{};
        // F = P_A * V * transpose(P_B)，每轮只需要两次21阶矩阵乘法。
        for (int x = 0; x < SIZE; ++x) {
            for (int next_a = 0; next_a < SIZE; ++next_a) {
                for (int next_b = 0; next_b < SIZE; ++next_b) {
                    intermediate[x][next_b] +=
                        a.transition[x][next_a] * value[next_a][next_b];
                }
            }
        }
        for (int x = 0; x < SIZE; ++x) {
            for (int y = 0; y < SIZE; ++y) {
                for (int next_b = 0; next_b < SIZE; ++next_b) {
                    future[x][y] += intermediate[x][next_b] * b.transition[y][next_b];
                }
            }
        }
        return future;
    }

    double q(int cars_a, int cars_b, int action, const Matrix& future) const {
        const int x = std::min(MAX_CARS, cars_a - action);
        const int y = std::min(MAX_CARS, cars_b + action);
        return -MOVE_COST * std::abs(action) + a.income[x] + b.income[y]
               + GAMMA * future[x][y];
    }
};

// 用直接枚举四个随机变量的方式，独立检查优化后的Q计算。
// 包括空库存、满库存、正/负移车以及目的地容量截断等情况。
void checkQ(const RentalModel& model) {
    Matrix value{};
    for (int i = 0; i < SIZE; ++i) {
        for (int j = 0; j < SIZE; ++j) {
            value[i][j] = 0.7 * i * i - 0.3 * j + std::sin(i + 2.0 * j);
        }
    }
    const Matrix future = model.futureValues(value);
    const Vector request_a = poissonBuckets(3.0);
    const Vector request_b = poissonBuckets(4.0);
    const Vector return_a = poissonBuckets(3.0);
    const Vector return_b = poissonBuckets(2.0);
    const std::array<std::array<int, 3>, 6> cases{{
        {{0, 0, 0}}, {{20, 20, 5}}, {{1, 20, 1}},
        {{20, 1, -1}}, {{8, 12, 3}}, {{2, 4, -4}}
    }};
    for (const auto& state_action : cases) {
        const int i = state_action[0];
        const int j = state_action[1];
        const int action = state_action[2];
        const int x = std::min(MAX_CARS, i - action);
        const int y = std::min(MAX_CARS, j + action);
        double direct = 0.0;
        for (int da = 0; da < SIZE; ++da) {
            for (int db = 0; db < SIZE; ++db) {
                const int rented_a = std::min(x, da);
                const int rented_b = std::min(y, db);
                const double reward = RENT_PRICE * (rented_a + rented_b)
                                      - MOVE_COST * std::abs(action);
                for (int ua = 0; ua < SIZE; ++ua) {
                    for (int ub = 0; ub < SIZE; ++ub) {
                        const int next_a = std::min(MAX_CARS, x - rented_a + ua);
                        const int next_b = std::min(MAX_CARS, y - rented_b + ub);
                        const double probability = request_a[da] * request_b[db]
                                                   * return_a[ua] * return_b[ub];
                        direct += probability * (reward + GAMMA * value[next_a][next_b]);
                    }
                }
            }
        }
        if (std::abs(direct - model.q(i, j, action, future)) > 1e-9) {
            throw std::runtime_error("Optimized Q differs from direct enumeration");
        }
    }
    std::cout << "Self-check passed: transition probabilities and 6 direct Q comparisons.\n";
}

class PolicyIteration {
public:
    Matrix value{};
    Policy policy{};  // 初始策略：所有状态都不移车。

    explicit PolicyIteration(const RentalModel& model) : model_(model) {}

    void solve() {
        for (int iteration = 1; iteration <= 100; ++iteration) {
            const int sweeps = evaluate();
            const int changed = improve();
            std::cout << "Iteration " << iteration << ": evaluation sweeps = "
                      << sweeps << ", changed states = " << changed << '\n';
            if (changed == 0) {
                return;
            }
        }
        throw std::runtime_error("Policy iteration did not converge");
    }

    double optimalityResidual() const {
        const Matrix future = model_.futureValues(value);
        double residual = 0.0;
        for (int i = 0; i < SIZE; ++i) {
            for (int j = 0; j < SIZE; ++j) {
                double best = model_.q(i, j, policy[i][j], future);
                for (int action = RentalModel::actionLow(j);
                     action <= RentalModel::actionHigh(i); ++action) {
                    best = std::max(best, model_.q(i, j, action, future));
                }
                residual = std::max(residual, std::abs(best - value[i][j]));
            }
        }
        return residual;
    }

    void printPolicy() const {
        std::cout << "\nOptimal policy: rows = A (20 to 0), columns = B (0 to 20).\n"
                  << "Positive action: A -> B; negative action: B -> A.\n\n";
        std::cout << " A\\B";
        for (int j = 0; j < SIZE; ++j) {
            std::cout << std::setw(4) << j;
        }
        std::cout << '\n';
        for (int i = MAX_CARS; i >= 0; --i) {
            std::cout << std::setw(4) << i;
            for (int j = 0; j < SIZE; ++j) {
                std::cout << std::setw(4) << policy[i][j];
            }
            std::cout << '\n';
        }
    }

private:
    const RentalModel& model_;

    int evaluate() {
        for (int sweep = 1; sweep <= 10000; ++sweep) {
            const Matrix future = model_.futureValues(value);
            Matrix next{};
            double delta = 0.0;
            for (int i = 0; i < SIZE; ++i) {
                for (int j = 0; j < SIZE; ++j) {
                    next[i][j] = model_.q(i, j, policy[i][j], future);
                    delta = std::max(delta, std::abs(next[i][j] - value[i][j]));
                }
            }
            value = next;
            if (delta < EVALUATION_TOLERANCE) {
                return sweep;
            }
        }
        throw std::runtime_error("Policy evaluation did not converge");
    }

    int improve() {
        const Matrix future = model_.futureValues(value);
        int changed = 0;
        for (int i = 0; i < SIZE; ++i) {
            for (int j = 0; j < SIZE; ++j) {
                // 同值时保留当前动作，避免浮点误差导致策略反复变化。
                int best_action = policy[i][j];
                double best_q = model_.q(i, j, best_action, future);
                for (int action = RentalModel::actionLow(j);
                     action <= RentalModel::actionHigh(i); ++action) {
                    const double candidate = model_.q(i, j, action, future);
                    if (candidate > best_q + TIE_TOLERANCE) {
                        best_q = candidate;
                        best_action = action;
                    }
                }
                if (best_action != policy[i][j]) {
                    policy[i][j] = best_action;
                    ++changed;
                }
            }
        }
        return changed;
    }
};

}  // namespace jack

int main(int argc, char* argv[]) {
    if (argc > 2 || (argc == 2 && std::string(argv[1]) != "--check")) {
        std::cerr << "Usage: " << argv[0] << " [--check]\n";
        return 1;
    }
    try {
        const auto start = std::chrono::steady_clock::now();
        const jack::RentalModel model;
        if (argc == 2) {
            jack::checkQ(model);
        }
        std::cout << "Jack's Car Rental: policy iteration, gamma = " << jack::GAMMA << '\n';
        jack::PolicyIteration solver(model);
        solver.solve();
        const double residual = solver.optimalityResidual();
        if (!std::isfinite(residual) || residual > 1e-7) {
            throw std::runtime_error("Final Bellman optimality residual is too large");
        }
        solver.printPolicy();
        const double seconds = std::chrono::duration<double>(
            std::chrono::steady_clock::now() - start).count();
        std::cout << "\nBellman optimality residual: " << std::scientific << residual
                  << "\nElapsed time: " << std::fixed << std::setprecision(6)
                  << seconds << " seconds\n";
    } catch (const std::exception& error) {
        std::cerr << "Error: " << error.what() << '\n';
        return 1;
    }
    return 0;
}
