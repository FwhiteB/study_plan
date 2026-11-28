#include "maze.hpp"
#include <array>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <random>
#include <stdexcept>
#include <string>

struct Experiment {
    string name;
    int total_steps;
    int change_step;
    int planning_steps;
    double kappa;
};

const int WIDTH = 9, HEIGHT = 6;
const int START_X = 3, START_Y = 5, GOAL_X = 8, GOAL_Y = 0;
const double ALPHA = 1.0, GAMMA = 0.95, EPSILON = 0.1;
const int FIRST_SEED = 2026;

struct ModelEntry {
    bool known = false;
    int next_state = 0;
    double reward = 0.0;
    bool done = false;
    int last_real_step = 0;
};

class DynaAgent {
public:
    DynaAgent(bool use_bonus, int planning_steps, double kappa, unsigned seed)
        : use_bonus(use_bonus), planning_steps(planning_steps), kappa(kappa),
          q(WIDTH * HEIGHT), model(WIDTH * HEIGHT),
          seen(WIDTH * HEIGHT, false), action_rng(seed), planning_rng(seed + 1000003) {}

    int choose_action(int state) {
        if (uniform_real_distribution<double>(0.0, 1.0)(action_rng) < EPSILON)
            return uniform_int_distribution<int>(0, 3)(action_rng);
        double best = *max_element(q[state].begin(), q[state].end());
        int actions[4], count = 0;
        for (int a = 0; a < 4; ++a)
            if (q[state][a] == best) actions[count++] = a;
        return actions[uniform_int_distribution<int>(0, count - 1)(action_rng)];
    }

    void learn(int state, int action, int next_state, double reward, bool done, int t) {
        update(state, action, next_state, reward, done);
        if (not seen[state]) {
            seen[state] = true;
            visited_states.push_back(state);
            if (use_bonus) {
                for (int a = 0; a < 4; ++a) {
                    model[state][a].known = true;
                    model[state][a].next_state = state;
                }
            }
        }
        ModelEntry &entry = model[state][action];
        entry.known = true;
        entry.next_state = next_state;
        entry.reward = reward;
        entry.done = done;
        entry.last_real_step = t;

        for (int i = 0; i < planning_steps; ++i) {
            int s = visited_states[uniform_int_distribution<int>(
                0, static_cast<int>(visited_states.size()) - 1)(planning_rng)];
            int actions[4], count = 0;
            for (int a = 0; a < 4; ++a)
                if (model[s][a].known) actions[count++] = a;
            int a = actions[uniform_int_distribution<int>(0, count - 1)(planning_rng)];
            const ModelEntry &sample = model[s][a];
            double simulated_reward = sample.reward;
            if (use_bonus)
                simulated_reward += kappa * sqrt(t - sample.last_real_step);
            update(s, a, sample.next_state, simulated_reward, sample.done);
        }
    }

private:
    bool use_bonus;
    int planning_steps;
    double kappa;
    vector<array<double, 4>> q;
    vector<array<ModelEntry, 4>> model;
    vector<bool> seen;
    vector<int> visited_states;
    mt19937 action_rng, planning_rng;

    void update(int state, int action, int next_state, double reward, bool done) {
        double target = reward;
        if (not done)
            target += GAMMA * *max_element(q[next_state].begin(), q[next_state].end());
        q[state][action] += ALPHA * (target - q[state][action]);
    }
};

void make_map(const Experiment &experiment, int (&map)[HEIGHT][WIDTH], bool changed) {
    for (int y = 0; y < HEIGHT; ++y)
        for (int x = 0; x < WIDTH; ++x) map[y][x] = MazeEnv::EMPTY;
    for (int x = 0; x < WIDTH; ++x) {
        bool wall;
        if (experiment.name == "blocking")
            wall = changed ? x >= 1 : x <= 7;
        else
            wall = changed ? (x >= 1 and x <= 7) : x >= 1;
        map[3][x] = wall ? MazeEnv::WALL : MazeEnv::EMPTY;
    }
}

void change_map(MazeEnv &env, const Experiment &experiment) {
    if (experiment.name == "blocking") env.set_cell(0, 3, MazeEnv::EMPTY);
    env.set_cell(8, 3, experiment.name == "blocking" ? MazeEnv::WALL : MazeEnv::EMPTY);
}

