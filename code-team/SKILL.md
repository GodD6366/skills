---
name: code-team
description: 半自动多模型协同编排（优先通过 Cindy cindy_orca 跨模型：分诊 + 主控 Opus 5.5 + 并行 Worker Hydrogen + 独立 Critic Neon + Scribe 记忆；不支持 Orca 时降级到 Pi subagent）。含 harness 文件规范、任务图与三个改进循环（分钟级修复 / 每次会话沉淀教训 / 每周一次改一件）。仅当用户主动提及 code-team、多模型协同、多模型评审、盲审方案、让人看文案/交互、派模型写后端/做代码审查，或显式调用本 skill 时使用；平时不要静默自动触发。
---

# code-team · 自我改进的多模型团队

> **触发边界**：必须由用户主动提及 `code-team`、多模型协同/盲审/跨模型派活，或显式调用本 skill 才执行。普通日常任务由主控完成，不静默拉起 Worker。

核心主张：**模型变强靠厂商发版，团队变强靠每周的循环。** 每次运行都要留下东西——一条教训、一个分数、一条记录。第 4 周必须打赢第 1 周，而且不靠手改 prompt。

## 1. 座位

| 角色 | 职责 | `agent` | `model` | `provider_id` | `effort` | 成本 |
|---|---|---|---|---|---|---|
| **Lead** 主控 | 对话、拆解、写 brief、拍板、审 diff、验收 | `claude-code` | `group/code-leader`（Opus 5.5） | 省略 | `high` | 高 |
| **Router** 分诊 | 只判路径（提问 / 小修 / 功能），不解题 | `acp` | `gemini-4-neon` | 必填 | `low` | 低 |
| **Scout** 侦察 | 多症状并行定位，只读 | `codex` | `group/fast` | 省略 | `high` | 最低 |
| **Worker** 实现 | 一人一份 brief，干净上下文 | `acp` | `gemini-4-hydrogen` | 必填 | `medium` | 中 |
| **Critic** 审查 | 只读复查、重跑 proof、ACCEPT 或 REJECT 带编号 | `acp` | `gemini-4-neon` | 必填 | `high`（高风险 `xhigh`） | 中 |
| **Scribe** 记忆 | 只写 `team/` 下的教训与变更记录 | `codex` | `deepseek/deepseek-flash` | 省略 | `low` | 最低 |

AC 插件 `provider_id` 统一为 `acp-plugin:_root__cindy-antigravity-acp:agy`。

**三条硬绑定**

1. **Critic 必须和 Lead 不同模型**。同模型验同模型等于没验——不同权重才有不同盲区。Lead 是 Opus 5.5，所以 Critic 用 Neon。
2. **Lead 降级链**：`group/code-leader`（Opus 5.5）不可用（403 / not served / 超时）→ `acp` + `gemini-4-neon` + `high`。降级后**必须**把 Critic 换成 `claude-sonnet-5-5` 或 `codex` + `superzode/gpt-6.2-sol`，否则又变成同模型互审。
3. **`provider_id` 只给 `acp` 传**，其余角色一律省略——那是本机连接 id，跨设备照抄必返 `PROVIDER_ROUTE_UNAVAILABLE`。

**effort 纪律**

- 默认 `high`；`xhigh` 只在「高风险域 + 已验证收益」时用。`xhigh` 首 token 约 65 秒（`high` 约 35 秒），且实测有反例：同一模型 `high` 在复杂文档任务上反而打赢 `xhigh`。
- 循环会跑几百次，把贵的档位收在关键节点上。

**不要用** `remote-magpie/agy-cli/*`：那条挂在 VPS-Mgpie 上、被 `switch-only` 挡着，必返 404。同一个模型走 `acp` 插件引擎，两种完全不同的供给。

**本机实测（2026-12-01）**，四个座位都空跑过一遍拿到回执：`claude-code` + `group/code-leader` + `high` → `OK lead`；`acp` + `gemini-4-hydrogen` + `medium` → `OK hydrogen`；`acp` + `gemini-4-neon` + `low` → `OK neon-low`；`codex` + `deepseek/deepseek-flash` + `low` → `OK scribe`。Critic（`acp` + `gemini-4-neon` + `high`）另验过能直读本机文件并回显。

## 2. 调度前置（每次都要走）

