---
name: code-team
description: 半自动多模型协同编排（优先通过 Cindy cindy_orca 跨模型：group/fast 侦察 + gemini-4-neon 审查 + code/developer 实现 + code/leader 拍板；不支持 Orca 时降级到 Pi subagent）。仅当用户主动提及 code-team、多模型协同、多模型评审、盲审方案、让人看文案/交互、派模型写后端/做代码审查，或显式调用本 skill 时使用；平时不要静默自动触发。
---

# code-team · 多模型协同编排（Cindy Orca 优先，Pi 降级）

> **触发边界**：必须由用户主动提及 `code-team`、多模型协同/盲审/跨模型派活，或显式调用本 skill 才执行。普通日常任务直接由主控完成，不静默拉起 Worker。

## 1. 角色与「引擎 ↔ 模型」硬绑定

所有跨模型派活统一通过 **`cindy_orca`** 完成（适用于 Claude Code / Codex / Pi 任意主控会话），并严格遵守以下引擎与模型绑定，**禁止混用引擎**。角色按成本分层：侦察走通用 `group/fast`，其余三个走 coding routing group：

| 角色 | 职责 | 固定 `agent` | 目标 `model` | `provider_id` | `effort` 档位 | `role` |
|---|---|---|---|---|---|---|
| **Scout（侦察兵）** | 多症状并行定位：根因、调用链、涉及 `文件:行号`、v1 对照（一律只读，不改文件） | `codex`（或 `pi`） | `group/fast` | 省略 | `high`（只支持 low/high/max） | `scout` / `planner` |
| **Leader（大脑/主控）** | 对话沟通、拆解任务、前端视觉、汇总拍板、审 diff、跑测试、验收交付 | `claude-code` | `group/code-leader` | 省略 | `medium` | 主会话；需补位时 `role: "leader"` |
| **Reviewer（军师 & 审查官）** | 大方案独立盲审、UI 文案与交互润色、严格代码审查（一律只读，禁止改文件） | `acp`（Antigravity 插件引擎） | `gemini-4-neon`（`provider_id: acp-plugin:_root__cindy-antigravity-acp:agy`） | 必填插件 `provider_id` | **`high`**；高风险审查升 `xhigh` | `reviewer` / `planner` |
| **Developer（重装兵）** | 成块后端/算法/数据处理实现、性能优化 | `codex` | `group/code-developer` | 省略 | `high` | `developer` |

- 引擎只决定执行壳：`group/*` 由 Magpie 路由；Reviewer 走 **Antigravity 的 ACP 插件引擎**（`agent: "acp"`，`model: "gemini-4-neon"`，必须带插件 `provider_id`），**不是** Magpie 里那个 `remote-magpie/agy-cli/gemini-4-neon`（那条在 VPS-Mgpie 上被 `switch-only` 挡着，必返 404）。
- 要真正的交叉验证就换引擎派第二份（`acp` 的 gemini-4-neon ↔ `codex` 的 `superzode/gpt-6.2-sol`），而不是让同一个模型评两遍。
- **Reviewer 默认跑本机**：不传 `execution_device_id`，`file_access = lead_working_directory`，能直接读仓库和 diff，不需要把文件内容贴进任务。插件装在哪台由用户控制；本机没装时才考虑 `execution_device_id` 指向另一台（那台 `file_access = other_computer`，输入必须改成文本）。
- **成本分三档**：`group/fast` 最便宜（$）；`gemini-4-neon`（Reviewer）与 `group/code-developer` 中档（$$）；`group/code-leader` 最贵（$$$）。**调查用 fast、写代码用 developer、审查用 reviewer、定调才用 leader**——不要让主控的高价模型去干 grep 的活，也别把 leader 当执行体。

### provider_id 一律不传（跨设备硬约束）

创建 Worker 时**不要传 `provider_id`**，让 host 自己解析已连接的 Magpie 连接（本机实测解析为 `magpie-956546c1`）。原因：`provider_id` 是「每台电脑本地的连接 id」，跨设备照抄必然失效。

