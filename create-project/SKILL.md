---
name: create-project
description: 管理 ~/Projects 下的多仓项目工作区（创建工作区、添加/移除项目仓库、统一单 worktree 规范、安全删除工作区）。当用户要求「创建工作区」「给某个项目/SC 建工作区」「往工作区加/移除仓库」「删除/清理工作区」或显式调用 create-project 时使用。
---

# create-project · 多仓工作区全生命周期管理

统一管理 `~/Projects` 下的多仓开发工作区，覆盖 **创建、添加/移除仓库、单 worktree 纪律、子项目独立规范、安全删除** 五个环节。

---

## 1. 命名与目录规范（硬约束）

- **工作区根目录**：统一放在 `~/Projects/prj<YYYYMMDD>-<feature>/`（全英文小写 + 连字符，如 `~/Projects/prj20261130-appointment/`）。
- **分支命名**：
  - 新开工作区统一分支名：`feat/prj<YYYYMMDD>-<feature>`（与工作区目录名一致，带 `feat/` 前缀）。
  - 从已有发布/CD 项目导入时：若某仓库已绑定在研分支，默认沿用已有分支；需要统一新开时再切 `feat/prj<YYYYMMDD>-<feature>`。
  - 合并分支（如确需创建）：一律用 `feat/merge-<topic>`，禁止 `merge/xxx` 前缀。
- **Worktree 路径（单仓单 worktree）**：
  - 固定路径：`~/Projects/prj<YYYYMMDD>-<feature>/worktrees/<repo>`。
  - **禁止再派发新 worktree**：工作区内每个仓库有且仅有这 1 个 worktree；后续所有子任务、修 Bug、联调、切分支都在该目录内完成，**禁止**再执行 `git worktree add` 或用 `new_worktree` 另开副本。
- **主克隆保护**：`~/workspace/<repo>`（及 `repos/<repo>` 软链目标）仅作只读参照与 git 对象库，**禁止**在主克隆里切分支或提交。

### 标准目录结构

```text
~/Projects/prj<YYYYMMDD>-<feature>/
├── AGENTS.md              # 工作区口径、仓库清单、单 worktree 与子项目规范硬规矩
├── docs/
│   └── 01-baseline.md     # 环境 / 分支 / 提交基线快照
├── repos/                 # 指向本机源仓的符号链接（只读参照）
├── worktrees/             # 各仓唯一开发入口：worktrees/<repo>
└── scripts/
    └── status.sh          # 各仓 worktree vs 远端分支头只读核对脚本
```

---

## 2. 创建工作区（Create）

0. **先判断用户给了什么**（不要一上来就查发布平台）：

   | 用户给的 | 直接做什么 |
   | --- | --- |
   | 持续交付 / 发布平台项目链接或 ID | 这时才查，走下面第 1 条 |
   | 只说功能名或需求名（如「应用支持 X 首页」） | **直接按功能名建工作区**：`prj<YYYYMMDD>-<feature>`；仓库清单按该功能涉及的链路自己判断，交付时逐个说明为什么进来、可增删 |
   | 明确列了仓库清单 | 按清单建，不再推断 |

   - 用户没给发布目标时，**禁止**去查持续交付 / 发布平台的项目列表，也**禁止**为了找目标项目去翻仓库或全盘搜索。
   - 没有发布目标时，`AGENTS.md` 里直接写「发布目标待定：先本地改 + 真实环境验证，发布时再定」。
   - 仓库清单不确定也不要停下来问：按最可能的链路先建（worktree 随时可移除），把判断依据和可调整项写进交付。

1. **确定工作区名与仓库清单**：
   - 命名：`prj<YYYYMMDD>-<feature>`（英文）。
   - 若用户提供了持续交付/发布平台项目链接或 ID：使用对应的平台 CLI/工具查询项目详情、应用清单、分支、Commit 与 Git 仓库地址。
   - 若用户手动指定仓库列表：确认每个仓的源仓路径、目标分支（默认 `feat/prj<YYYYMMDD>-<feature>`，基于 `origin/master`）。
2. **定位本机源仓**：
   - 优先复用 `~/workspace/<repo>`；若本机不存在，先 `git clone <git_url> ~/workspace/<repo>`。
   - 在 `<workspace>/repos/<repo>` 建立软链指向源仓。
3. **创建唯一 worktree**：
   - 先 `git -C <src> fetch origin <branch>`（新分支则 `fetch origin master`）。
   - 在 `<workspace>/worktrees/<repo>` 创建 worktree：
     - 远端已有分支：`git -C <src> worktree add -b <branch> <wt> origin/<branch>`（本地分支已存在则省略 `-b`）；
     - 需新建分支：`git -C <src> worktree add -b feat/prj<YYYYMMDD>-<feature> <wt> origin/master`；
     - 若目标分支已被其它工作区的 worktree 占用，不要强抢，先 `--detach` 检出并在汇报中明确说明占用路径。
4. **生成工作区文件**：
   - `AGENTS.md`：必须包含下方「第 4 节：写入工作区 AGENTS.md 的必备硬规矩」、环境真值、仓库与分支清单、常用命令。
   - `docs/01-baseline.md`：记录采集时间、完整仓库/分支/Commit/源仓映射。
   - `scripts/status.sh`：用 `git ls-remote origin refs/heads/<branch>` 对比 `git rev-parse --short=9 HEAD`（不看浅克隆 ahead/behind），创建后实跑一次确认状态。