1. **前置报备**：用户显式 `/code-team` 或点名协同，先用 2–3 行说清：走 Orca 还是降级 Pi、派几个、谁用什么引擎+模型、做什么。决定不派活也要说明原因。
2. **自检**：`cindy_orca` 可用时先 `list_available_models(agent: "acp")` 确认 `Antigravity` 引擎 `available: true` 且目标模型在列，别靠记忆里的 id 硬派。
3. **启动**：`start_team`（返回 `ALREADY_ENABLED` 直接继续）；1 个 Worker 用 `create_worker`，**2 个及以上必须用 `create_workers` 一次扇出**；**禁止轮询**，等自动回报；收口 `end_team`。
4. **降级**：无 `cindy_orca` 或 `LEAD_NOT_SUPPORTED` → Pi `subagent`（`context: "fresh"`，`agent: planner|reviewer|worker`，`thinking` 对应上表 `effort`），汇报里一句话说明降级；两者都没有就如实告知不能跨模型调度。

## 3. harness：把规则落到文件，别放在对话里

**对话会结束，文件不会。** 团队不记对话，只记文件。开工前在目标工作区建好（已存在就复用，不要重复建）：

```
<workspace>/
├── AGENTS.md              # 五段：Team / Proof commands / Done means / Memory / Never
├── team/
│   ├── lessons.md         # 教训（带 ## Retired 区），活跃行数压在 40 以内
│   ├── failures.jsonl     # 失败台账：时间 / 命令 / 错误摘要
│   ├── scoreboard.md      # 每周一行，5 个指标
│   ├── changelog.md       # 每次改动 + 分数变化 + 怎么回滚
│   └── proposals/         # 每周一条待批提案
└── evals/golden/          # 10–20 个真实历史任务 + 可机检的清单
```

`AGENTS.md` 必须具备的五段（照抄改词即可）：

```markdown
## Team
lead: 拆解、写 brief、最多自己改 1 个文件
worker: 一人一份 brief，brief = owns / must not touch / done means
critic: 每条「完成」都要复查，ACCEPT 或带编号的 REJECT
scribe: 只写 team/lessons.md 与 team/changelog.md

## Proof commands（任何人都可以跑）
- test: <真实命令>
- types: <真实命令>
- lint: <真实命令>

## Done means
- proof 命令通过，贴最后 15 行输出
- 每个结论带 文件路径 + 行号
- 没验证的写「未验证」

## Memory
- 规划前先读 team/lessons.md，教训优先于习惯
- 永远不改 evals/ 与 team/scoreboard.md

## Never
- push、部署、改 .env*、删测试
- 为了让测试通过而放宽或删除断言
```

**没有 Antigravity 的 hooks 就用机制补**：文章用 `SessionStart` / `PostToolUse` / `Stop` 三个 hook 强制三件事，我们对应：

| 文章的 hook | 我们的等价做法 |
|---|---|
| `SessionStart` 注入最新教训 | 主控开工前读 `team/lessons.md`，把相关的 3–5 条写进每个 brief |
| `PostToolUse` 记录失败命令 | 收口时把失败命令与错误摘要追加到 `team/failures.jsonl`（Scribe 干） |
| `Stop` 测试红了不许说完成 | **Critic 与主控都必须亲自重跑 proof 命令**，红了直接驳回；能进 CI 的写进 CI |

**只要有任何一条能机械强制（CI / 仓库 hook / lint 规则），就不要只写在 prompt 里。**

## 4. graph：谁把什么交给谁

```
任务进来
  └─ Router（Neon · low）判路径
       ├─ 提问  → Lead 直接答，不派工
       ├─ 小修  → Lead 自己做（或 1 个 Worker），Critic 可选
       └─ 功能  → Lead 写 briefs ─┬─ Worker A ─┐
                                 ├─ Worker B ─┼→ join → Critic
                                 └─ Worker C ─┘     ├─ ACCEPT → Scribe → 交付
                                                    └─ REJECT → 回到对应 Worker（最多 2 轮）→ 仍不过则交人
```

- **唯一的质量来源是那条回边**（Critic 打回去）。删掉它，团队就只剩并行。
- **fan-out 只给真正独立的活**：同一批文件不要两个 Worker 同时写；实现类并行前先确认文件边界不重叠。
- **join 由主控做**：`create_workers` 扇出后，主控自己读 diff、跑 proof，不要等 Worker 自述「已完成」就信。
- **brief 三件套**：`owns`（精确到文件/路径）、`must not touch`、`done means`（可机检）。brief 写不清，Worker 一定跑偏——这时问题在 Lead，不在 Worker。

## 5. 三个循环