- 显式传入未在本机连接的 id（含 `list_available_models` 返回的 `provider_id`）会直接返 `PROVIDER_ROUTE_UNAVAILABLE`，本机实测两个旧 id 都失败。
- 只有 host 返回 `NO_PROVIDER_FOR_AGENT` 时，才用 `list_model_providers` 找出本机已连接且 `agents` 含目标引擎的 Magpie provider，显式传入。

### 失败时的回退

实测（2026-12-01）：本机装 `cindy-antigravity-acp` 后，`agent: "acp"` + `gemini-4-neon` + `effort: high` 本机跑通，能直接读本地文件（实测读工作区文件并回显首行，约 40 秒完成）；本地 `list_available_models(agent: "acp")` 返回 `provider_id: acp-plugin:_root__cindy-antigravity-acp:agy`、`available: true`，模型含 gemini-4-neon / carbon / hydrogen、claude-opus-5-5 / sonnet-5-5、三个 orchestrator。同一时刻 Magpie 的 `remote-magpie/agy-cli/gemini-4-neon` 返 404（VPS-Mgpie 那台 `switch-only agy-cli` 是 on）。`group/code-leader`（claude-code）约 6 秒、`group/code-developer`（codex）约 3 秒、`group/fast` 约 3.5 秒。

Reviewer 的两种失败要分开处理：

1. **ACP 引擎不可用**（`list_available_models(agent: "acp")` 里没有 `Antigravity`，或 `available=false`）→ 换 `codex` + `superzode/gpt-6.2-sol`（同样本机可读文件）。
2. **模型侧报错/超时**（agy 版本不够时会无输出重试到约 3 分钟）→ **不要等满**，超过 60 秒无输出直接换档：`superzode/gpt-6.2-sol`（`codex`）或 `remote-magpie/claude/claude-sonnet-5-5`（`claude-code`）。

开工前用 `list_available_models(agent: "acp")` 确认插件引擎还在、`available=true`，别再靠记忆里的 id 硬派。

其余角色换档顺序：

1. Developer → `superzode/gpt-6.2-sol`。
2. Scout → `deepseek/deepseek-flash` 或 `superzode/deepseek-v4.1-flash`（便宜且快）。
3. Leader → `remote-magpie/claude/claude-opus-5-5`。

若回报 403「model ... is set not to be served by any account」，先重派一次（常能命中可用账号），仍失败再沿上面顺序换档；同一档不要反复试超过两次，每次回退都要在汇报里说明。

**诚实透出**：汇总结果时标明本次实际命中的 `agent`、`model`（或回退到的具体模型）与 `effort` 档位；若发生回退，一句话说明。

---

## 2. 调度优先级与派活前必做三步

**调度优先级**：优先使用 **`cindy_orca`**（严格按第 1 节引擎绑定派发）；仅当当前会话不支持 `cindy_orca` 时，降级到 **Pi 原生 `subagent`**。

1. **前置报备（强制）**：用户显式输入 `/code-team` 或点名多模型协同时，开工前先用 2–3 行告知用户本次分工计划（走 Orca 还是降级到 Pi `subagent`、派谁、用哪个引擎+模型、做什么）；如果命中止损门槛决定不派活，也必须明说原因，禁止静默单干。
2. **优先启动 Orca Team，不支持则降级 Pi**：
   - 先尝试 `cindy_orca.start_team`（返回 `ALREADY_ENABLED` 直接继续）。
   - 若环境无 `cindy_orca` 或返回 `LEAD_NOT_SUPPORTED` / `WORKER_CANNOT_NEST`：
     - **降级路径（Pi `subagent`）**：若当前会话具备 Pi 的 `subagent` 工具，先查 `subagent(action: "capabilities")` 确认可用模型与 `modelProviders`，按第 1 节目标模型改用 `subagent` 派活（`context: "fresh"`，`agent: "planner" | "reviewer" | "worker"`，`thinking` 对应第 1 节 `effort`），并在汇报中一句话说明「已从 `cindy_orca` 降级为 Pi `subagent`」。
     - **兜底提示**：若既不支持 `cindy_orca` 也没有 Pi `subagent`，**第一时间如实告知用户**当前会话无法跨模型调度，请用户确认是否单控继续，不要静默跳过。
