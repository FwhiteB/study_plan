# 动态迷宫：Dyna-Q 与 Dyna-Q+

使用 C++17 和表格形式的 Q 值、环境模型实现两个算法。模型仅记录真实经验，不直接查询变化后的地图。Dyna-Q+ 在规划时加入时间奖励，并纳入已访问状态中尚未执行的动作。

## 运行

需要 `g++`、`make`、Python 3、NumPy 和 Matplotlib。安装 Python 依赖可使用 `python3 -m pip install numpy matplotlib`。

```bash
make experiment
```

默认每组运行 100 次，种子为 2026—2125。程序依次运行阻塞迷宫和捷径迷宫的两个算法，`results/` 仅保留三张图和一份汇总表。原始数据在临时目录中处理，完成后自动清理。实验报告见 [实验报告.md](实验报告.md)。

也可以分步运行：

```bash
make
python3 plot_results.py results --runs 100
```

快速检查可使用 `make experiment RUNS=3 OUT=quick_results`，避免覆盖正式结果。改变参数后应重新运行实验和绘图；随附报告仅对应默认参数的正式结果。

## 文件

- `maze.hpp`：原迷宫环境，增加格子修改接口并初始化当前位置。
- `maze_main.cpp`：Dyna-Q / Dyna-Q+、地图切换、实验循环、CSV 输出。顶部常量和 `experiments` 数组给出全部实验参数。
- `plot_results.py`：调用 C++ 程序运行实验，计算统计量，绘制地图与学习曲线。
- `results/summary.csv`：奖励均值、样本标准差和变化后未获奖励的运行次数。
- `results/blocking.png`、`shortcut.png`、`mazes.png`：报告插图。

坐标为 `(x, y)`，`x` 向右增加，图中 `y` 向下增加。保留原环境的动作编号：`UP` 使 `y+1`，`DOWN` 使 `y-1`；算法不依赖方向名称。

地图在完成指定次数的真实动作后、下一次动作前立即改变，不等待回合结束。保留 Q 表、模型、计时及当前位置，终点处仅重置位置。若当前位置恰好成为墙，允许下一步离开；不会因此重置智能体。模型不会在地图切换时自动更新。
