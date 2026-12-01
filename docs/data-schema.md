# 数据结构规范 v1.0

> 范围：课程仓库的权威文件结构、字段与引用约定。面向 ChatGPT/Codex/Claude Code/独立应用。  
> 原则：**长篇内容 Markdown；需要精确读写和校验的状态 YAML；避免重复存储；所有机器读取记录有稳定 ID。**

## 1. 推荐目录与所有权

```text
AI-Course-Tutor/
├── AGENTS.md                         # 轻量入口：指定读取顺序、写入规则
├── README.md
├── tutor/
│   ├── teaching-policy.md           # 通用规范（人审查）
│   └── student-profile.yaml         # 跨课程稳定偏好（小 AI 更新需证据）
├── courses/
│   └── <course_id>/
│       ├── materials/                # 本课小体量课件、Lab与课程说明
│       │   ├── slides/
│       │   └── labs/
│       ├── course.yaml              # 课程 ID、资源清单、课时索引（大 AI）
│       ├── course-map.md            # 全局知识/重点/联系（大 AI）
│       ├── student-progress.yaml    # 课程级掌握记录（小 AI）
│       ├── review-queue.yaml        # 需要复习的事项（小 AI）
│       ├── global-feedback.yaml     # 待大 AI 处理的反馈（小 AI 提交）
│       └── lessons/
│           └── <lesson_id>/
│               ├── plan.yaml        # 本课分步计划（小 AI）
│               ├── state.yaml       # 高更频当前状态（小 AI）
│               └── summary.md       # 课后总结（小 AI）
├── docs/
│   ├── data-schema.md
│   ├── execution-protocol.md
│   └── acceptance-tests.md
└── scripts/
    └── validate.py                  # 基础 YAML 和跨文件校验
```

**文件所有权**：大 AI 写 `course.yaml` / `course-map.md`；小 AI 写课时相关文件/学习状态/反馈；共享 `teaching-policy.md` 只能经显式规范修订。源课件 PPT/PDF/录音保存在授权的云盘或受控目录，索引location以项目根目录为基准。本课小体量授权资料可放在materials/并按用户选择同步；大体量或仅本地资料放source-files/。用户已接受本仓库现有资料与个人学习记录公开，其他资料不得据此未经授权公开。lesson-tutor内的同步子流程只保护、比较和传输既有记录，不生成教学判断或扩大各教学角色职责。

## 2. 文件格式约定

- 全部使用 UTF-8、LF 换行，YAML 采用空格缩进；标识符用英文字母、数字、`_` 和 `-`。
- 所有机器维护的 YAML 顶层包含 `schema_version: '1.0'`、`course_id`（跨课程的 `student-profile.yaml` 例外）。
- `course_id` 如 `rl`；`lesson_id` 如 `L05`；`unit_id` 如 `U03`；`step_id` 如 `S02`；`concept_id` 如 `td-error`。ID 一经引用，不随标题翻译而改变。
- 标题、解释、问题和总结**用中文**；技术术语首次出现可加标准英文。
- 若时间用于排序/审计，使用带时区的 ISO 8601 字符串，如 `2026-11-16T19:00:00+08:00`；未知日期用 `null`，不要臆造。
- `status`、`mode`、`mastery_level` 等**枚举值**必须使用本规范中的英文项。
- 对于无法验证的来源，使用空 `source_refs: []` 加 `source_status: unverified`；不可编造页码。

## 3. 引用与证据统一形式

### 3.1 课件来源

```yaml
source_id: lec05-slides
source_kind: slide            # slide | pdf_page | section | lab | web
locator: 10                  # 与 source_kind 对应的页/张；不得超界
note: 'TD Error 的定义'
```

`course.yaml` 的 `sources` 指定来源 ID、文件/云盘位置、可用性及版本指纹 `fingerprint`；对只有纸质或未知来源的内容，只标记 `unverified`。PPT slide 10 不一定是 PDF page 10，必须明确 `source_kind`。

### 3.2 判断证据

```yaml
type: observation              # source | inference | observation
ref: 'L05/U03/check-01'        # 学生具体回应、课件定位或逻辑分析 ID
summary: '能够正确解释 TD 目标与旧价值估计的差'
```

