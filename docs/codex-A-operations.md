# Codex方案A：操作入口

常用可复制提示词见 [使用指南](mvp-usage.md)。每门课资料与进度都保存在courses/课程ID/，同一套Skill服务所有课程，用户手动选择角色和课时。

## 当前课程与恢复

强化学习课程ID为reinforcement-learning；资料已移至courses/reinforcement-learning/materials/。L02已完成主线讲授，L03尚未完成；以实际state.yaml为恢复依据。

```text
使用 $lesson-tutor，恢复 reinforcement-learning 的 L03。
目录已整理，请重新读取更新后的Skill和本课来源索引，
沿用现有计划与状态，先处理待答检查点，再继续当前目标。
```

## 新增课程

```bash
python3 scripts/course.py init my-course --title '课程名称'
```

把小体量课件与Lab放在courses/my-course/materials/slides和labs，并补充课程说明。来源可放本地其他位置，由索引记录实际路径。用course-planner分析资料、生成索引与课程地图，再由lesson-tutor为指定课时按需生成计划。

只分析实际提供的资料；材料不全时保留缺口。不要预建所有课时的详细计划，也不从已有报告推断学生掌握。

## 学习、反馈与维护

- 日常在当前教学会话里回答问题、继续、插问或要求复习。
- 新课使用lesson-tutor指定课程ID和课时ID；默认只交接稳定偏好与必要前置。
- 暂停或换会话时先保存和读回，再根据实际文件恢复。
- 更新课件时手动运行course-planner，比较来源指纹并增量处理。
- Tutor发现全局问题只写pending反馈；用户决定何时启动Planner审核。
- 工程开发、迁移目录和运行测试不当作教学进展。

## 检查

```bash
python3 scripts/validate.py reinforcement-learning --check-sources
python3 scripts/course.py resume reinforcement-learning L03
python3 -m unittest discover -s tests -v
```

虚构数据只在tests/fixtures/中供临时测试使用，不列为正式课程。结构检查与恢复测试通过不代表真实教学效果已验收。

## Git与资料

用户已接受本仓库现有课程资料与学习记录公开，无需先私有化。框架、课程记录、小体量PDF与Lab源码/报告可以在明确同步请求下提交推送；凭据、编辑器目录、缓存、模型、编译产物、重复ZIP与private/仍忽略。迁移前Lab内部的Git历史保留在private/migration-backups/，未清空个人成果。

检查/推送/拉取/比较合并都由lesson-tutor内的同步流程处理；普通教学不会每轮提交或后台同步。在同一个教学会话说“先拉取再恢复本课”“暂停并同步”即可，不必切换Skill。Work首次加载流程及合并后的插件包见[使用指南第4.5节](mvp-usage.md#45-同一个lesson-tutor学习保存与github同步)。

另一台设备需要最新的课程状态和可访问的原始资料；脚本不会自动同步文件。