5. **注册到宿主项目列表（如支持）**：
   - 如当前环境支持项目管理工具（例如 Cindy `create_project`），注册工作区目录与易读名称，并回读确认。

---

## 3. 添加 / 移除项目仓库（Add / Remove Repo）

### 添加仓库到已有工作区
1. 检查 `<workspace>/worktrees/<repo>` 是否已存在；若已存在则直接复用，不重复建。
2. 定位源仓（缺失则 clone 到 `~/workspace/<repo>`），在 `repos/<repo>` 建软链。
3. 按工作区约定分支（默认 `feat/prj<YYYYMMDD>-<feature>` 或用户指定分支）创建 `<workspace>/worktrees/<repo>`。
4. 同步更新工作区 `AGENTS.md`、`docs/01-baseline.md` 和 `scripts/status.sh`，跑一次 `bash scripts/status.sh` 核验。

### 从工作区移除单个仓库
1. **先做安全检查**（目标目录 `<wt>`）：
   ```bash
   git -C "<wt>" fetch origin master --quiet
   git -C "<wt>" status --porcelain
   git -C "<wt>" merge-base --is-ancestor HEAD origin/master && echo MERGED || echo NOT_MERGED
   ```
2. **分流**：
   - 工作区干净 **且** 已合入 `origin/master` → 直接移除；
   - 存在未提交改动、未跟踪文件、或尚未合入 `origin/master` → 列出具体状态，**必须得到用户明确同意**后再执行移除。
3. **执行移除**：
   - `git -C <src> worktree remove [--force] <wt>` + `git -C <src> worktree prune`
   - 删除 `repos/<repo>` 软链；
   - 从 `AGENTS.md` 活跃清单与 `scripts/status.sh` 中移除该仓（历史文档留痕不删）。

---

## 4. 写入每个工作区 `AGENTS.md` 的必备硬规矩

创建工作区时，必须将以下条款原样写入该工作区的 `AGENTS.md`：

1. **单 Worktree 纪律**：本工作区每个仓库仅使用 `worktrees/<repo>` 这唯一一个 worktree；后续所有子任务、修复、联调、切分支均在此 worktree 内解决，**禁止**再为子任务新开或派发新的 worktree。
2. **严格遵守子项目独立规范**：在 `worktrees/<repo>` 中开发前，**必须先阅读该仓库自身的 `AGENTS.md` 和 `README.md`**（及其中引用的开发/构建/测试/提交流程文档），每个仓库独立遵守自己的规范，不得跨仓混用或跳过。
3. **不动主克隆**：`~/workspace/<repo>` 与 `repos/` 软链只作参照，禁止直接在其中切分支或提交。
4. **分支与状态核对**：新功能分支统一 `feat/prj<YYYYMMDD>-<feature>`，合并分支统一 `feat/merge-<topic>`；判断本地与远端新旧一律用 `git ls-remote` 比对 `rev-parse`（不看浅克隆 ahead/behind）。
5. **不擅自合 master / 不擅自推送发布**：改完代码先核对 diff 与必要验证，按需提交后再发布。

---

## 5. 删除工作区（Delete）

删除工作区的核心是 **清理 git worktree，默认保留工作文档文件**。

### 第一步：逐仓检查是否干净且已合入 `master`
遍历 `<workspace>/worktrees/*` 中每个目录，逐个执行：
```bash
git -C "<wt>" fetch origin master --quiet
dirty=$(git -C "<wt>" status --porcelain)
branch=$(git -C "<wt>" rev-parse --abbrev-ref HEAD)
head=$(git -C "<wt>" rev-parse --short=9 HEAD)
if git -C "<wt>" merge-base --is-ancestor HEAD origin/master 2>/dev/null; then
  merged="YES"
else
  merged="NO"
fi
```
同时检查是否有未推送到远端同名分支的提交（`git ls-remote origin refs/heads/<branch>` 对比 `HEAD`）。输出逐仓检查表（仓名 / 当前分支 / HEAD / 工作区干净 / 已合入 master / 未推送状态）。

### 第二步：安全门槛判定
- **全部 worktree 均干净（`dirty` 为空）且均已合入 `origin/master`（`merged=YES`）**：
  → **可直接执行删除**。
- **任意一个 worktree 存在未合入 `origin/master`、有未推送提交、或有未提交/未跟踪改动**：
  → **立即停下**，向用户展示未合入/脏改动清单，**必须取得用户明确同意**后才能继续删除（切勿自行 `--force`）。

### 第三步：执行删除（默认保留工作文档）
1. 逐仓执行：
   ```bash
   git -C "<src_repo>" worktree remove [--force] "<workspace>/worktrees/<repo>"
   git -C "<src_repo>" worktree prune
   ```
   确认 `git -C "<src_repo>" worktree list` 中不再包含该路径。
2. 清理 `<workspace>/repos/*` 软链（只删符号链接，绝不删源仓）。
3. **保留工作文档文件**：默认**保留** `<workspace>/` 目录及 `AGENTS.md`、`docs/`、`artifacts/`、`scripts/` 等全部文档文件；不要执行 `rm -rf <workspace>`（除非用户额外明确要求连同文档一并物理删除）。
4. 在 `<workspace>/AGENTS.md` 页首追加一行归档标记（如 `> **已清理（YYYY-MM-DD）**：所有 worktree 已移除，保留工作文档归档。`）。
5. 如用户希望同时从宿主项目侧边栏移除入口（如 Cindy `remove_project`），同步执行（不删本地文档）。