课程事实（`source`）、模型推断（`inference`）、学生表现（`observation`）不能混写。大 AI 的知识依赖推断应提供简短理由；掌握状态升级必须有 `observation` 或真实作业/测试证据。

## 4. 权威数据字段（简要表）

| 文件 | 必需字段 | 谁修改 | 何时修改 |
|---|---|---|---|
| `student-profile.yaml` | `schema_version`, `preferences`, `self_reported_background` | 小 AI、用户确认 | 偏好或稳定背景发生变化时 |
| `course.yaml` | `schema_version`, `course_id`, `title`, `sources`, `lessons` | 大 AI | 课程初始化/来源修改 |
| `course-map.md` | 目标、课程知识树、重点/难点、关系、课时索引、依据、待核查事项 | 大 AI | 初始化/全局反馈被接受 |
| `student-progress.yaml` | `schema_version`, `course_id`, `concepts`, `lessons` | 小 AI | 有新的理解证据或阶段完成时 |
| `review-queue.yaml` | `schema_version`, `course_id`, `items` | 小 AI | 需复习/完成复习 |
| `global-feedback.yaml` | `schema_version`, `course_id`, `items` | 小 AI 提交，大 AI 审核 | 发现影响全局的问题 |
| `plan.yaml` | `schema_version`, `course_id`, `lesson_id`, `source_fingerprint`, `revision`, `units` | 小 AI | 新课/受影响资料变更 |
| `state.yaml` | `schema_version`, `course_id`, `lesson_id`, `revision`, `mode`, `current`, `return_stack`, `next_action` | 小 AI | 每轮实质教学后 |
| `summary.md` | 主线、核心知识、来源、学生表现、未解问题、复习/后续链接 | 小 AI | 课后总结/明确修订 |

### 4.1 `course.yaml` 来源与索引

每个 `sources[]` 至少有 `id`, `kind`, `title`, `location`, `fingerprint`, `available`；若知道总页/张数则记录 `count`。`fingerprint` 可以使用文件 SHA-256；未知时 `null`，不虚构。每个 `lessons[]` 至少有 `id`, `title`, `source_ids`, `status`。

### 4.2 `plan.yaml` 课时计划

- `revision` 正整数，每次实质修订递增。
- `source_fingerprint`：对本课相关来源版本的记录。来源发生变化时应检查计划有效性。
- `units[]` 每项：`id`, `title`, `objective`, `priority`（core/support/optional）, `concept_ids`, `source_refs`, `source_status`, `steps`。
- `steps[]`：`id`, `goal`, `approach`，可附 `checkpoint_id`；这里表示**教学阶段**，不是固定对话轮次。
- 可选：`examples[]`（`name`, `placement`=before/during/after, `purpose`, `source_refs`）；`anticipated_difficulties[]`；`bridges[]`（到后续单元/课时的伏笔）；`checkpoints[]`（`id`, `kind`, `prompt`, `expected_evidence`）；`lab_links[]`。
- **禁止**用虚构的课件页码填充 `source_refs`；来源尚未读取时保持未验证。

### 4.3 `state.yaml` 高频教学快照

- `revision`：每次成功写入 +1（并发检测的辅助值）；不能仅靠自增消除所有冲突，见运行协议。
- `mode`：`teaching` | `discussion` | `prerequisite_repair` | `checking` | `review` | `lab` | `paused` | `completed`。
- `current`：`unit_id`, `step_id`, `objective`；尚未开始可为 `null`。
- `return_stack[]`：每项保存 `unit_id`, `step_id`, `next_action`，用于暂停/恢复主线。
- `pending_checkpoint`：上轮问题/预期回答的 ID，或者 `null`。
- `open_questions[]`：有价值但未解决的问题（尽量短，并可指向复习队列）。
- `next_action`：下一次应具体做什么，**不能只写“继续学习”**。
- `last_checkpoint_at`：实际写入时间，未知用 `null`。

### 4.4 `student-progress.yaml` 学生掌握证据

