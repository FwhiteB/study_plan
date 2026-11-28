"""算法边界的手算检验，以及训练/加载端到端检验；不依赖 pytest。"""
import csv
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from discrete_cartpole import (
    Config, DiscreteCartPoleEnv, NStepSarsa, Transition, evaluate, train_run,
)


def transition(i, reward, terminal=False, next_action=0):
    return Transition((i, 0, 0, 0), 0, reward, (i + 1, 0, 0, 0),
                      None if terminal else next_action, terminal)


class ReturnTests(unittest.TestCase):
    def agent(self, n):
        return NStepSarsa((8, 1, 1, 1), n=n, alpha=1.0, gamma=0.5)

    def test_one_step_uses_sampled_action_not_max(self):
        agent = self.agent(1)
        agent.q[1, 0, 0, 0] = [4, 99]
        agent.observe(transition(0, 1, next_action=0))
        self.assertEqual(agent.q[0, 0, 0, 0, 0], 3)
        self.assertEqual(agent.updates, 1)

    def test_three_step_discount_and_wait(self):
        agent = self.agent(3)
        agent.q[3, 0, 0, 0, 0] = 10
        agent.observe(transition(0, 1))
        agent.observe(transition(1, 2))
        self.assertEqual(agent.updates, 0)
        agent.observe(transition(2, 3))
        # 1 + .5*2 + .25*3 + .125*10 = 4
        self.assertEqual(agent.q[0, 0, 0, 0, 0], 4)
        self.assertEqual(len(agent.pending), 2)

    def test_short_terminal_episode_flushes_without_bootstrap(self):
        agent = self.agent(5)
        agent.q[2, 0, 0, 0] = 999
        agent.observe(transition(0, 1))
        agent.observe(transition(1, 2, terminal=True), episode_end=True)
        self.assertEqual(agent.q[0, 0, 0, 0, 0], 2)
        self.assertEqual(agent.q[1, 0, 0, 0, 0], 2)
        self.assertEqual(agent.updates, 2)
        self.assertFalse(agent.pending)

    def test_exact_n_terminal_flush(self):
        agent = self.agent(3)
        for i in range(3):
            agent.observe(transition(i, 1, terminal=i == 2), episode_end=i == 2)
        np.testing.assert_array_equal(agent.q[:3, 0, 0, 0, 0], [1.75, 1.5, 1])
        self.assertEqual(agent.updates, 3)

    def test_truncation_keeps_bootstrap(self):
        agent = self.agent(5)
        agent.q[2, 0, 0, 0, 0] = 8
        agent.observe(transition(0, 1))
        agent.observe(transition(1, 2), episode_end=True)
        self.assertEqual(agent.q[0, 0, 0, 0, 0], 4)
        self.assertEqual(agent.q[1, 0, 0, 0, 0], 6)
        self.assertFalse(agent.pending)

    def test_budget_flush_and_no_cross_episode(self):
        agent = self.agent(5)
        agent.q[1, 0, 0, 0, 0] = 8
        agent.observe(transition(0, 1))
        agent.flush()
        self.assertEqual(agent.q[0, 0, 0, 0, 0], 5)
        agent.observe(transition(3, 7, terminal=True))
        self.assertEqual(agent.q[3, 0, 0, 0, 0], 7)
        self.assertEqual(agent.updates, 2)

    def test_long_trajectory_updates_each_start_once(self):
        agent = self.agent(3)
        for i in range(7):
            agent.observe(transition(i, 1, terminal=i == 6))
        self.assertEqual(agent.updates, 7)
        self.assertFalse(agent.pending)

    def test_invalid_parameters(self):
        for kwargs in ({'n': 0}, {'n': 1.5}, {'alpha': 0}, {'gamma': 1.1}):
            with self.assertRaises(ValueError):
                NStepSarsa(**kwargs)


class EnvironmentTests(unittest.TestCase):
    def test_boundaries_and_real_episode(self):
        env = DiscreteCartPoleEnv((2, 3, 4, 5))
        try:
            for obs in ([1e9] * 4, [-1e9] * 4, [0] * 4):
                state = env._discretize(obs)
                self.assertTrue(env.observation_space.contains(state))
            self.assertEqual(env._discretize([1e9] * 4), (1, 2, 3, 4))
            self.assertEqual(env._discretize([-1e9] * 4), (0, 0, 0, 0))
            state, info = env.reset(seed=0)
            self.assertTrue(env.observation_space.contains(state))
            self.assertEqual(len(env.step(0)), 5)
        finally:
            env.close()

    def test_legacy_time_limit_and_reset(self):
        class Legacy:
            action_space = None
            def seed(self, seed):
                self.last_seed = seed
            def reset(self):
                return np.zeros(4)
            def step(self, action):
                return np.zeros(4), 1.0, True, {'TimeLimit.truncated': True}
            def close(self):
                pass
        old = Legacy()
        with patch('discrete_cartpole.gym.make', return_value=old):
            env = DiscreteCartPoleEnv()
        state, info = env.reset(seed=123)
        self.assertEqual(old.last_seed, 123)
        self.assertEqual(info, {})
        _, _, terminated, truncated, _ = env.step(0)
        self.assertFalse(terminated)
        self.assertTrue(truncated)


class IntegrationTests(unittest.TestCase):
    def test_reproducible_training_saving_and_evaluation(self):
        config = Config(steps=75, eval_interval=25, eval_episodes=2, final_eval_episodes=3)
        with tempfile.TemporaryDirectory() as temp:
            left, right = Path(temp) / 'left', Path(temp) / 'right'
            for directory in (left, right):
                result = train_run(config, n=5, seed=7, output=str(directory))
                self.assertEqual(result['updates'], config.steps)
            with np.load(left / 'n5_seed7/q_table.npz') as a, np.load(right / 'n5_seed7/q_table.npz') as b:
                np.testing.assert_array_equal(a['q'], b['q'])
                env = DiscreteCartPoleEnv(tuple(a['bins']))
                try:
                    scores = evaluate(env, a['q'], 3, 3_000_000)
                finally:
                    env.close()
            with (left / 'n5_seed7/final_evaluation.csv').open() as handle:
                stored = [float(row['return']) for row in csv.DictReader(handle)]
            self.assertEqual(scores, stored)
            for filename in ('training.csv', 'evaluation.csv', 'final_evaluation.csv'):
                self.assertEqual((left / 'n5_seed7' / filename).read_bytes(),
                                 (right / 'n5_seed7' / filename).read_bytes())
            with self.assertRaises(FileExistsError):
                train_run(config, n=5, seed=7, output=str(left))


if __name__ == '__main__':
    unittest.main(verbosity=2)
