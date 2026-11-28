"""离散 CartPole 上的 n-step SARSA：训练、独立评估与可复现实验。"""
from __future__ import annotations

import argparse
from collections import deque
from concurrent.futures import ProcessPoolExecutor
import csv
from dataclasses import asdict, dataclass
import json
import hashlib
from pathlib import Path
import platform
import sys
import time

try:
    import gymnasium as gym
except ImportError:
    import gym
import numpy as np

State = tuple[int, ...]
DEFAULT_BINS = (6, 6, 12, 12)
LOW = (-2.4, -3.0, -0.20943951023931953, -3.5)
HIGH = (2.4, 3.0, 0.20943951023931953, 3.5)


class DiscreteCartPoleEnv(gym.Env):
    """统一新旧 Gym 接口，将四维观测映射到合法的离散格子。

    速度没有自然的有限边界，超出人为范围的数值裁剪到边缘格子。
    """
    def __init__(self, bins=DEFAULT_BINS, render_mode=None):
        super().__init__()
        if isinstance(bins, int):
            bins = (bins,) * 4
        if len(bins) != 4 or any(int(b) != b or b < 1 for b in bins):
            raise ValueError("bins 必须是四个正整数")
        self.bins = tuple(int(b) for b in bins)
        self._scales = tuple(b / (hi - lo) for b, lo, hi in zip(self.bins, LOW, HIGH))
        self._legacy_render = False
        try:
            self._env = gym.make("CartPole-v1", render_mode=render_mode)
        except TypeError:
            self._env = gym.make("CartPole-v1")
            self._legacy_render = render_mode == "human"
        self.action_space = self._env.action_space
        self.observation_space = gym.spaces.MultiDiscrete(self.bins)

    def _discretize(self, observation) -> State:
        return tuple(max(0, min(b - 1, int((float(x) - lo) * scale)))
                     for x, lo, scale, b in zip(observation, LOW, self._scales, self.bins))

    def reset(self, *, seed=None, options=None):
        kwargs = {}
        if seed is not None:
            kwargs["seed"] = seed
        if options is not None:
            kwargs["options"] = options
        try:
            result = self._env.reset(**kwargs)
        except TypeError:
            if seed is not None:
                self._env.seed(seed)
            result = self._env.reset()
        if isinstance(result, tuple) and len(result) == 2 and isinstance(result[1], dict):
            observation, info = result
        else:
            observation, info = result, {}
        return self._discretize(observation), info

    def step(self, action):
        result = self._env.step(action)
        if len(result) == 5:
            observation, reward, terminated, truncated, info = result
        else:
            observation, reward, done, info = result
            truncated = bool(info.get("TimeLimit.truncated", False))
            terminated = bool(done and not truncated)
        if self._legacy_render:
            self._env.render()
        return self._discretize(observation), float(reward), bool(terminated), bool(truncated), info

    def render(self):
        return self._env.render()

    def close(self):
        self._env.close()


@dataclass(frozen=True)
class Transition:
    state: State
    action: int
    reward: float
    next_state: State
    next_action: int | None
    terminated: bool


class NStepSarsa:
    """在线同策略 n 步 TD 控制，每条转移恰好作为起点更新一次。

    pending 只保存连续经验；真终止不自举，时间/预算截断仍自举。
    """
    def __init__(self, bins=DEFAULT_BINS, n=3, alpha=0.1, gamma=0.99, seed=0):
        if n < 1 or int(n) != n:
            raise ValueError("n 必须是正整数")
        if not 0 < alpha <= 1 or not 0 <= gamma <= 1:
            raise ValueError("需要 0 < alpha <= 1 且 0 <= gamma <= 1")
        self.n, self.alpha, self.gamma = int(n), alpha, gamma
        self.q = np.zeros(tuple(bins) + (2,), dtype=np.float64)
        self.rng = np.random.default_rng(seed)
        self.pending: deque[Transition] = deque()
        self.discounts = tuple(gamma ** k for k in range(self.n + 1))
        self.updates = 0

    def act(self, state: State, epsilon: float) -> int:
        if self.rng.random() < epsilon:
            return int(self.rng.integers(2))
        values = self.q[state]
        if values[0] == values[1]:  # 随机打破平局，避免初始全零时固定向左。
            return int(self.rng.integers(2))
        return int(values.argmax())

    def observe(self, transition: Transition, episode_end=False):
        if not transition.terminated and transition.next_action is None:
            raise ValueError("非终止转移需要 next_action 以完成 SARSA 自举")
        self.pending.append(transition)
        if len(self.pending) >= self.n:
            self._update_oldest()
        if episode_end or transition.terminated:
            self.flush()

    def _update_oldest(self):
        target, horizon, last = 0.0, 0, None
        for k, item in enumerate(self.pending):
            if k == self.n:
                break
            target += self.discounts[k] * item.reward
            last, horizon = item, k + 1
            if item.terminated:
                break
        if last is not None and not last.terminated:
            target += self.discounts[horizon] * self.q[last.next_state][last.next_action]
        first = self.pending.popleft()
        index = first.state + (first.action,)
        self.q[index] += self.alpha * (target - self.q[index])
        self.updates += 1

    def flush(self):
        """按时间顺序更新不足 n 步的尾部，避免跨回合拼接。"""
        while self.pending:
            self._update_oldest()


