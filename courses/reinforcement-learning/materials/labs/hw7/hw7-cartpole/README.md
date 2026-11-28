# DiscreteCartPole：n-step TD 实验

本项目使用表格型 **n-step SARSA** 实现多步 TD 控制，比较 `n=1、3、5、10`。
正式实验已经运行完成，报告中的数字来自保存的真实实验数据。

## 文件说明

- `discrete_cartpole.py`：环境离散化、n-step SARSA、训练、独立评估、模型保存与绘图。
- `test_discrete_cartpole.py`：11 项自动检查，包含手算回报、终止/截断、可复现性和模型加载。
- `实验报告.md`：实验设计、公式、结果、曲线与分析。
- `results/main/`：正式实验的配置、20 个模型、原始 CSV、统计结果和图片。
- `results/pilot/`：使用独立训练种子 99 的 10 万步预实验，仅用于检查运行情况，不纳入正式统计。
- `requirements.txt`：运行依赖。

## 安装

要求 Python 3.10 或更新版本。推荐使用独立虚拟环境：

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

本次实际运行版本：Python 3.10.12、Gymnasium 1.2.2、NumPy 1.21.5、Matplotlib 3.5.1。
当前工作区已经配置好 `.venv`。默认优先使用 Gymnasium，也兼容旧 Gym 的四元组接口。
训练和评估默认不打开窗口；只有 `evaluate --render` 才需要图形桌面。

## 运行正式实验

```bash
.venv/bin/python discrete_cartpole.py train \
  --n 1 3 5 10 --seeds 0 1 2 3 4 \
  --steps 300000 --eval-interval 10000 \
  --eval-episodes 10 --final-eval-episodes 100 \
  --workers 5 --output results/reproduction
```

这与正式实验使用的训练配置一致，输出位置改为 `results/reproduction`，以保护已经完成的结果。
每个模型消耗 30 万训练步，20 个模型合计 600 万步；独立评估不计入训练预算。
`--workers 1` 可改为串行运行，不影响随机种子的定义。
程序拒绝覆盖已有实验目录，重复运行时请改用新的 `--output`。

快速检查整个流程可使用：

```bash
.venv/bin/python discrete_cartpole.py train \
  --n 1 3 5 --seeds 42 --steps 1000 \
  --eval-interval 500 --eval-episodes 2 --final-eval-episodes 3 \
  --output results/smoke
```

短训练仅检查代码能否运行，不代表正式学习效果。

## 评估已保存的模型

```bash
.venv/bin/python discrete_cartpole.py evaluate \
  --model results/main/n5_seed1/q_table.npz --episodes 100
```

默认使用报告中相同的最终测试初态种子，以上模型的平均回报为 **495.94**。
这只是某一个训练种子的模型；报告使用全部五个种子的结果，不以这个模型代替组平均。

在有图形桌面的本机演示：

```bash
.venv/bin/python discrete_cartpole.py evaluate \
  --model results/main/n5_seed1/q_table.npz --episodes 3 --render
```

## 检查与重新绘图

```bash
.venv/bin/python -m unittest -v
.venv/bin/python discrete_cartpole.py plot --output results/main
```

`plot` 直接读取保存的 CSV 和 JSON，不重新训练。

## 输出数据与统计口径

`results/main/config.json` 保存超参数、软件版本、命令、种子与训练源代码的 SHA-256。
`source_snapshot.py` 保存正式训练时的代码快照；主脚本后来补充的绘图命令不改变训练算法。

每个 `n{n}_seed{seed}/` 包含：

- `training.csv`：训练回合奖励、长度、结束原因、探索率；末尾可能含预算截断的部分回合。
- `evaluation.csv`：从第 0 步起，每 1 万训练步的独立贪心评估，共 31 个检查点。
- `final_evaluation.csv`：训练结束后的 100 个独立测试回合及其初态种子。
- `metrics.json`：单个训练种子的最终均值、标准差、满分率与学习曲线积分指标。
- `q_table.npz`：最终 Q 表和离散化参数，不自动续训。

`summary.csv` 是四种 n 的汇总。`final_seed_std` 为五个训练种子均值之间的**样本标准差**，
`metrics.json` 中 `final_std` 则为同一模型 100 个测试回合的总体标准差，两者含义不同。
`success_rate` 指回报恰好达到 500 的测试回合比例，不是“平均回报达到某阈值”的比例。
