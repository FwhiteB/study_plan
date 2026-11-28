import numpy as np
from random import random, randint
from time import sleep
from matplotlib import pyplot as plt

class NormalDistBandit:
    def __init__(self, means, stds):
        assert len(means) == len(stds), "Means and stds must be the same length."
        self.n = len(means)
        self.means = np.array(means)
        self.stds = np.array(stds)
        assert all(self.stds >= 0), "Stds must be positive."
    
    def pull(self, k):
        assert 0 <= k < self.n, f"Invalid arm {k}."
        return np.random.normal(loc=self.means[k], scale=self.stds[k])

def epsilon_greedy(values, epsilon):
    assert len(values) > 1, "There should be 2 or more values."
    eps = epsilon * len(values) / (len(values) - 1)
    if random() <= eps:
        return randint(0, len(values)-1)
    return int(np.argmax(values))
   
        
if __name__ == "__main__":
    bandit = NormalDistBandit(
        means=np.arange(-5, 6),
        stds=np.ones(11)
    )

    epsilons = [0.01, 0.05, 0.1, 0.2]
    num_steps = 10000
    x = np.arange(1, num_steps + 1)
    plt.figure(figsize=(8, 5))

    for eps in epsilons:
        values = np.zeros(bandit.n, dtype=np.float64)
        counts = np.zeros(bandit.n, dtype=np.int64)
        average_rewards = np.zeros(num_steps)
        total_reward = 0.0

        for i in range(num_steps):
            action = epsilon_greedy(values, eps)
            reward = bandit.pull(action)
            counts[action] += 1
            values[action] += (
                reward - values[action]
            ) / counts[action]
            total_reward += reward
            average_rewards[i] = total_reward / (i + 1)

        plt.plot(x, average_rewards, label=f"epsilon={eps}")

    plt.xlabel("Steps")
    plt.ylabel("Cumulative average reward")
    plt.title("Epsilon-greedy bandit experiment")
    plt.legend()
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig("bandit_comparison.png", dpi=200)
    plt.show()