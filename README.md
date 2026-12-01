# AI Course Tutor

使用两个教学Skill：course-planner负责课程规划；lesson-tutor负责单课互动，并内含用户主动请求的GitHub同步流程，也支持网页版Work。日常学习与同步只使用lesson-tutor这一个入口。Markdown/YAML保存学习记录，Python工具做本地检查。无需独立API、后端或Agent编排。

## 目录

```text
.agents/skills/                 # 共用的两个教学Skill；lesson-tutor内含同步流程
tutor/                         # 通用教学规范、学生稳定偏好
courses/
└── reinforcement-learning/    # 每门课程各有一个目录
    ├── materials/
    │   ├── README.md
    │   ├── slides/
    │   └── labs/
    ├── course.yaml
    ├── course-map.md
    ├── lab-inventory.yaml
    ├── student-progress.yaml
    ├── review-queue.yaml
    ├── global-feedback.yaml
    └── lessons/
        ├── L02/
        └── L03/
scripts/                       # 初始化、来源登记、校验、保存和恢复
tests/
└── fixtures/                  # 仅供测试的虚构数据，不在课程列表中
docs/                          # 使用、数据协议与验收
private/                       # 本地备份，不同步
```

课程之间分别保存进度和材料；同课各课时只按需读取必要前置。兴趣和稳定教学偏好可以跨课程共享。所有course.yaml来源location相对于项目根目录。

## 继续当前课程

在打开此项目的Codex会话发送：

```text
使用 $lesson-tutor，恢复 reinforcement-learning 的 L03。
目录已整理，请重新读取更新后的Skill和本课来源索引，
沿用现有计划与状态，先处理待答检查点，再继续当前目标。
```

学习正常时直接回答问题或说“继续”。课时切换、暂停、恢复、Lab辅导和增量导入的提示词见 [使用指南](docs/mvp-usage.md)。

```bash
python3 scripts/validate.py reinforcement-learning --check-sources
python3 scripts/course.py resume reinforcement-learning L03
python3 -m unittest discover -s tests -v
```

## 新增课程

```bash
python3 scripts/course.py init my-course --title '课程名称'
```

将该课资料放入courses/my-course/materials/slides和labs，然后手动调用course-planner分析。具体课时计划由lesson-tutor在首次进入该课时按需建立。来源或课件未提供时明确保留缺口。

## 远程同步

用户已明确接受本仓库现有课程资料和个人学习记录公开；私有化不是同步前置条件。凭据、忽略目录及无关资料仍不上传。

在lesson-tutor会话里说“先拉取最新进度，再恢复本课”“暂停并同步”或“双向同步”即可；只想查看时说“检查同步”。同步时比较双方提交；无冲突则整合，有文本或教学语义冲突时展示差异后确认，不强推。Work的首次加载与合并后的插件包见 [使用指南第4.5节](docs/mvp-usage.md#45-同一个lesson-tutor学习保存与github同步)。

- 同步：框架、Skill、所有课程记录，以及小体量课件、Lab源码/报告和必要实验数据。
- 忽略但本地保留：.vscode、虚拟环境、缓存、编译产物、模型文件和重复ZIP。
- private/保存本地迁移备份；大体量或暂不适合同步的资料放courses/课程ID/source-files/。
- 提交前查看git status和git diff；迁移不包含自动commit或push。
- .gitignore不移除已经存在于Git历史中的文件。本次经用户确认，已从main的6个历史提交中移除.vscode，保留其余内容与提交说明；原历史备份位于private/migration-backups/project-before-vscode-cleanup.git。
- 首次同步正常提交当前目录整理，再推送main即可；本地备份和工具内部引用不需要镜像推送。原历史仍在本地保留，因此本地.git占用不代表需要上传的体积。

## 文档

- [使用指南与常用提示词](docs/mvp-usage.md)
- [实际操作入口](docs/codex-A-operations.md)
- [数据结构](docs/data-schema.md)
- [运行与持久化](docs/execution-protocol.md)
- [测试指南](docs/codex-A-test-guide.md)
- [教学规范](tutor/teaching-policy.md)
- [历史设计审阅](docs/archive/system-review-and-roadmap.md)