3. **创建 Worker / 子任务纪律**：
   - 走 `cindy_orca` 时：创建 1 个 Worker 用 `cindy_orca.create_worker`；**一次需要 2 个及以上 Worker 必须用 `cindy_orca.create_workers`**（不要并行或连续多次调 `create_worker`）；**禁止轮询 `worker_status`**，等 Worker 自动回报；任务收口后按需 `archive_worker` 或 `end_team` 清理。
   - 降级到 Pi `subagent` 时：并行多角色可用 `tasks: [...]` 一次扇出，同样遵守各剧本的只读/契约/单测红线。
   - 每个任务正文必须自包含：写清目标、背景、文件绝对路径、边界和交付格式。

---

## 3. 五个标准剧本

### 剧本 0：多症状并行侦察（Scout on group/fast）

适用：一次报来 3 个以上互不相关的问题（多 bug、多页面异常），根因不明，需要先定位文件和调用链。

1. **先分诊，只派真需要查的**：读代码十来分钟就能判断的、或本质是产品取舍的（流程要不要简化、要不要加协议字段、要不要改安全规则），不派 Scout——主控直接给结论，把待拍板项单独列出。尤其别为了「看起来在并行」而把取舍类问题派成调查任务。
2. **一个症状一个 Scout**，用 `create_workers` 一次扇出：
   - `agent: "codex"`，`model: "group/fast"`，`effort: "high"`，`role: "scout"`，`label` 按症状命名（如 `scout-wallpaper`、`scout-mouse`）
3. `initial_task` 必须包含四件事：
   - 仓库绝对路径 + v2/v1 两套代码各自的位置；
   - **只读**：禁止改文件、禁止 `git commit` / `git push` / `git checkout`；
   - 要回答什么：根因、涉及 `文件:行号`、v1 是怎么实现的；
   - 拿不准的判断必须标「推测」，禁止编造验证结果。
4. **主控不阻塞**：Scout 跑的同时自己读关键入口、写能写的那部分代码、跑编译；结果回来逐条核实再改，与代码冲突的以代码为准。
5. Scout 的结论只用来定位，**不要直接把它的建议当成方案**；需要方案时走剧本 A。

### 剧本 A：大方案独立盲审（Reviewer，可选双引擎叠加）

适用：架构选型、数据模型设计、跨模块改造、长期技术方案。

1. **严格盲审**：通过 `cindy_orca` 派 Reviewer：
   - `agent: "acp"`，`provider_id: "acp-plugin:_root__cindy-antigravity-acp:agy"`，`model: "gemini-4-neon"`，`effort: "high"`，`role: "planner"`，`label: "review-plan"`。不传 `execution_device_id`，让它跑本机、直接读代码。
   - **只传用户的原话、必要背景和代码绝对路径，绝不传主控自己的草稿或倾向。**
   - 在 `initial_task` 中明确要求：**只读不改文件**，且把不确定的判断显式标注为「推测」。
2. 若方案涉及复杂后端/高风险数据链路，用 `create_workers` 一次并行拉起两份盲审：`acp` + `gemini-4-neon`（`effort: "high"`, `label: "review-gemini"`）与 `codex` + `superzode/gpt-6.2-sol`（`effort: "high"`, `label: "review-gpt"`），两份都默认本机可读代码，拿到两个独立视角。
3. **主控核实并合并**：
   - 先用代码和真实状态核实 Worker 标「推测」的点，过滤幻觉。
   - 按以下结构输出给用户拍板：
     - **结论与推荐方案**
     - **多方共识**
     - **采纳的建议**（标明来源模型与引擎）
     - **未采纳的建议及理由**
     - **分歧点（需你拍板）**

### 剧本 B：UI 文案与交互顾问（Reviewer）

适用：新页面、空状态、错误提示、引导流程、复杂交互文案（只改几个字的小调整不派）。

1. 主控先完成界面与初版文案。
2. 派发 Reviewer 顾问：
   - `agent: "acp"`，`provider_id: "acp-plugin:_root__cindy-antigravity-acp:agy"`，`model: "gemini-4-neon"`，`effort: "high"`，`role: "reviewer"`，`label: "review-copy"`
   - `initial_task` 明确只读不改文件，并提供三要素：**目标用户是谁**、**这页要帮用户完成什么**、**当前文案与交互**。
