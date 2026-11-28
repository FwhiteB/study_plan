"""运行实验并绘图；原始数据仅保存在临时目录，结果目录只保留图和汇总。"""
import argparse
import csv
from pathlib import Path
import subprocess
import tempfile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np


def sample_std(values, axis=None):
    count = values.shape[axis] if axis is not None else values.size
    return np.std(values, axis=axis, ddof=1 if count > 1 else 0)


def plot_results(directory, output):
    output.mkdir(parents=True, exist_ok=True)
    with (directory / "configuration.csv").open() as file:
        configs = list(csv.DictReader(file))
    summary = []
    labels = {"dyna_q": "Dyna-Q", "dyna_q_plus": "Dyna-Q+"}
    colors = {"dyna_q": "#2878B5", "dyna_q_plus": "#D65F00"}

    for config in configs:
        name = config["experiment"]
        change = int(config["change_step"])
        total = int(config["total_steps"])
        fig, ax = plt.subplots(figsize=(7.2, 4.2))
        for algorithm in labels:
            data = np.loadtxt(directory / f"{name}_{algorithm}.csv",
                              delimiter=",", skiprows=1, ndmin=2)
            steps = data[:, 0].astype(int)
            rewards = data[:, 1:]
            assert rewards.shape == (total + 1, int(config["runs"]))
            assert np.array_equal(steps, np.arange(total + 1))
            assert np.all(rewards[0] == 0)
            assert np.all((np.diff(rewards, axis=0) >= 0) &
                          (np.diff(rewards, axis=0) <= 1))
            mean = rewards.mean(axis=1)
            std = sample_std(rewards, axis=1)
            error = 1.96 * std / np.sqrt(rewards.shape[1])
            ax.plot(steps, mean, color=colors[algorithm], label=labels[algorithm])
            ax.fill_between(steps, mean - error, mean + error,
                            color=colors[algorithm], alpha=0.18)
            metrics = {
                "before_reward": rewards[change],
                "after_reward": rewards[-1] - rewards[change],
                "total_reward": rewards[-1],
                "last_500_reward": rewards[-1] - rewards[-501],
            }
            row = {"experiment": name, "algorithm": labels[algorithm],
                   "runs": rewards.shape[1]}
            for metric, values in metrics.items():
                row[metric + "_mean"] = float(np.mean(values))
                row[metric + "_std"] = float(sample_std(values))
            row["no_reward_after_change"] = int(np.sum(metrics["after_reward"] == 0))
            summary.append(row)
        ax.axvline(change, color="gray", linestyle="--", label="Maze changes")
        ax.set(xlabel="Real interaction steps", ylabel="Cumulative environment reward",
               title=f"{name.capitalize()} maze", xlim=(0, total), ylim=(0, None))
        ax.grid(alpha=0.2)
        ax.legend()
        fig.tight_layout()
        fig.savefig(output / f"{name}.png", dpi=180)
        plt.close(fig)

    with (output / "summary.csv").open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)

    with (directory / "maps.csv").open() as file:
        cells = list(csv.DictReader(file))
    fig, axes = plt.subplots(len(configs), 2, figsize=(10, 6), squeeze=False)
    for i, config in enumerate(configs):
        for j, phase in enumerate(["before", "after"]):
            ax = axes[i, j]
            width, height = int(config["width"]), int(config["height"])
            for cell in cells:
                if cell["experiment"] != config["experiment"] or cell["phase"] != phase:
                    continue
                x, y = int(cell["x"]), int(cell["y"])
                color = "#555555" if int(cell["cell"]) else "white"
                ax.add_patch(Rectangle((x, y), 1, 1, facecolor=color,
                                       edgecolor="#cccccc", linewidth=0.6))
            for marker, prefix in [("S", "start"), ("G", "goal")]:
                x, y = int(config[prefix + "_x"]), int(config[prefix + "_y"])
                ax.text(x + 0.5, y + 0.5, marker, ha="center", va="center",
                        fontsize=13, weight="bold")
            ax.set(xlim=(0, width), ylim=(height, 0), aspect="equal",
                   title=f"{config['experiment'].capitalize()} / {phase}")
            ax.set_xticks([])
            ax.set_yticks([])
    fig.tight_layout()
    fig.savefig(output / "mazes.png", dpi=180)
    plt.close(fig)
    for row in summary:
        print(f"{row['experiment']:8s} {row['algorithm']:7s} "
              f"total={row['total_reward_mean']:.2f} +/- {row['total_reward_std']:.2f}, "
              f"after={row['after_reward_mean']:.2f} +/- {row['after_reward_std']:.2f}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", nargs="?", default="results")
    parser.add_argument("--runs", type=int, default=100)
    args = parser.parse_args()
    binary = Path(__file__).resolve().with_name("maze")
    with tempfile.TemporaryDirectory(prefix="maze-data-") as temporary:
        subprocess.run([str(binary), str(args.runs), temporary], check=True)
        plot_results(Path(temporary), Path(args.directory))


if __name__ == "__main__":
    main()
