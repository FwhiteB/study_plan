# AI Course Tutor — Codex-only 方案 A（实施包 v1.1）

## 当前可运行的最小版本（2026-11-17）

已提供课程初始化、PDF来源索引、结构与版本校验、恢复位置查看、状态保存和pending全局反馈工具。已用真实的“4 蒙特卡洛学习.pdf”准备 `rl-mc-pilot/L04`，尚未授课或记录学生掌握。完整使用说明见 [最小版本使用指南](docs/mvp-usage.md)。

```bash
python3 scripts/validate.py rl-mc-pilot --check-sources
python3 scripts/course.py resume rl-mc-pilot L04
python3 -m unittest discover -s tests -v
```

在新的Codex会话发送：`使用 $lesson-tutor，开始 rl-mc-pilot 的 L04，读取已有资料和状态，只开始第一个认知单元。`

下文保留原设计包说明；`rl-demo`仍是结构样例，真实单课试点为 `rl-mc-pilot`。

本包基于 **教学规范 v1.0 / 数据协议 v1.0**，增加可直接由 Codex 读取的 **大 AI（course-planner）**、**小 AI（lesson-tutor）** 两个仓库级 Skill，**不要求 OpenAI API Key、Agents SDK、额外教学后端或网页服务**。

> **定位**：这是可交给 Codex 的「原始规范 + Skill + 参考数据 + 校验工具」；**不是**已自动读完你老师真实课件的课程，也不是一个开箱即用的多设备实时同步 App。`courses/rl-demo/` 全为无真实课件的占位样例。

## 现在该怎么做（已有 Codex 仓库）

1. 下载并解压本包。把整个解压目录作为参考资料交给 Codex，或将内容复制进你的现有仓库。**让 Codex 先审查差异、再合并，不要直接覆盖已有工作与真实学习记录。**
2. 打开仓库根目录的 `prompts/00-HANDOFF-TO-CODEX.md`，把其中的指令交给 Codex。明确指出：**采用方案 A，不开发 API/Agents SDK/服务器。**
3. 确保仓库根目录有 `AGENTS.md`、`.agents/skills/course-planner/SKILL.md` 和 `.agents/skills/lesson-tutor/SKILL.md`。Codex 官方会在仓库路径下查找这些 Skill。
4. 课程课件放在本地受控位置（例如 `courses/reinforcement-learning/materials/`，默认不提交到 GitHub）；补充课件文件清单和实际路径。不要从示例课件中猜老师的课程内容。
5. 在**新的 Codex 会话**中，明确调用 `$course-planner` 分析整门真实课程，保存课程地图与来源索引。
6. 另开一个 Codex 会话，调用 `$lesson-tutor` 学习某一课。它应首先检查计划与进度、必要时制定本课大纲，再以短轮次互动。
7. 执行 `python scripts/validate.py <course_id>`、`python -m unittest discover -s tests -v` 进行不依赖模型/API 的结构自测；按 `docs/codex-A-test-guide.md` 做模拟教学与恢复测试。

## 两个 Skill 的真实角色

| 名称 | 作用 | 何时运行 | 会不会自动启动另一个 AI？ |
|---|---|---|---|
| `$course-planner` | 整门课程资料分析、知识图谱、全局反馈 | 首次导入或全局修订 | **不会**；由你明确调用 |
| `$lesson-tutor` | 单节课大纲、互动讲解、状态与复习 | 每次学习 | **不会**；发现全局问题只写 `global-feedback.yaml` |

两个 Skill 是**同一个 Codex 的两种角色/流程**，不要求两个进程同时运行，也不等于训练了两个模型。

## 文件导航

- `prompts/00-HANDOFF-TO-CODEX.md`：给已有 Codex 仓库的**主交付指令**。
- `.agents/skills/course-planner/SKILL.md`：大 AI 的可调用 Skill。
- `.agents/skills/lesson-tutor/SKILL.md`：小 AI 的可调用 Skill。
- `tutor/teaching-policy.md`：**完整教学规范 v1.0**（保留原版）。
- `docs/data-schema.md`：**数据结构 v1.0**（保留原版）。
- `docs/execution-protocol.md`：基础运行协议 v1.0。
- `docs/acceptance-tests.md`：验收场景 v1.0。
- `docs/codex-A-operations.md`：**方案 A 具体使用办法**。
- `docs/codex-A-test-guide.md`：**无 API 的测试方法**。
- `courses/rl-demo/`：**只用于测试数据结构**，不可当作真实课程分析结果。

## 依赖与边界

- 可在支持访问仓库文件的 Codex 环境中使用；是否可读 PPT/PDF 中的图片，应使用实际工具确认；不能只靠纯文本抽取推测图意。
- 结构验证器用 Python 3 和 `PyYAML`：`python -m pip install PyYAML`（需要时）；测试用标准库 `unittest`。
- 按需通过 Codex 的聊天入口、VS Code 扩展或 CLI 使用，不必设置 `OPENAI_API_KEY`；仍然消耗账户对应的 Codex 使用量。
- 暂不要求多设备实时同步。Git 主要记录重要改动；可在用户允许的情况下同步到**私人**仓库。**未经确认不得自动推送资料或学习记录**。
- 真实课件、私人学习状态和版权受限材料默认不要推送到公开仓库。

## 官方参考

- Codex Skills：https://learn.chatgpt.com/docs/build-skills
- Codex 自定义配置与 AGENTS.md：https://learn.chatgpt.com/docs/customization/overview
- Codex 非交互运行（以后可选）：https://learn.chatgpt.com/docs/non-interactive-mode
