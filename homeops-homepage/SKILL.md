---
name: homeops-homepage
description: |
  Maintain the my-server 家庭服务台 (HOMEOPS `/homepage`) service cards: add, update, remove, or list homepage service entries stored in the SQLite `app_configs` `home-services` key, then restart and verify the running Next.js app (PM2 `my-server`). Use when the user asks to 配置首页 / 首页加一个服务 / 把某个链接放到首页 / 修改、删除或查看首页卡片 (for example "首页配置一下 https://tools.godd.site:6443/studio/new", adding Atelier Image, NewAPI, or any service link to the 家庭服务台 dashboard), or mentions HOMEOPS homepage service cards / 首页卡片维护.
---

# HomeOps Homepage（家庭服务台首页卡片维护）

## 何时使用
用户要求往「首页 / 家庭服务台 / `/homepage`」增加、修改、删除或查看服务卡片时使用。典型说法：
- `首页配置一下 <URL>` / `把 X 加到首页` / `首页加个入口`
- `首页把 X 的链接改成 ...` / `首页去掉 Y`

## 关键事实（先读，不要凭旧印象操作）
- 首页 = my-server Next.js 应用的路由 `/homepage`（PM2 进程 `my-server`，监听 `9999`，需登录后可见）。
- 卡片**唯一真实来源**：SQLite `…/my-server/.data/my-server.db` 的 `app_configs` 表，key = `home-services`，value 为 JSON `{"version":1,"cards":[...]}`。
- `/Volumes/Docker/homepage/config/services.yaml` 是旧 gethomepage 配置，**不是**卡片来源；它只被 `home-widgets.server.ts` / `home-icons.server.ts` 用作 Widget 统计与图标回源。维护首页卡片**不要动它**。
- 应用进程内缓存卡片（`getHomeServices` 模块级缓存）：直接改库后**必须 `pm2 restart my-server`**，否则页面不更新（脚本默认自动重启并做就绪检查）。
- 校验规则必须与 `src/app/server/home-services.server.ts` 的 `normalizeCard` 一致，详见 `references/card-schema.md`。

## 标准流程
1. 查看现状：`scripts/homepage_cards.py list --json`（可按 `--group` 过滤）。
2. 执行变更（脚本会自动备份 → 写库 → 重启 → 就绪检查）：
   - 新增：`scripts/homepage_cards.py add --id <id> --name "<名称>" --href "<URL>" [--description "…"] [--group public] [--accent violet] [--icon "<图标URL>"]`
   - 修改：`scripts/homepage_cards.py update --id <id> --href "<新URL>" [其他字段]`
   - 删除：`scripts/homepage_cards.py remove --id <id> --yes`
   - 查单卡：`scripts/homepage_cards.py get --id <id>`
3. 多步变更时给每条命令加 `--no-restart`，最后统一 `scripts/homepage_cards.py restart`。
4. 验证：脚本输出 + `pm2 list` 中 `my-server` online + `curl -s http://127.0.0.1:9999/api/health/live` 返回 200。
5. 有登录态时打开 `/homepage` 目视确认；否则告诉用户刷新页面核对。

## 常见示例
```bash
# 加一个公网服务（Atelier Image 工作台，配应用自带图标）
scripts/homepage_cards.py add --id atelier --name "Atelier Image" \
  --href "https://tools.godd.site:6443/studio/new" \
  --description "AI 图像生成工作台" --group public --accent violet \
  --icon "https://tools.godd.site:6443/icon.svg"

# 改链接
scripts/homepage_cards.py update --id atelier --href "https://tools.godd.site:6443/"

# 删除
scripts/homepage_cards.py remove --id atelier --yes
```

## 安全边界
- 卡片字段不写密码、Token、密钥；`href` / `iconUrl` 只允许 http(s)，脚本会强制校验。
- 只改目标卡片，不动其他卡片；脚本内置 id 去重、上限 100 张、分组/颜色/长度校验。
- 每次写库前自动备份到 `<db目录>/config-backups/`，出错可据此回滚。
- 不要用编辑 YAML 的方式改首页卡片；不要直接改应用代码或绕过校验写库。
- 这是用户自己的家庭服务目录维护，不要新增匿名管理入口，也不要暴露任何凭据。