**循环 1 · 修复循环（分钟级）**
Worker 说完成 → Critic 只读复查 + **亲自重跑 proof** + 读 diff → ACCEPT，或 REJECT 带编号修复项 → 同一个 Worker 修 → Critic 再看。**最多 2 轮**，仍不过就带着未解决项交给人，不要无限重试。

REJECT 的最后一行固定写：`LESSON: <一句话说清这个错误，不带指责>`。

**循环 2 · 教训循环（每次会话收尾）**
收口时 Scribe 做三件事：

1. 收本次的 `LESSON` 行、`failures.jsonl` 新增行、以及**用户的纠正**（「不对」「应该是」「这样失败了」）。
2. **只有同一错误出现 2 次以上、或用户明确纠正过，才写成教训**。格式：`- [YYYY-MM-DD] 当 <场景>，就 <动作>，因为 <证据>`。合并重复项；新旧冲突时把旧的挪到 `## Retired`。
3. 一轮最多 5 条，活跃行数压到 40 以内。

主控在下次开工时把最近的相关教训摆进 brief——这是整套东西唯一的「记忆」。

**循环 3 · 调优循环（每周）**
1. **考卷**：从自己真实交付过的活里挑 10–20 个任务进 `evals/golden/`，每条写 5–8 个只读可判定的检查项。团队永远不许改考卷。
2. **提案**：读 scoreboard、failures、上周的 REJECT，找出最弱的座位，**只提一个改动**（一行 prompt、一个 effort 档、一次模型替换、一条新教训）。
3. **批准**：用户两分钟内批或拒。
4. **A/B**：baseline 与 proposal 在隔离 worktree 各跑一遍全部 golden 任务，用只读 grader 打分。
5. **留或撤**：分数涨、且每任务成本涨幅不超过 10% 才留；否则回滚。两种结果都写进 `team/changelog.md`（改了什么、哪个分数动了、怎么撤）。

**记分板（每周一行，5 个数）**：考卷均分、打到 ACCEPT 的轮数、每任务成本、人工介入次数、本周新增/退役教训数。

**四条防跑偏规则**（循环会优化你测的东西，包括错的东西）：

1. 团队永远不碰考卷：`evals/` 与 `scoreboard.md` 进 `Never`，grader 与 Critic 只读，Critic 是另一个模型。
2. 一周只改一件——同时改两个，你不知道哪个起了作用。
3. 每个改动都带回滚说明。
4. **合并权在用户手上**：提案等批、教训等批、没有东西自己上线。

## 6. 剧本

### 剧本 R：先分诊再派活
拿不准要不要派团队时，先判路径：能自己十几分钟判掉的、本质是产品取舍的（流程要不要简化、要不要加字段、要不要改安全规则），**不派 Worker**，主控直接给结论并单独列出待拍板项。别为了「看起来在并行」把取舍题派成调查题。

### 剧本 0：多症状并行侦察（Scout · `group/fast`）
一次报来 3 个以上互不相关的问题、根因不明时用。

- 一个症状一个 Scout，`create_workers` 一次扇出：`agent: "codex"`、`model: "group/fast"`、`effort: "high"`、`role: "scout"`。
- `initial_task` 必须含：仓库绝对路径、**只读**（禁改文件、禁 commit/push/checkout）、要回答什么（根因、`文件:行号`、旧实现）、拿不准的标「推测」。
- 主控不阻塞，同时自己读关键入口、跑编译；结果回来逐条核实，冲突以代码为准。Scout 的结论只用来定位，不能当方案。

### 剧本 A：大方案独立盲审（Critic · Neon）
- `agent: "acp"`、`provider_id: acp-plugin:...:agy`、`model: "gemini-4-neon"`、`effort: "high"`、`role: "planner"`，不传 `execution_device_id`（跑本机、能直接读代码）。
- **只给原始需求 + 必要背景 + 代码绝对路径，绝不给主控的草稿或倾向。**
- 高风险链路可再叠一份不同模型：`codex` + `superzode/gpt-6.2-sol`（`effort: "high"`），拿两个独立视角。
- 输出结构：结论与推荐方案 / 多方共识 / 采纳的建议（标来源模型）/ 未采纳及理由 / 分歧点（交用户）。

### 剧本 B：UI 文案与交互顾问（Critic · Neon）
主控先出界面与初版文案 → 派 `acp` + `gemini-4-neon`（`high`，`role: "reviewer"`），只读；提供三要素：目标用户是谁、这页要帮用户完成什么、当前文案与交互。主控对照真实功能剔除不存在的承诺后落地。

