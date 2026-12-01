# AI Course Tutor — Codex-only 方案 A 入口规则

本仓库的第一版运行方式是**Codex/Work 会话 + 两个教学 Skill（小 AI 内含同步流程）+ Markdown/YAML 文件**。
**不要求、也不得未经用户同意引入 OpenAI API、Agents SDK、独立后端、定时后台任务或付费服务。**

## 应使用哪个 Skill

- 用户要求分析整门课程、整理全部课件、制作全局地图或处理全局反馈：使用 `.agents/skills/course-planner/SKILL.md`。
- 用户要求学习、继续某一课、答疑、复习、Lab 辅导：使用 `.agents/skills/lesson-tutor/SKILL.md`。
- 用户要求检查同步、推送到 GitHub、从 GitHub 拉取或比较合并分支：使用同一个 `.agents/skills/lesson-tutor/SKILL.md` 内的同步流程，不额外调用其他 Skill。仅问建议时不执行写入；纯同步不推进教学，复合请求按先拉取再恢复、先保存再推送的顺序执行。
- 用户要求修改系统代码、维护仓库或运行测试：作为普通 Codex 开发任务处理，避免把开发输出误认为教学输出。
- 不能自动把一个 Skill 的会话调度成另一个会话；无法调用时报告所需人工操作。

## 必须遵守

1. 全局遵守 `tutor/teaching-policy.md`；文件结构遵守 `docs/data-schema.md`；运行遵守 `docs/execution-protocol.md` 和 `docs/codex-A-operations.md`。
2. 讲解**短而连贯**，一次关注一个认知目标；等待学生提问或回答，不一次倾倒整个课时内容。
3. 已讲授≠已掌握；错误与掌握判断留证据；老师的实际目的与模型推断区分。
4. 有实质教学变化的助手轮次，在**发送最终回复前**完成并校验所需状态写入；若未写入成功，必须说明。普通闲聊不必无意义地改文件。
5. 临时提问保存返回点；结束后恢复，不机械阻止深入探索。
6. 大 AI 只负责课程全局文件；小 AI 只负责单课/学生状态并提全局反馈。课程设计规范不得私自修改。
7. 使用实际课程资料：不得捏造幻灯片页码、图意、公式、教师观点或学生已理解的证据。
8. 文件管理：短状态可覆盖；保留关键证据；不记录无限长的逐字稿；提交重要改动前检查 Git 状态。
9. 尊重 Git 工作区现有未提交修改。**不要强行 reset、清空或覆盖用户已有文件**；碰到冲突先给出差异并要求确认。
10. 对师生私密数据、版权受限课件和凭据使用最小权限，不未经授权上传到公共仓库。用户已明确接受本仓库现有课程资料和个人学习记录公开；请求同步时可按指定范围提交推送，不要求先私有化或重复确认公开选择。仍不得上传凭据、忽略目录、未知受限新增资料或无关文件。

## 参考使用入口

- 最小版本工具：`python3 scripts/course.py --help`；具体命令见 `docs/mvp-usage.md`。这些命令只做本地文件操作，不调用模型或调度角色。
- 恢复课时可先运行 `python3 scripts/course.py resume <course_id> <lesson_id>`；既有状态更新优先使用 `save-state` 校验、递增版本并读回。首次生成计划和涉及其他文件时仍遵循原有职责与写后校验要求。
- 开发采取最小可运行、简单可测试的方案；常规工程细节自行决定，不因完善文件设计延迟开发。大/小 AI 的职责与教学策略保持既定规范。

- 课程按 `courses/<course_id>/` 分开；课件与Lab放入该课的 `materials/slides/`、`materials/labs/`，索引location以项目根目录为基准。通用Skill和稳定教学偏好在根目录共享。
- `README.md`：当前目录、远程同步范围及使用入口。
- `docs/codex-A-operations.md`：手动运行 Planner 与 Tutor 的具体步骤。
- `docs/codex-A-test-guide.md`：无 API 测试。
