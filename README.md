# Skills 项目说明

这是一个用于存放 Codex Skills 的仓库。每个 Skill 都是一个独立目录，包含最少一个 `SKILL.md`，并可按需附带脚本、参考文档和界面元数据。

GitHub 仓库地址：`https://github.com/GodD6366/skills`

## 当前目录结构

```text
skills/
├── README.md
├── AGENTS.md
├── code-team/            # SKILL.md, agents/openai.yaml
├── create-project/       # SKILL.md, agents/openai.yaml
├── generate-image/       # SKILL.md, bin/generate.js
├── homeops-homepage/     # SKILL.md, agents/, references/, scripts/
├── linkwarden/           # SKILL.md, scripts/linkwarden.py
├── linkwarden-category/  # SKILL.md, scripts/auto_organize.py, scripts/merge_tags.py
├── pet-qiqi/             # README.md, pet.json, spritesheet.webp, qa/
└── s3-upload/            # SKILL.md, agents/, references/, scripts/
```

## 项目目标

- 统一管理可复用的 Codex Skills
- 为特定任务提供稳定、可复用的流程说明
- 通过脚本、参考资料和资源文件减少重复劳动
- 让 Skill 文档、结构和触发描述保持清晰一致

## Skill 目录约定

每个 Skill 目录通常包含：

- `SKILL.md`：Skill 的核心说明文档，包含 frontmatter 与使用指引
- `agents/openai.yaml`：界面展示元数据，例如显示名、简短说明、默认提示词
- `scripts/`：可执行脚本，用���稳定完成重复性任务
- `references/`：按需读取的详细参考资料
- `assets/`：输出时需要使用但不必直接加载进上下文的资源文件

## 给 Agent 的安装提示词

下面每个 Skill 都附带一段可直接复制的提示词，方便你粘贴给 agent，让它从 GitHub 读取对应 Skill。

### `s3-upload`

用途：把本地文件上传到 AWS S3、MinIO 或其他兼容 S3 的对象存储。

可复制提示词：

```text
请安装并接入这个 GitHub 上的 Skill：`s3-upload`

Skill 目录：
https://github.com/GodD6366/skills/tree/main/s3-upload
```

### `homeops-homepage`

用途：维护 my-server「家庭服务台」（/homepage）首页服务卡片——增删改查服务入口，自动备份、重启并验证。

可复制提示词：

```text
请安装并接入这个 GitHub 上的 Skill：`homeops-homepage`

Skill 目录：
https://github.com/GodD6366/skills/tree/main/homeops-homepage
```

### `code-team`

用途：按角色把侦察、独立盲审、模块实现、代码审查派给不同模型（Orca 跨模型优先，不支持时降级 Pi subagent），主控只做核实与收口。

可复制提示词：

```text
请安装并接入这个 GitHub 上的 Skill：`code-team`

Skill 目录：
https://github.com/GodD6366/skills/tree/main/code-team
```

### `create-project`

用途：管理 `~/Projects` 下的多仓项目工作区——按 `prj<YYYYMMDD>-<feature>` 与单 worktree 纪律创建工作区、增删仓库，并在安全校验 `origin/master` 合入状态后清理 worktree（默认保留文档）。

可复制提示词：

```text
请安装并接入这个 GitHub 上的 Skill：`create-project`

Skill 目录：
https://github.com/GodD6366/skills/tree/main/create-project
```

## 当前 Skill：`s3-upload`

GitHub 目录：`https://github.com/GodD6366/skills/tree/main/s3-upload`

支持能力包括：

- 上传单个或多个本地文件
- 指定对象 `key` 或批量上传前缀 `prefix`
- 使用自定义 endpoint
- 支持 path-style / virtual-hosted-style
- 设置 metadata、ACL、content type、cache control
- 通过 Python 标准库实现确定性上传

## 当前 Skill：`code-team`

GitHub 目录：`https://github.com/GodD6366/skills/tree/main/code-team`

支持能力包括：

- 四个角色按成本分层绑定模型：Scout（`group/fast`）侦察、Reviewer（`group/code-reviewer`）盲审与审查、Developer（`group/code-developer`）实现、Leader（`group/code-leader`）拍板
- 优先通过 `cindy_orca` 跨模型派活，会话不支持时降级 Pi `subagent`
- 五个标准剧本：多症状并行侦察、大方案盲审、UI 文案顾问、独立模块实现、分层代码审查
- 明确的止损门槛（小改动、需联调、文案微调不派 Worker）与派活纪律（只读靠机制、审查落在最终 diff 上、结果必须核实）
- 汇总时如实标注实际命中的引擎、模型与 effort 档位，发生回退要说明

## 当前 Skill：`create-project`

GitHub 目录：`https://github.com/GodD6366/skills/tree/main/create-project`

支持能力包括：

- 统一在 `~/Projects/prj<YYYYMMDD>-<feature>/` 下创建多仓工作区，新分支默认 `feat/prj<YYYYMMDD>-<feature>`
- 单仓单 worktree（`worktrees/<repo>`），后续子任务均在原 worktree 内解决，不再新开副本
- 自动在工作区 `AGENTS.md` 中固化子项目独立规范要求（动手前必读各仓库自身的 `AGENTS.md` 与 `README.md`）
- 支持往已有工作区添加或移除仓库，并同步维护 `repos/` 软链、基线文档与 `scripts/status.sh`
- 删除工作区前逐仓检查干净态与是否合入 `origin/master`，未合入须用户明确同意；删除仅清理 worktree，默认保留工作文档

## 当前 Skill：`homeops-homepage`

GitHub 目录：`https://github.com/GodD6366/skills/tree/main/homeops-homepage`

支持能力包括：

- 列出/查看首页卡片（支持按分组过滤、JSON 输出）
- 新增、修改、删除服务卡片（与 `home-services.server.ts` 同源校验）
- 写库前自动备份到 `.data/config-backups/`
- 自动 `pm2 restart my-server` 并做就绪检查（可 `--no-restart` 批量后统一重启）
- 不依赖外部 Python 包（纯标准库）

常用命令：

```bash
# 查看现状
python3 scripts/homepage_cards.py list --json

# 添加公网服务
python3 scripts/homepage_cards.py add --id atelier --name "Atelier Image" \
  --href "https://tools.godd.site:6443/studio/new" --description "AI 图像生成工作台" \
  --group public --accent violet --icon "https://tools.godd.site:6443/icon.svg"

# 修改 / 删除 / 重启
python3 scripts/homepage_cards.py update --id atelier --href "https://tools.godd.site:6443/"
python3 scripts/homepage_cards.py remove --id atelier --yes
python3 scripts/homepage_cards.py restart
```

## 开发与维护建议

- 修改 Skill 后，优先保持 `SKILL.md` 与 `agents/openai.yaml` 一致
- 尽量把详细配置和长篇示例放入 `references/`
- 尽量把重复性操作沉淀为 `scripts/`
- 新增 Skill 时，同步在本 README 里补一段“给 Agent 的安装提示词”
- 给 Agent 的提示词优先使用 GitHub `raw` 或 `tree` 链接，不要使用本地绝对路径
- 不要在单个 Skill 目录里添加与执行无关的额外说明文件，避免噪音

## 校验

可使用 Skill Creator 提供的校验脚本检查 Skill 基本格式是否正确：

```bash
python3 /Users/godd/.codex/skills/.system/skill-creator/scripts/quick_validate.py \
  /Users/godd/workspace/skills/s3-upload
```