### 剧本 C：独立模块实现（Worker · Hydrogen）
适用：接口已定死、与前端解耦的成块后端/算法/数据处理/性能优化。

- `agent: "acp"`、`model: "gemini-4-hydrogen"`、`effort: "medium"`、`role: "developer"`；需要隔离目录就显式传 `working_dir` 或 `new_worktree: {}`。
- brief 四项契约：**范围**（精确到文件 + 不可触碰区）、**接口契约**（输入输出、错误码、不变量）、**验收标准**（要跑哪些 proof 命令）、**硬禁令**（禁 commit/push、禁私自装依赖、禁擅改约定接口、**禁过度单测**——简单任务和小修复不写，只有大型项目/后端链路/数据库变更才补）。
- 回报必须带 proof 输出，没有输出的「完成了」不算完成。

### 剧本 D：分层代码审查（Critic · Neon）
- `agent: "acp"`、`model: "gemini-4-neon"`、`role: "reviewer"`；常规 `high`，高风险域（资金/账务、权限/鉴权、域守卫、登录、对外发消息、写生产或飞书数据）`xhigh`。
- 只读；按 `Blocker / Major / Minor` 输出，每条带 `文件:行号` + 根因 + 最小修复；**必须自己重跑 proof 命令**，不能只读 diff。
- 不因简单任务缺单测而阻断；只对大型项目/后端链路/数据库变更要求覆盖。
- 主控逐条核实误报后自己修，再派一次复审只看新增 diff。

### 剧本 S：收口（Scribe + 记分）
任何剧本结束时都走一遍：

1. 主控贴出本轮 proof 结果（命令 + 最后几行）；
2. Scribe（`codex` + `deepseek/deepseek-flash`，`effort: "low"`）把 LESSON 行、失败台账、用户纠正整理进 `team/lessons.md`，把本轮改动与回滚方式写进 `team/changelog.md`；
3. 涉及评测的，把一行记分写进 `team/scoreboard.md`；
4. `end_team` 归档。

## 7. 止损门槛（不派 Worker，主控直接干）

- 几十行以内的小改动、修单个 Bug、单条轻微 Review 意见；
  - **例外**：多项联动修复，或涉及权限/鉴权/域守卫/核心数据链路的高风险修复，主控改完后默认触发剧本 D 复审。
- 需要和前端来回联调接口的功能；
- 只改几个字的文案微调；
- 同一批文件不要让两个 Worker 同时写；不要让 Worker 和主控并发抢 `ego-browser`。

## 8. 派活纪律

- **模型与活对齐**：分诊 `Neon · low`、定位 `group/fast`、实现 `Hydrogen`、审查 `Neon · high`、拍板 `Opus 5.5`。别让最贵的模型去干 grep。
- **审查必须落在最终 diff 上**：审查后又改了逻辑（输入捕获、并发、权限、协议字段、持久化）就要再派一次复审，只看新增部分；只改注释文案可跳过。
- **别在半途派审查**：等这批改动落盘、能编译再派，否则审的是中间态。
- **只读靠机制不靠嘴**：Worker 默认权限较高，`initial_task` 里写 READ-ONLY 只是约定；收到回报后核对是否出现过写操作或 `git commit`。
- **批量编译**：改完一批再 build，慢就放后台。
- **结果要核实**：Critic/Scout 标「推测」的每条都用代码或真实运行状态对一遍再采信。
- **诚实透出**：汇报时写明实际命中的 `agent` / `model` / `effort`；发生降级或回退用一句话说明。

## 9. 失败回退

| 情况 | 处理 |
|---|---|
| ACP 引擎不可用（`list_available_models(agent:"acp")` 里没有 `Antigravity` 或 `available: false`） | Critic/Worker 换 `codex` + `superzode/gpt-6.2-sol`（本机可读文件） |
| Lead 的 Opus 5.5 报 403 / not served | 先用 `acp` + `gemini-4-neon`（`high`）顶上，**同时把 Critic 换成 `claude-sonnet-5-5` 或 `gpt-6.2-sol`** |
| 模型侧超时（agy 版本不够时会静默重试到约 3 分钟） | **不要等满**，60 秒无输出就换档重派 |
| 同一档连续失败两次 | 停止重试，如实告知用户并给出可选项，不要静默换便宜模型顶替 |

**它救不了的情况**：目标本身模糊（没有 `done means` 就没有循环）、需要人拍板的产品取舍、以及模型自身的短板——Critic 存在的意义就是补最后这一条。
