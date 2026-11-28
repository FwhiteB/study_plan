# 强化学习

课程ID：`reinforcement-learning`。本目录保存这门课的材料、规划和学习记录；稳定教学偏好见根目录的 `tutor/student-profile.yaml`。

```text
reinforcement-learning/
├── README.md
├── materials/
│   ├── README.md            # 原始课程说明
│   ├── slides/              # 现有第2–9讲课件
│   └── labs/                # 作业要求、代码、报告与已有实验结果
├── course.yaml             # 来源ID、路径、版本与课时索引
├── course-map.md            # 已提供资料的课程地图
├── lab-inventory.yaml       # Lab来源与文件指纹
├── student-progress.yaml
├── review-queue.yaml
├── global-feedback.yaml
└── lessons/
    ├── L02/                # 本课计划、状态与总结
    └── L03/
```

当前L03尚未完成。恢复位置和待答问题以 `lessons/L03/state.yaml` 为准，不能因为目录迁移重置进度。使用：

```text
使用 $lesson-tutor，恢复 reinforcement-learning 的 L03。
目录已整理，请重新读取更新后的Skill和本课来源索引，沿用现有计划与状态，
先处理待答检查点，再继续当前目标。
```

所有来源location以项目根目录为基准，不以本README目录为基准。原Lab内部README可能保留旧机器路径，执行时以当前实际文件与索引定位；未重新运行实验。

小体量PDF、Lab源码、报告、必要CSV/图表可以随私人仓库同步；编辑器缓存、模型、编译产物及重复ZIP忽略但保留在本地。原Lab嵌套Git历史备份在项目的 `private/migration-backups/`，不加入远程。
