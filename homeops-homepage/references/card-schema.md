# 首页卡片 Schema 与校验（与代码一致）

校验实现：`/Users/godd/workspace/my-server/src/app/server/home-services.server.ts`（`normalizeCard`）。
维护脚本：`scripts/homepage_cards.py`（本 skill 自带，校验常量与代码同步）。

## 卡片字段

| 字段 | 类型 | 必填 | 约束 |
| --- | --- | --- | --- |
| `id` | string | 是 | `^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$`，全局唯一 |
| `name` | string | 是 | 非空，≤ 60 字符 |
| `description` | string | 否 | ≤ 120 字符 |
| `href` | string | 是 | 必须是有效 `http:` / `https:` URL |
| `group` | string | 是 | 只能是 `core` / `public` / `intranet` / `intranetWidget` |
| `accent` | string | 是 | 只能是 `cyan` / `green` / `amber` / `pink` / `violet` |
| `enabled` | boolean | 否 | 默认 `true` |
| `iconUrl` | string | 否 | http(s) URL，空串表示不设（用占位图标） |
| `iconTreatment` | string | 否 | `normal` 或 `invert`（深色底图用 `invert`） |
| `widgetId` | string\|null | 否 | `null` 或 `lucky`/`fnmedia`/`linkwarden`/`karakeep`/`uptime`/`miloco`/`proxmox` |

## 分组说明（页面展示）
- `core` 核心服务（Lucky、飞牛影视、Linkwarden、Karakeep、Uptime）
- `public` 公网服务（NewAPI、Surgio、OpenList、Atelier Image 等公网可达入口）
- `intranet` 局域网服务
- `intranetWidget` 基础设施 + Widget（Home Assistant、PVE Router、Miloco）

## 数据位置与代码

| 项目 | 位置 |
| --- | --- |
| SQLite 数据库 | `/Users/godd/workspace/my-server/.data/my-server.db` |
| 配置表 | `app_configs(key TEXT PK, value JSONB, updated_at BIGINT)`，key=`home-services` |
| 读取/缓存 | `getHomeServices()`：进程内 `globalState.homeServiceCache`，重启才刷新 |
| 保存校验 | `saveHomeServices()` / `normalizeCard()` / `migrateLegacyCard()` |
| 页面路由 | `src/app/homepage/page.tsx`（需登录，未登录 307 → `/login`） |
| 管理 API | `PUT /api/v1/admin/home/services`（需 `admin:settings` 权限，会原位更新缓存，无需重启） |
| 图标代理 | `/api/home/icons/<serviceId>` → `home-icons.server.ts`（优先卡片 `iconUrl`，回源 Homepage YAML） |
| Widget 统计 | `home-widgets.server.ts`（从 Homepage YAML 读取 Lucky/飞牛/Linkwarden/Karakeep/Uptime/Miloco/Proxmox 配置） |

## 注意
- `updated_at` 为毫秒 `BigInt`，写库时必须同步更新（脚本已处理）。
- 历史遗留：库中 `id=jellyfin` 的卡片在读取时会被 `migrateLegacyCard` 原位迁移为 `fnmedia`；不要手动制造新的 `jellyfin` 卡片。
- 旧 gethomepage YAML（`/Volumes/Docker/homepage/config/services.yaml`）仅用于 Widget 与图标回源；新增卡片如需图标，优先在卡片里直接写 `iconUrl`，不要改 YAML。

## 排障
- 页面没变化：确认 `pm2 restart my-server` 已执行且 `pm2 list` 显示 online；再清浏览器缓存/刷新。
- 脚本报 `config key 'home-services' not found`：检查 `MY_SERVER_DB` / `HOMEPAGE_KEY` 环境变量是否被覆盖。
- 图标显示占位菱形：`iconUrl` 抓取失败（证书/超时/非图片 Content-Type），用 `curl -skI <iconUrl>` 排查。