3. 主控对照真实功能核实（剔除不存在的功能承诺或过度发挥）后采纳并落地。

### 剧本 C：独立模块实现（Developer）

适用：**接口已定死、与前端页面解耦的成块后端/算法/数据处理/性能优化**。

1. 派发 Developer 重装兵：
   - `agent: "codex"`，`model: "group/code-developer"`，`effort: "high"`，`role: "developer"`，`label: "dev-worker"`
   - 若需要隔离改动目录，显式传 `working_dir` 或 `new_worktree: {}`。
2. `initial_task` 必须包含四项契约：
   - **范围**：精确到绝对路径与文件，明确不可触碰的区域；
   - **接口契约**：输入输出类型、错误码、不变量；
   - **验收标准**：需通过的测试/命令/边界条件；
   - **硬禁令**：禁止 `git commit` / `git push`、禁止私自装新依赖、禁止擅改约定接口；**禁止过度单测**：简单任务和小修复不写单测，仅大型项目、后端链路改造或数据库变更才补单测。
3. **主控收口**：Worker 回报后，主控必须亲自审查 `git diff`、运行必要验证，确认无误再汇报交付。

### 剧本 D：分层代码审查（Reviewer）

适用：PR/MR 审查、复杂改动自检、批量/高风险 Review 修复后复审、上线前把关。

1. 派发 Reviewer 审查官：
   - `agent: "acp"`，`provider_id: "acp-plugin:_root__cindy-antigravity-acp:agy"`，`model: "gemini-4-neon"`，`effort: "high"`，`role: "reviewer"`，`label: "review-code"`（默认本机，能直接读仓库）。
   - **档位分级**：
     - 常规改动：`effort: "high"`
     - 高风险域（资金/账务、权限/鉴权、域守卫、登录、对外发消息、写生产或飞书数据）：`effort: "xhigh"`
2. `initial_task` 明确只读不改文件，要求按 `Blocker / Major / Minor` 输出，每条必须附 `文件路径:行号`、根因与修复建议；**审查时不因简单任务/小修复缺少新增单测而阻断，仅对大型项目、后端链路改造或数据库变更要求单测覆盖**。
3. 主控逐条核实（剔除误报），亲自完成修复与复验。

---

## 4. 止损门槛（以下情况不派 Worker，主控直接干，但显式 `/code-team` 时须先说明）

- 几十行以内的小改动、修单个 Bug、单条轻微 Review 意见；
  - **例外**：多项联动 Review 修复，或涉及权限/鉴权/域守卫/核心数据链路的高风险修复，主控改完后默认触发 **剧本 D（Reviewer `high`/`xhigh`）** 复审 diff。
- 需要和前端页面来回联调对接口的功能；
- 只改几个字的文案微调；
- 同一次改动里不要让多个 Worker 写同一批文件，也不要让 Worker 和主控并发抢 `ego-browser`。

---

## 5. 派活纪律（踩过的坑，按此执行）

- **模型与活对齐**：定位/搜调用链用 `group/fast`；实现用 `code/developer`；审查用 Reviewer（`gemini-4-neon`）；只有需要拍板、写方案、定视觉才用 `code/leader`。
- **审查必须落在最终 diff 上**：只审一次不够。审查回报后若又改动了逻辑——尤其是输入捕获、光标/权限、并发、协议字段、持久化——必须再派一次复审，只让它看新增的那部分 diff；只改注释或文案则不用。
- **别在改动写到一半时派审查**：等这一批改动落盘、能编译，再派 Reviewer；否则审的是中间态，等于白审。
- **只读靠机制不靠嘴**：Worker 默认 `bypassPermissions`，`initial_task` 里写 READ-ONLY 只是约定。派调查/审查时明确禁止写操作，收到回报后核对其是否出现过 `Write` / `Edit` / `git commit`。
- **批量编译**：改完一批再 build，不要改一处编译一次；编译慢就放后台跑，别干等。
- **并发边界**：调查类 Worker 可以同时读同一仓库；实现类绝不并发写同一批文件。
- **结果要核实**：Scout/Reviewer 标「推测」的每一条，都用代码或真实运行状态对一遍再采信。
