# Codex 方案 A：实际使用步骤（无独立 API）

当前已实现的本地命令与真实单课试点入口见 [最小版本使用指南](mvp-usage.md)。本机命令使用 `python3`；下面的强化学习全课程路径是通用示例，已准备的单课为 `rl-mc-pilot/L04`。

## 0. 适用条件

你有可登录的 Codex 环境，能打开并修改本地 Git 仓库内文件。所有学习使用同一仓库；不同设备若不能访问同一份文件，**不会自动同步**。首次以 Ubuntu / Windows 本机运行最简单。

**区分 3 个角色：** `Codex（系统开发者）` 负责修改仓库架构与运行测试；`$course-planner` 是用 Codex 分析整个课程的 Skill；`$lesson-tutor` 是在 Codex 会话中进行单节课教学的 Skill。三者不是不同付费模型/服务。

## 1. 将文件放入仓库

- 有现有仓库：对照导入；保留你的已完成代码、资料与状态，逐项合并。
- 新仓库：保留 `.agents/skills/*/SKILL.md`、`AGENTS.md`、`tutor/`、`docs/`、`scripts/`，`courses/rl-demo` 仅演示。
- 若 Codex 未识别新技能，确认当前工作目录位于仓库下并重新打开 Codex。官方推荐位置为 `<repo>/.agents/skills/<skill-name>/SKILL.md`。

## 2. 实际资料准备

建议本机将课件存放：`courses/reinforcement-learning/materials/`（此目录默认由 `.gitignore` 排除，以免误上传）。课程总论/Syllabus 与每个 Lab 也放在可访问位置；可以由 `course.yaml` 记录稳定相对路径。

**没有真实课件**时，不要让 `$course-planner` 假设 `rl-demo` 是真实课程；它只能检查结构并列出还缺哪些输入。

## 3. 初始化大 AI（新的 Codex 会话）

直接发送：

> 使用 `$course-planner`，针对 `courses/reinforcement-learning/materials/` 中的真实强化学习课件开展全课程分析。先清点和分批扫描，再生成/更新课程资源索引、课程地图、重点和难点、跨课时关联与供小 AI 使用的简短建议。不要开始授课，不得捏造来源和页码。完成后运行校验并报告哪些结论仍待核实。

如果课件总量大，应让 Codex 分批扫描并写入进度；不要强求一次会话读完而遗漏内容。

## 4. 启动小 AI（新的 Codex 会话）

直接发送：

> 使用 `$lesson-tutor`，开始强化学习课程的 L01。请先读取该课件、全局课程建议、学生资料与当前状态；若未建立计划，先在仓库中建立并校验计划。现在只讲第一个认知单元：先说本节课主线，再逐步讲解，并等待我的下一条回答。每轮有实质教学进展时更新状态文件，重要事实保留来源。

下一轮你只需要说：“继续”“这一步为什么成立？”“换个例子”“暂时跳过”“刚才的问题保留，回到主线”等，不必重新手动指定 Skill。

## 5. 临时提问与会话恢复

Tutor 应在插问时保存 `state.yaml.return_stack`。若关闭/新开会话，仍在同一仓库中发送：

> 使用 `$lesson-tutor`，从 `reinforcement-learning` 的 L01 上次保存的 `state.yaml` 恢复，不要重讲已完成部分。请先报告恢复位置是否可信，再进行一个简短讲解单元。

如果两台电脑共享 Git：开始前手动 pull（在工作区无冲突的前提下），学习后按需 commit/push；若发生冲突先核对再合并。不要默认自动同步。

## 6. 什么时候运行大 AI 第二次

- 用户明确希望重新分析；老师更新关键课件；多课时的前置知识关联被发现有问题；完成一个大模块后需要重规划。
- 小 AI 在 `global-feedback.yaml` 留下待审核条目，不等于大 AI 自动运行。用户决定稍后启动 `$course-planner` 批量处理。

## 7. 测试与成本

- 基础结构校验：`python scripts/validate.py rl-demo`。
- 自动单元测试：`python -m unittest discover -s tests -v`。
- 真实课完成 Planner 后：`python scripts/validate.py reinforcement-learning`。没有生成所有课时的 `plan.yaml` 不应当报错（未开始课时可以只有资源索引）。
- 教学质量：在一条**专门的测试会话**里让 `$lesson-tutor` 处理测试题，观察是否纠错、是否保持短回答、是否保存返回点。**不要用真实学生的学习状态做破坏性测试**；详细步骤见 `docs/codex-A-test-guide.md`。
- 通过 Codex 登录使用时不需要独立 API Key，但仍有账号使用限制，且真实模拟教学会消耗 Codex 用量。

## 8. 暂不实施

暂不建设 Agents SDK 后端、Google Drive/GitHub 自动连接调度、API 计费、自主多设备网页服务。若将来考虑 ChatGPT Work/Projects 作为小 AI，需要重新验证其**实际文件读写能力**，不能默认每轮可改同一份仓库状态。
