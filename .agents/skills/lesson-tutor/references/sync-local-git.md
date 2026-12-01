# 本地或云端真实 Git 工作区

GitHub 连接不能直接代替本地 Git 的 SSH/HTTPS 认证。先使用已有凭据，认证不可用时说明；不要因此丢弃本地提交或改写成另一套无父子关系的远程提交。

## 检查与保护

在目标仓库执行，检查实际结果后再决定下一步：

```bash
git status --short --branch
git remote
git branch -vv
git diff --stat
git diff --cached --stat
git fetch origin
```

需要远程地址时只在内部解析连接信息，展示前去除可能嵌入的凭据，不直接输出未经检查的 remote -v。记录本端 HEAD、最新目标远程引用、相关分支及受影响课程；远程跟踪信息未 fetch 不能当作最新远程。

- 已有 merge/rebase/cherry-pick 冲突时先报告并处理当前操作，不嵌套启动新的合并，也不自动 abort 用户原来的操作。
- 非目标分支、detached HEAD 或不同课程的无关改动都要先识别，不直接 checkout main 覆盖当前任务。
- 提交并推送/双向同步：只暂存本次授权的路径，检查暂存 diff 后提交；不可混入已有无关暂存项。没有变化则跳过 commit。
- 仅拉取且有未提交改动：可以先在原分支用当前 HEAD 创建唯一的本地保护分支，再仅提交本次明确范围的快照；不推送保护分支。无法完整保护或存在混合暂存内容时先报告，不能靠 reset/clean 或静默 stash 腾空目录。
- 合并前确认本次工作区已受保护，记录原 HEAD；必要时创建 `backup/sync-<唯一标识>` 本地引用。该引用只保护提交，未跟踪文件仍须单独保存。优先保留原工作区并在临时副本/worktree准备候选，避免覆盖其他任务。

## 比较与合并

下面的 main 是默认示例，用已确认的目标分支替换；只比较当前任务确实相关的来源分支：

```bash
git rev-list --left-right --count HEAD...origin/main
git log --oneline --left-right HEAD...origin/main
git merge-base HEAD origin/main
git diff --stat HEAD origin/main
```

双方均有新增提交时，对比共同祖先到双方的相关文件，执行 sync.md 中的教学语义核对。远程有其他新分支时检查其提交/PR与本次任务的关系，不批量合入 main。

- 仅远程领先且工作区干净：`git merge --ff-only origin/main`。
- 已有双方独有提交、来源与目标明确且已完成语义核对：在受保护的目标工作区用 `git merge --no-commit <来源引用>` 准备候选；检查实际变更、校验后创建合并提交。不要直接把来源文件复制到目标并伪装为已保留双方历史。
- 如有文本/语义冲突，保留原提交与必要的未提交快照，展示路径和两端内容摘要，等待用户确认；不自动将整个文件选为 ours/theirs。用户的其他工作不能因为本同步流程的合并失败而丢失。

普通拉取通常只更新当前本地目标分支；如果当前工作在云端任务分支，报告目标分支状态，不假装 main 同时更新。用户要求双向同步/合并到 main 且目标明确时，才把已核验的候选整合进 main。

## 推送与读回

校验候选课程与 diff，确认没有意外删除或忽略资料；只推送明确的来源到明确的目标，例如当前就在 main 时：

```bash
git diff --check
git diff --cached --check
git push origin main
git ls-remote origin refs/heads/main
```

不要将任意当前分支用 HEAD:main 推送，也不要 push --all/--mirror。用户指定推送工作分支时推送该分支，明确 main 尚未更新。

遇到非快进拒绝，fetch 后重新执行祖先、文件与教学语义比较，再在授权内整合，至多重试一次；不得追加 --force。读回远程 SHA，应等于预期提交或能证明已包含本次提交，方可报告成功。后续收到新远程更新不等于本次更新丢失。
