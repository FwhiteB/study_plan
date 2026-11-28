#include <iostream>
#include <random>
#include <unordered_map>
#include <vector>

#include "tictactoe.hpp"

using namespace std;

class TicTacToePolicyBase {
public:
    virtual TicTacToe::Action operator()(const TicTacToe::State& state) const = 0;
    virtual ~TicTacToePolicyBase() = default;
};

class TicTacToePolicyDefault : public TicTacToePolicyBase {
public:
    TicTacToe::Action operator()(const TicTacToe::State& state) const override {
        const auto actions = state.action_space();
        if (state.turn == TicTacToe::PLAYER_X) {
            if (uniform_real_distribution<double>(0.0, 1.0)(rng) < epsilon) {
                return actions[uniform_int_distribution<int>(
                    0, static_cast<int>(actions.size()) - 1)(rng)];
            }

            auto best_action = actions[0];
            double best_value = -1.0;
            for (const auto& action : actions) {
                auto next = state;
                next.put(action);
                const double candidate = value(next);
                if (candidate > best_value) {
                    best_value = candidate;
                    best_action = action;
                }
            }
            return best_action;
        } else {
            return actions[0];
        }
    }

    void set_epsilon(double new_epsilon) {
        epsilon = new_epsilon;
    }

    double value(const TicTacToe::State& state) const {
        if (state.test_win()) {
            return (3 - state.turn == TicTacToe::PLAYER_X) ? 1.0 : 0.0;
        }
        if (state.full()) {
            return 0.0;
        }
        const auto it = values.find(key(state));
        return it == values.end() ? 0.5 : it->second;
    }

    void learn(const vector<TicTacToe::State>& trajectory, double alpha) {
        for (int i = static_cast<int>(trajectory.size()) - 2; i >= 0; --i) {
            const double old_value = value(trajectory[i]);
            const double next_value = value(trajectory[i + 1]);
            values[key(trajectory[i])] =
                old_value + alpha * (next_value - old_value);
        }
    }

    size_t learned_states() const {
        return values.size();
    }

private:
    static int key(const TicTacToe::State& state) {
        return (state.board << 2) | state.turn;
    }

    unordered_map<int, double> values;
    double epsilon = 0.2;
    mutable mt19937 rng{42}; // 固定种子
};

int main() {
    TicTacToePolicyDefault policy;
    TicTacToe env(false);
    const int episodes = 30000;
    const double alpha = 0.1;
    int wins = 0, draws = 0, losses = 0;

    for (int episode = 0; episode < episodes; ++episode) {
        const double progress = static_cast<double>(episode) / (episodes - 1);
        policy.set_epsilon(0.2 * (1.0 - progress) + 0.01 * progress);
        env.reset();
        vector<TicTacToe::State> trajectory{env.get_state()};

        while (!env.done()) {
            env.step(policy(env.get_state()));
            trajectory.push_back(env.get_state());
        }
        policy.learn(trajectory, alpha);

        const int winner = env.winner();
        if (winner == TicTacToe::PLAYER_X) {
            ++wins;
        } else if (winner == TicTacToe::PLAYER_O) {
            ++losses;
        } else {
            ++draws;
        }
    }

    cout << "Training episodes: " << episodes << '\n'
         << "Training results (with exploration): X wins=" << wins
         << ", draws=" << draws << ", O wins=" << losses << '\n'
         << "Learned nonterminal states: " << policy.learned_states() << '\n'
         << "\nGreedy evaluation: X vs default O\n";

    policy.set_epsilon(0.0);
    env.verbose = true;
    env.reset();
    while (!env.done()) {
        env.step(policy(env.get_state()));
    }

    const int winner = env.winner();
    if (winner != TicTacToe::PLAYER_X) {
        cerr << "Evaluation failed: X did not win.\n";
        return 1;
    }
    return 0;
}
