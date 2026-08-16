#!/usr/bin/env python3
"""
homeops-homepage: 维护 my-server 家庭服务台首页服务卡片（增/删/改/查）。

数据源：my-server SQLite 数据库 app_configs 表，key=`home-services`，value 为
{"version":1,"cards":[...]}。写库后应用进程内缓存不会自动刷新，必须重启
PM2 进程 `my-server`（本脚本默认自动重启并做就绪验证）。

用法：
  homepage_cards.py list [--group GROUP] [--json]
  homepage_cards.py get  --id ID [--json]
  homepage_cards.py add  --id ID --name NAME --href URL [--description TEXT]
                        [--group core|public|intranet|intranetWidget] [--accent COLOR]
                        [--enabled true|false] [--icon URL|''] [--icon-treatment normal|invert]
                        [--widget WIDGET_ID|''] [--no-restart]
  homepage_cards.py update --id ID [--name NAME] [--href URL] [--description TEXT]
                        [--group GROUP] [--accent COLOR] [--enabled true|false]
                        [--icon URL|''] [--icon-treatment normal|invert] [--widget WIDGET_ID|'']
                        [--no-restart]
  homepage_cards.py remove --id ID [--yes] [--no-restart]
  homepage_cards.py restart

环境变量（可选覆盖）：
  MY_SERVER_DB    SQLite 路径，默认 /Users/godd/workspace/my-server/.data/my-server.db
  HOMEPAGE_KEY    app_configs 键，默认 home-services
  MY_SERVER_PM2   PM2 进程名，默认 my-server
  MY_SERVER_URL   就绪检查地址，默认 http://127.0.0.1:9999/api/health/live
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

# ---- 与 src/app/server/home-services.server.ts 保持一致的校验常量 ----
GROUPS = {"core", "public", "intranet", "intranetWidget"}
ACCENTS = {"cyan", "green", "amber", "pink", "violet"}
WIDGETS = {"lucky", "fnmedia", "linkwarden", "karakeep", "uptime", "miloco", "proxmox"}
ID_PATTERN = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$")
MAX_CARDS = 100
MAX_NAME = 60
MAX_DESCRIPTION = 120

DEFAULT_DB = "/Users/godd/workspace/my-server/.data/my-server.db"
DEFAULT_KEY = "home-services"
DEFAULT_PM2 = "my-server"
DEFAULT_URL = "http://127.0.0.1:9999/api/health/live"

HOME = Path.home()


def db_path() -> Path:
    return Path(os.environ.get("MY_SERVER_DB", DEFAULT_DB)).expanduser()


def config_key() -> str:
    return os.environ.get("HOMEPAGE_KEY", DEFAULT_KEY)


def pm2_name() -> str:
    return os.environ.get("MY_SERVER_PM2", DEFAULT_PM2)


def health_url() -> str:
    return os.environ.get("MY_SERVER_URL", DEFAULT_URL)


def read_config(con: sqlite3.Connection) -> dict:
    row = con.execute("SELECT value FROM app_configs WHERE key=?", (config_key(),)).fetchone()
    if row is None:
        raise SystemExit(f"config key '{config_key()}' not found in app_configs")
    value = json.loads(row[0])
    if not isinstance(value, dict) or not isinstance(value.get("cards"), list):
        raise SystemExit("stored value is not {version, cards[]}")
    return value


def write_config(con: sqlite3.Connection, value: dict) -> None:
    payload = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    now_ms = int(time.time() * 1000)
    con.execute(
        "UPDATE app_configs SET value=?, updated_at=? WHERE key=?",
        (payload, now_ms, config_key()),
    )
    con.commit()


def backup(con: sqlite3.Connection, value: dict) -> Path:
    backup_dir = db_path().parent / "config-backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    target = backup_dir / f"{config_key()}-{stamp}.json"
    target.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    return target


def find_card(cards: list, card_id: str) -> int:
    for i, c in enumerate(cards):
        if isinstance(c, dict) and c.get("id") == card_id:
            return i
    raise SystemExit(f"card id '{card_id}' not found")


def http_url(value: str, label: str, required: bool) -> str:
    raw = (value or "").strip()
    if not raw:
        if required:
            raise SystemExit(f"{label}不能为空")
        return ""
    parts = urllib.parse.urlsplit(raw)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise SystemExit(f"{label}必须是有效的 HTTP 或 HTTPS 地址")
    return urllib.parse.urlunsplit(parts) or raw


def require_id(card_id: str) -> str:
    card_id = (card_id or "").strip()
    if not ID_PATTERN.match(card_id):
        raise SystemExit(f"id '{card_id}' 不合法（需 ^[a-zA-Z0-9][a-zA-Z0-9_-]{{0,63}}$）")
    return card_id


def require_choice(value: str, allowed: set, label: str) -> str:
    if value not in allowed:
        raise SystemExit(f"{label} 必须是 {sorted(allowed)} 之一，收到 '{value}'")
    return value


def validate_card(card: dict) -> dict:
    card_id = require_id(card.get("id", ""))
    name = str(card.get("name", "")).strip()
    if not name:
        raise SystemExit("name不能为空")
    if len(name) > MAX_NAME:
        raise SystemExit(f"name 不能超过 {MAX_NAME} 字符")
    description = str(card.get("description", "") or "").strip()
    if len(description) > MAX_DESCRIPTION:
        raise SystemExit(f"description 不能超过 {MAX_DESCRIPTION} 字符")
    group = require_choice(card.get("group", ""), GROUPS, "group")
    accent = require_choice(card.get("accent", ""), ACCENTS, "accent")
    widget = card.get("widgetId")
    if widget is not None and str(widget) != "" and str(widget) not in WIDGETS:
        raise SystemExit(f"widgetId 必须是 {sorted(WIDGETS)} 之一或 null，收到 '{widget}'")
    treatment = card.get("iconTreatment", "normal")
    if treatment not in ("normal", "invert"):
        raise SystemExit("iconTreatment 必须是 normal 或 invert")
    return {
        "id": card_id,
        "name": name,
        "description": description[:MAX_DESCRIPTION],
        "href": http_url(str(card.get("href", "")), "href", True),
        "group": group,
        "accent": accent,
        "enabled": bool(card.get("enabled", True)),
        "iconUrl": http_url(str(card.get("iconUrl", "") or ""), "iconUrl", False),
        "iconTreatment": treatment,
        "widgetId": None if widget in (None, "") else str(widget),
    }


def parse_bool(value: str | None, default: bool = True) -> bool:
    if value is None:
        return default
    v = value.strip().lower()
    if v in ("1", "true", "yes", "on"):
        return True
    if v in ("0", "false", "no", "off"):
        return False
    raise SystemExit(f"无法解析布尔值 '{value}'")


def restart_my_server() -> None:
    pm2 = shutil.which("pm2")
    if not pm2:
        for candidate in (HOME / ".npm-global/bin/pm2", HOME / ".local/bin/pm2",
                          Path("/opt/homebrew/bin/pm2"), Path("/usr/local/bin/pm2")):
            if candidate.exists():
                pm2 = str(candidate)
                break
    if not pm2:
        print(f"!! 未找到 pm2，跳过自动重启；请手动执行: pm2 restart {pm2_name()}")
        return
    print(f">> 重启 PM2 进程 {pm2_name()} ...")
    proc = subprocess.run([pm2, "restart", pm2_name()], capture_output=True, text=True, timeout=60)
    if proc.returncode != 0:
        print(f"!! pm2 restart 失败（exit {proc.returncode}）: {(proc.stderr or proc.stdout).strip()}")
        print(f"   请手动检查: pm2 status {pm2_name()}")
        return
    print(">> 等待就绪 ...")
    deadline = time.time() + 30
    ok = False
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(health_url(), timeout=3) as resp:
                if resp.status == 200:
                    ok = True
                    break
        except Exception:
            time.sleep(1.5)
    if ok:
        print(f">> 就绪检查 OK: {health_url()}")
    else:
        print(f">> 就绪检查超时: {health_url()}（请稍后手动核对）")


def cmd_list(args: argparse.Namespace) -> None:
    con = sqlite3.connect(db_path(), timeout=30)
    con.execute("PRAGMA busy_timeout = 30000")
    try:
        value = read_config(con)
        cards = value["cards"]
        if args.group:
            cards = [c for c in cards if isinstance(c, dict) and c.get("group") == args.group]
        if args.json:
            print(json.dumps({"version": value.get("version", 1), "cards": cards}, ensure_ascii=False, indent=2))
        else:
            for c in cards:
                flag = "" if c.get("enabled", True) else " [disabled]"
                print(f"- [{c['id']}] {c['name']} ({c.get('group')}/{c.get('accent')}){flag}")
                print(f"    href: {c['href']}")
                if c.get("description"):
                    print(f"    desc: {c['description']}")
                if c.get("iconUrl"):
                    print(f"    icon: {c['iconUrl']}")
    finally:
        con.close()


def cmd_get(args: argparse.Namespace) -> None:
    card_id = require_id(args.id)
    con = sqlite3.connect(db_path(), timeout=30)
    con.execute("PRAGMA busy_timeout = 30000")
    try:
        value = read_config(con)
        idx = find_card(value["cards"], card_id)
        print(json.dumps(value["cards"][idx], ensure_ascii=False, indent=2))
    finally:
        con.close()


def cmd_add(args: argparse.Namespace) -> None:
    if args.icon_treatment not in ("normal", "invert"):
        raise SystemExit("icon-treatment 必须是 normal 或 invert")
    card = validate_card({
        "id": require_id(args.id),
        "name": args.name,
        "description": args.description or "",
        "href": args.href,
        "group": require_choice(args.group, GROUPS, "group"),
        "accent": require_choice(args.accent, ACCENTS, "accent"),
        "enabled": parse_bool(args.enabled),
        "iconUrl": args.icon or "",
        "iconTreatment": args.icon_treatment,
        "widgetId": args.widget or None,
    })

    con = sqlite3.connect(db_path(), timeout=30)
    con.execute("PRAGMA busy_timeout = 30000")
    try:
        value = read_config(con)
        cards = value["cards"]
        if any(isinstance(c, dict) and c.get("id") == card["id"] for c in cards):
            raise SystemExit(f"card id '{card['id']}' 已存在（如需覆盖请先 remove 或使用 update）")
        if len(cards) >= MAX_CARDS:
            raise SystemExit(f"卡片数量已达上限 {MAX_CARDS}")
        value["cards"] = cards + [card]
        saved = backup(con, value)
        write_config(con, value)
        print(f"OK: 已添加卡片 {card['id']}（共 {len(value['cards'])} 张）")
        print(f"    备份: {saved}")
        print(json.dumps(card, ensure_ascii=False, indent=2))
    finally:
        con.close()
    if not args.no_restart:
        restart_my_server()


def cmd_update(args: argparse.Namespace) -> None:
    card_id = require_id(args.id)
    fields: dict = {}
    if args.name is not None:
        fields["name"] = args.name
    if args.href is not None:
        fields["href"] = args.href
    if args.description is not None:
        fields["description"] = args.description
    if args.group is not None:
        fields["group"] = require_choice(args.group, GROUPS, "group")
    if args.accent is not None:
        fields["accent"] = require_choice(args.accent, ACCENTS, "accent")
    if args.enabled is not None:
        fields["enabled"] = parse_bool(args.enabled)
    if args.icon is not None:
        fields["iconUrl"] = args.icon or ""
    if args.icon_treatment is not None:
        fields["iconTreatment"] = args.icon_treatment
    if args.widget is not None:
        fields["widgetId"] = args.widget or None
    if not fields:
        raise SystemExit("没有提供要修改的字段")

    con = sqlite3.connect(db_path(), timeout=30)
    con.execute("PRAGMA busy_timeout = 30000")
    try:
        value = read_config(con)
        idx = find_card(value["cards"], card_id)
        merged = validate_card({**value["cards"][idx], **fields})
        value["cards"][idx] = merged
        saved = backup(con, value)
        write_config(con, value)
        print(f"OK: 已更新卡片 {merged['id']}")
        print(f"    备份: {saved}")
        print(json.dumps(merged, ensure_ascii=False, indent=2))
    finally:
        con.close()
    if not args.no_restart:
        restart_my_server()


def cmd_remove(args: argparse.Namespace) -> None:
    card_id = require_id(args.id)
    if not args.yes:
        print(f"即将删除首页卡片 {card_id}。再次执行时加 --yes 确认。")
        raise SystemExit(2)

    con = sqlite3.connect(db_path(), timeout=30)
    con.execute("PRAGMA busy_timeout = 30000")
    try:
        value = read_config(con)
        idx = find_card(value["cards"], card_id)
        removed = value["cards"].pop(idx)
        saved = backup(con, value)
        write_config(con, value)
        print(f"OK: 已删除卡片 {removed['id']}（剩余 {len(value['cards'])} 张）")
        print(f"    备份: {saved}")
    finally:
        con.close()
    if not args.no_restart:
        restart_my_server()


def cmd_restart(_args: argparse.Namespace) -> None:
    restart_my_server()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="维护 my-server 家庭服务台首页服务卡片")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("list", help="列出首页卡片")
    p.add_argument("--group", choices=sorted(GROUPS), help="只看某个分组")
    p.add_argument("--json", action="store_true", help="JSON 输出")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("get", help="查看单张卡片")
    p.add_argument("--id", required=True)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_get)

    p = sub.add_parser("add", help="新增卡片")
    p.add_argument("--id", required=True)
    p.add_argument("--name", required=True)
    p.add_argument("--href", required=True)
    p.add_argument("--description", default="")
    p.add_argument("--group", default="public", choices=sorted(GROUPS))
    p.add_argument("--accent", default="cyan", choices=sorted(ACCENTS))
    p.add_argument("--enabled", default=None, help="true|false")
    p.add_argument("--icon", default="", help="图标 http(s) URL，空串表示不设")
    p.add_argument("--icon-treatment", default="normal", choices=["normal", "invert"])
    p.add_argument("--widget", default="", help="widgetId 或空串")
    p.add_argument("--no-restart", action="store_true", help="写完不自动重启，稍后统一 restart")
    p.set_defaults(func=cmd_add)

    p = sub.add_parser("update", help="更新卡片字段（--id 必填，其余按需传入）")
    p.add_argument("--id", required=True)
    p.add_argument("--name", default=None)
    p.add_argument("--href", default=None)
    p.add_argument("--description", default=None)
    p.add_argument("--group", default=None, choices=sorted(GROUPS))
    p.add_argument("--accent", default=None, choices=sorted(ACCENTS))
    p.add_argument("--enabled", default=None, help="true|false")
    p.add_argument("--icon", default=None, help="图标 http(s) URL，空串清除")
    p.add_argument("--icon-treatment", default=None, choices=["normal", "invert"])
    p.add_argument("--widget", default=None, help="widgetId，空串清除")
    p.add_argument("--no-restart", action="store_true")
    p.set_defaults(func=cmd_update)

    p = sub.add_parser("remove", help="删除卡片")
    p.add_argument("--id", required=True)
    p.add_argument("--yes", action="store_true", help="确认删除")
    p.add_argument("--no-restart", action="store_true")
    p.set_defaults(func=cmd_remove)

    p = sub.add_parser("restart", help="重启 my-server 并做就绪检查")
    p.set_defaults(func=cmd_restart)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        args.func(args)
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else 1
        if code not in (0, 2):
            print(f"错误: {exc}", file=sys.stderr)
        return code
    return 0


if __name__ == "__main__":
    sys.exit(main())