- `concepts[]`：`id`, `teaching_status`（not_taught/in_progress/taught）, `mastery_level`（unseen/exposed/explained/applied/transferred）, `evidence[]`, `difficulties[]`。
- `lessons[]`：`id`, `status`（not_started/in_progress/taught/review_needed）, `completed_unit_ids[]`。
- **不能**仅因为 `teaching_status=taught` 就升级 `mastery_level`；必须看证据，允许回退和延后复习。

### 4.5 `review-queue.yaml` 复习队列

每项包含 `id`, `concept_id`, `reason`, `prompt_type`, `status`（pending/done/snoozed）, `due_at`（可为 `null`）, `evidence_refs[]`。到期不代表强制打断主线；可在相关课程自然节点安排。

### 4.6 `global-feedback.yaml` 全局改进反馈

每项包含 `id`, `raised_by_lesson`, `type`, `severity`（low/medium/high）, `description`, `evidence_refs[]`, `suggested_action`, `status`（pending/accepted/rejected）。只有大 AI 或授权维护者可将 `status` 改为 accepted/rejected 并修订全局文档。

## 5. 版本控制与一致性

- **单一事实来源（Single Source of Truth）**：教学步骤在 `plan.yaml`，当前位置在 `state.yaml`，掌握程度在 `student-progress.yaml`；不要在多个文件维护同一份可变状态。
- `course.yaml` 来源清单是有效文件版本的依据；`plan.yaml` 的 `source_fingerprint` 与之不符时标记需复核，避免引用过期页码。
- 更新前获取最新版本，写入后验证并提交；并发修改冲突时合并有效变更、重新校验，不能强行覆盖。
- Git 保存重要版本历史；**禁止每轮无上限追加全文聊天记录**。高频快照覆盖，关键事件进摘要/复习队列。大课结束后压缩历史但保留未解决问题与证据。
- 同步失败时可以在当前会话继续，但必须告知保存失败，不得声称已经跨设备同步。

## 6. 推荐大小（软目标、非限制）

- `state.yaml`：目标 ≤ 2 KB，超过时先归并重复问题、移出已解决详情。
- `plan.yaml`：根据课程内容允许数 KB～数十 KB，不为节省字数遗漏来源、关键例子和单元。
- `student-progress.yaml`：只存证据摘要及引用，不存全部互动逐字稿。
- `course-map.md`：优先用结构和简表，复杂知识关系可按模块拆文件，但不要一开始过度拆分。

## 7. 示例文件与可执行验证

请查看仓库中的 `tests/fixtures/courses/rl-demo/`：**全部为虚构结构示例，并非用户老师的真实课件或页码**。`scripts/validate.py` 对 YAML 结构、交叉 ID 和状态引用提供基础检查；其成功不代表教学内容经科学审查。

## 8. 最小版本执行约定（2026-11-17，兼容1.0）

- 开发工具 `scripts/course.py init` 创建新课程的空数据容器；不预建所有课时计划，不产生学生表现。来源登记属于Planner的资料准备，学生文件的后续更新仍属于Tutor。
- 新课程索引中课时 `status` 使用 `draft`（待整理）或 `planned`（已登记/规划），不随学生答题改变。实际学习状态以 `student-progress.yaml` 为准；兼容既有索引中的 `not_started/in_progress/taught/review_needed/completed`。学生进度显示已启动时，即使索引仍为planned也必须有合法plan/state。
- 计划的 `source_fingerprint` 优先使用 `{source_id: fingerprint}` 映射；兼容单来源字符串。没有已知来源版本的演示计划允许null。已知版本与计划不符必须复核。
- `state.plan_revision` 必须等于计划的revision。新建状态revision从0开始，`save-state`成功保存后加1；候选文件保留读到的旧revision。
- 来源定位的 `verified` 仅表示相应位置已核验，不表示课件中的所有科学论断已审定。较高掌握层级要求具备有效 `observation` 字段的证据；程序只能检查形式，不能证明证据真实或充分。
- 正式课程只放在 `courses/<course_id>/`。虚构数据放tests/fixtures/，不供正常课程选择；过期的未使用单课试点已移除。课程关系继续使用Markdown，不增加独立图谱服务。
- 单纯移动资料时更新来源location及文本路径引用；文件字节未变则保留fingerprint。本课plan/state的ID、revision、检查点与学生掌握证据不因目录迁移重置。