@dataclass(frozen=True)
class Config:
    steps: int = 300_000
    bins: tuple[int, ...] = DEFAULT_BINS
    alpha: float = 0.1
    gamma: float = 0.99
    epsilon_start: float = 0.5
    epsilon_end: float = 0.02
    epsilon_decay: float = 50_000
    eval_interval: int = 10_000
    eval_episodes: int = 10
    final_eval_episodes: int = 100

    def epsilon(self, steps):
        return self.epsilon_end + (self.epsilon_start - self.epsilon_end) * np.exp(
            -steps / self.epsilon_decay)


def evaluate(env, q, episodes, seed_base):
    """独立环境、固定初态种子、确定性贪心策略，不更新 Q 或训练 RNG。"""
    returns = []
    for episode in range(episodes):
        state, _ = env.reset(seed=seed_base + episode)
        total = 0.0
        while True:
            state, reward, terminated, truncated, _ = env.step(int(q[state].argmax()))
            total += reward
            if terminated or truncated:
                break
        returns.append(total)
    return returns


def write_csv(path, rows):
    if rows:
        with Path(path).open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)


def train_run(config: Config, n: int, seed: int, output: str):
    run_dir = Path(output) / f"n{n}_seed{seed}"
    run_dir.mkdir(parents=True, exist_ok=False)  # 防止误覆盖已有实验。
    env, eval_env = DiscreteCartPoleEnv(config.bins), DiscreteCartPoleEnv(config.bins)
    agent = NStepSarsa(config.bins, n, config.alpha, config.gamma, seed)
    evaluations, training = [], []
    started = time.perf_counter()

    def checkpoint(step):
        scores = evaluate(eval_env, agent.q, config.eval_episodes, 2_000_000)
        evaluations.append({
            "step": step, "n": n, "seed": seed, "mean_return": float(np.mean(scores)),
            "std_return": float(np.std(scores)), "min_return": min(scores), "max_return": max(scores),
        })

    try:
        checkpoint(0)
        state, _ = env.reset(seed=seed)
        action = agent.act(state, config.epsilon(0))
        episode_return, episode_length, episode = 0.0, 0, 0
        for step in range(1, config.steps + 1):
            next_state, reward, terminated, truncated, _ = env.step(action)
            # 先采样 A_(t+1)，再更新 Q；截断时也需要该动作供自举。
            next_action = None if terminated else agent.act(next_state, config.epsilon(step))
            budget_end = step == config.steps
            agent.observe(Transition(state, action, reward, next_state, next_action, terminated),
                          episode_end=terminated or truncated or budget_end)
            episode_return += reward
            episode_length += 1
            if terminated or truncated or budget_end:
                training.append({
                    "episode": episode, "step": step, "return": episode_return,
                    "length": episode_length, "terminated": terminated, "truncated": truncated,
                    "budget_cut": budget_end and not (terminated or truncated),
                    "epsilon": float(config.epsilon(step)),
                })
                episode += 1
                episode_return, episode_length = 0.0, 0
                if not budget_end:
                    state, _ = env.reset()
                    action = agent.act(state, config.epsilon(step))
            else:
                state, action = next_state, next_action
            if step % config.eval_interval == 0 or budget_end:
                checkpoint(step)
        # 另一组初态测试最后一步模型，不选择最高分检查点。
        final_scores = evaluate(eval_env, agent.q, config.final_eval_episodes, 3_000_000)
        np.savez_compressed(run_dir / "q_table.npz", q=agent.q, bins=config.bins,
                            n=n, seed=seed, low=LOW, high=HIGH)
        write_csv(run_dir / "training.csv", training)
        write_csv(run_dir / "evaluation.csv", evaluations)
        write_csv(run_dir / "final_evaluation.csv", [
            {"episode": i, "reset_seed": 3_000_000 + i, "return": score}
            for i, score in enumerate(final_scores)])
        result = {
            "n": n, "seed": seed, "steps": config.steps, "updates": agent.updates,
            "episodes": episode, "final_mean": float(np.mean(final_scores)),
            "final_std": float(np.std(final_scores)),
            "final_success_rate": float(np.mean(np.asarray(final_scores) == 500)),
            "learning_curve_mean": sum(
                (right["step"] - left["step"]) * (left["mean_return"] + right["mean_return"]) / 2
                for left, right in zip(evaluations, evaluations[1:])
            ) / config.steps,
            "elapsed_seconds": time.perf_counter() - started,
        }
        (run_dir / "metrics.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        return result
    finally:
        env.close()
        eval_env.close()


def summarize(output: Path, ns, seeds):
    summaries = []
    for n in ns:
        metrics = [json.loads((output / f"n{n}_seed{s}" / "metrics.json").read_text()) for s in seeds]
        means = [m["final_mean"] for m in metrics]
        summaries.append({
            "n": n, "num_seeds": len(seeds), "steps_per_seed": metrics[0]["steps"],
            "final_mean": float(np.mean(means)),
            "final_seed_std": float(np.std(means, ddof=1)) if len(means) > 1 else 0.0,
            "final_min_seed_mean": min(means), "final_max_seed_mean": max(means),
            "success_rate": float(np.mean([m["final_success_rate"] for m in metrics])),
            "learning_curve_mean": float(np.mean([m["learning_curve_mean"] for m in metrics])),
        })
    write_csv(output / "summary.csv", summaries)
    return summaries


def plot_results(output: Path, ns, seeds):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(figsize=(9, 5), constrained_layout=True)
    for n in ns:
        curves = []
        for seed in seeds:
            with (output / f"n{n}_seed{seed}" / "evaluation.csv").open() as handle:
                rows = list(csv.DictReader(handle))
            steps = [int(row["step"]) for row in rows]
            curves.append([float(row["mean_return"]) for row in rows])
        values = np.asarray(curves)
        mean = values.mean(axis=0)
        std = values.std(axis=0, ddof=1) if len(seeds) > 1 else np.zeros_like(mean)
        line, = ax.plot(steps, mean, label=f"n = {n}", linewidth=2)
        ax.fill_between(steps, np.maximum(0, mean - std), np.minimum(500, mean + std),
                        alpha=0.13, color=line.get_color())
    ax.set(xlabel="Training environment steps", ylabel="Greedy evaluation return",
           title="n-step SARSA on discretized CartPole (mean ± seed SD)", ylim=(0, 520))
    ax.grid(alpha=0.2)
    ax.legend()
    fig.savefig(output / "learning_curves.png", dpi=180)
    plt.close(fig)
    data = [[json.loads((output / f"n{n}_seed{s}" / "metrics.json").read_text())["final_mean"]
             for s in seeds] for n in ns]
    fig, ax = plt.subplots(figsize=(7, 4.5), constrained_layout=True)
    means = np.mean(data, axis=1)
    std = np.std(data, axis=1, ddof=1) if len(seeds) > 1 else np.zeros(len(ns))
    ax.bar(range(len(ns)), means, yerr=std, capsize=5, color="steelblue", alpha=0.65)
    offsets = np.linspace(-0.13, 0.13, len(seeds))
    for i, scores in enumerate(data):
        ax.scatter(i + offsets, scores, color="black", s=22, zorder=3)
    ax.set(xticks=range(len(ns)), xticklabels=[str(n) for n in ns], xlabel="n",
           ylabel="Final greedy return", title="Final models: seed means and sample SD",
           ylim=(0, max(520, float(np.max(means + std)) * 1.05)))
    ax.axhline(500, color="gray", linestyle="--", linewidth=1, alpha=0.7)
    ax.grid(axis="y", alpha=0.2)
    fig.savefig(output / "final_comparison.png", dpi=180)
    plt.close(fig)

    fig, axes = plt.subplots(2, 2, figsize=(11, 7), sharex=True, sharey=True,
                             constrained_layout=True)
    for ax, n in zip(axes.flat, ns):
        for seed in seeds:
            with (output / f"n{n}_seed{seed}" / "evaluation.csv").open() as handle:
                rows = list(csv.DictReader(handle))
            ax.plot([int(r["step"]) for r in rows],
                    [float(r["mean_return"]) for r in rows], label=f"seed {seed}", alpha=0.8)
        ax.set(title=f"n = {n}", ylim=(0, 520))
        ax.grid(alpha=0.2)
    # 本图展示最多四种 n；总学习曲线和统计表仍覆盖所有 n。
    for ax in list(axes.flat)[min(4, len(ns)):]:
        ax.set_visible(False)
    axes.flat[0].legend(fontsize=8, ncol=2)
    fig.supxlabel("Training environment steps")
    fig.supylabel("Greedy evaluation return")
    fig.savefig(output / "individual_seed_curves.png", dpi=180)
    plt.close(fig)


def experiment(args):
    config = Config(args.steps, tuple(args.bins), args.alpha, args.gamma,
                    args.epsilon_start, args.epsilon_end, args.epsilon_decay,
                    args.eval_interval, args.eval_episodes, args.final_eval_episodes)
    if min(config.steps, config.eval_interval, config.eval_episodes, config.final_eval_episodes) < 1:
        raise ValueError("步数、评估间隔和评估回合数必须为正")
    if not 0 <= config.epsilon_end <= config.epsilon_start <= 1 or config.epsilon_decay <= 0:
        raise ValueError("epsilon 参数不合法")
    if min(args.n) < 1 or len(set(args.n)) != len(args.n) or len(set(args.seeds)) != len(args.seeds):
        raise ValueError("n 必须为正，n 和 seeds 均不能重复")
    if min(args.bins) < 1 or args.workers < 1 or min(args.seeds) < 0:
        raise ValueError("bins/workers 必须为正，seed 必须非负")
    NStepSarsa(config.bins, args.n[0], config.alpha, config.gamma)
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    metadata = output / "config.json"
    if metadata.exists() or any((output / f"n{n}_seed{s}").exists() for n in args.n for s in args.seeds):
        raise FileExistsError(f"{output} 已有实验，请使用新的 --output 目录")
    (output / "source_snapshot.py").write_bytes(Path(__file__).read_bytes())
    metadata.write_text(json.dumps({
        "algorithm": "on-policy n-step SARSA", "config": asdict(config),
        "n_values": args.n, "seeds": args.seeds, "workers": args.workers,
        "backend": gym.__name__, "gym_version": gym.__version__, "numpy_version": np.__version__,
        "python": sys.version, "platform": platform.platform(), "command": sys.argv,
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "source_snapshot": "source_snapshot.py",
        "checkpoint_eval_seed_base": 2_000_000, "final_eval_seed_base": 3_000_000,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    jobs = [(config, n, seed, str(output)) for n in args.n for seed in args.seeds]
    if args.workers == 1:
        for job in jobs:
            print(json.dumps(train_run(*job)), flush=True)
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            futures = [pool.submit(train_run, *job) for job in jobs]
            for future in futures:
                print(json.dumps(future.result()), flush=True)
    for row in summarize(output, args.n, args.seeds):
        print(f"n={row['n']:2}: final={row['final_mean']:.2f} ± {row['final_seed_std']:.2f}, "
              f"500-step rate={row['success_rate']:.1%}")
    plot_results(output, args.n, args.seeds)


def test_model(args):
    with np.load(args.model) as model:
        q, bins = model["q"], tuple(int(b) for b in model["bins"])
    if q.shape != bins + (2,):
        raise ValueError("Q 表维度与离散化参数不匹配")
    env = DiscreteCartPoleEnv(bins, render_mode="human" if args.render else None)
    try:
        scores = evaluate(env, q, args.episodes, args.seed)
        print(json.dumps({"returns": scores, "mean": float(np.mean(scores)),
                          "std": float(np.std(scores))}, ensure_ascii=False))
    finally:
        env.close()


def replot(args):
    output = Path(args.output)
    metadata = json.loads((output / "config.json").read_text(encoding="utf-8"))
    summarize(output, metadata["n_values"], metadata["seeds"])
    plot_results(output, metadata["n_values"], metadata["seeds"])
    print(f"已重新生成 {output} 中的汇总表和图像")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    train = sub.add_parser("train", help="从零运行 n × seed 对比实验")
    train.add_argument("--n", type=int, nargs="+", default=[1, 3, 5, 10])
    train.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2, 3, 4])
    train.add_argument("--steps", type=int, default=300_000)
    train.add_argument("--bins", type=int, nargs=4, default=DEFAULT_BINS)
    train.add_argument("--alpha", type=float, default=0.1)
    train.add_argument("--gamma", type=float, default=0.99)
    train.add_argument("--epsilon-start", type=float, default=0.5)
    train.add_argument("--epsilon-end", type=float, default=0.02)
    train.add_argument("--epsilon-decay", type=float, default=50_000)
    train.add_argument("--eval-interval", type=int, default=10_000)
    train.add_argument("--eval-episodes", type=int, default=10)
    train.add_argument("--final-eval-episodes", type=int, default=100)
    train.add_argument("--workers", type=int, default=1)
    train.add_argument("--output", default="results/main")
    train.set_defaults(func=experiment)
    test = sub.add_parser("evaluate", help="加载 Q 表评估，可选实时演示")
    test.add_argument("--model", required=True)
    test.add_argument("--episodes", type=int, default=10)
    test.add_argument("--seed", type=int, default=3_000_000)
    test.add_argument("--render", action="store_true")
    test.set_defaults(func=test_model)
    plot = sub.add_parser("plot", help="根据已保存的数据重新生成统计表和图像")
    plot.add_argument("--output", default="results/main")
    plot.set_defaults(func=replot)
    args = parser.parse_args()
    if args.command == "evaluate" and (args.episodes < 1 or args.seed < 0):
        parser.error("episodes 必须为正，seed 必须非负")
    try:
        args.func(args)
    except (ValueError, FileExistsError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