vector<int> run(const Experiment &experiment, bool use_bonus, unsigned seed) {
    int map[HEIGHT][WIDTH];
    make_map(experiment, map, false);
    MazeEnv env(map, WIDTH, HEIGHT, START_X, START_Y, GOAL_X, GOAL_Y);
    DynaAgent agent(use_bonus, experiment.planning_steps, experiment.kappa, seed);
    vector<int> cumulative(experiment.total_steps + 1, 0);
    for (int t = 1; t <= experiment.total_steps; ++t) {
        if (t == experiment.change_step + 1) change_map(env, experiment);
        auto state = env.state();
        int s = env.locate(state.first, state.second);
        int action = agent.choose_action(s);
        auto result = env.step(action);
        int next = env.locate(result.next_state.first, result.next_state.second);
        agent.learn(s, action, next, result.reward, result.done, t);
        cumulative[t] = cumulative[t - 1] + static_cast<int>(result.reward);
        if (result.done) env.reset();
    }
    return cumulative;
}

void save_curves(const filesystem::path &path, const vector<vector<int>> &curves) {
    ofstream out(path);
    if (not out) throw runtime_error("Cannot write " + path.string());
    out << "step";
    for (size_t r = 0; r < curves.size(); ++r) out << ",seed_" << FIRST_SEED + r;
    out << '\n';
    for (size_t t = 0; t < curves[0].size(); ++t) {
        out << t;
        for (const auto &curve : curves) out << ',' << curve[t];
        out << '\n';
    }
}

int main(int argc, char **argv) {
    try {
        if (argc > 3) throw runtime_error("Usage: ./maze [runs] [output_directory]");
        int runs = argc >= 2 ? stoi(argv[1]) : 100;
        if (runs <= 0) throw runtime_error("runs must be positive");
        filesystem::path output = argc >= 3 ? argv[2] : "results";
        filesystem::create_directories(output);
        const vector<Experiment> experiments = {
            {"blocking", 3000, 1000, 10, 0.0001},
            {"shortcut", 6000, 3000, 50, 0.001}
        };
        ofstream config(output / "configuration.csv");
        ofstream maps(output / "maps.csv");
        if (not config or not maps) throw runtime_error("Cannot write experiment settings");
        config << "experiment,total_steps,change_step,planning_steps,kappa,alpha,gamma,epsilon,runs,first_seed,width,height,start_x,start_y,goal_x,goal_y\n";
        maps << "experiment,phase,x,y,cell\n";
        for (const auto &experiment : experiments) {
            config << experiment.name << ',' << experiment.total_steps << ','
                   << experiment.change_step << ',' << experiment.planning_steps << ','
                   << experiment.kappa << ',' << ALPHA << ',' << GAMMA << ',' << EPSILON
                   << ',' << runs << ',' << FIRST_SEED << ',' << WIDTH << ',' << HEIGHT
                   << ',' << START_X << ',' << START_Y << ',' << GOAL_X << ',' << GOAL_Y << '\n';
            for (bool changed : {false, true}) {
                int map[HEIGHT][WIDTH];
                make_map(experiment, map, changed);
                for (int y = 0; y < HEIGHT; ++y)
                    for (int x = 0; x < WIDTH; ++x)
                        maps << experiment.name << ',' << (changed ? "after" : "before")
                             << ',' << x << ',' << y << ',' << map[y][x] << '\n';
            }
            for (bool use_bonus : {false, true}) {
                string algorithm = use_bonus ? "dyna_q_plus" : "dyna_q";
                vector<vector<int>> curves;
                for (int r = 0; r < runs; ++r)
                    curves.push_back(run(experiment, use_bonus, FIRST_SEED + r));
                save_curves(output / (experiment.name + "_" + algorithm + ".csv"), curves);
                double mean = 0;
                for (const auto &curve : curves) mean += curve.back();
                cout << experiment.name << ' ' << algorithm << ": mean total reward = "
                     << mean / runs << " (" << runs << " runs)\n";
            }
        }
        cout << "Results saved to " << output << '\n';
    } catch (const exception &error) {
        cerr << error.what() << '\n';
        return 1;
    }
    return 0;
}
