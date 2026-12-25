# -*- coding: utf-8 -*-
"""发布前实证：确认「点击一次揭开金句」的 SMIL 动画在微信保存/发布后还活着。

静态 lint 只能保证我们写对了，不能保证微信没洗掉。本脚本直接检查从公众号
草稿箱导出、或已发布推文抓下来的 HTML 源码，逐项比对动画标签与文案是否存活。

用法：
    # 已发布链接（无需手动抓源码）
    python scripts/check_flip_survival.py --url "https://mp.weixin.qq.com/s/xxxx"

    # 草稿箱/已发布页导出或 curl 抓下来的 HTML 文件
    python scripts/check_flip_survival.py --html published.html

    # 可选：指定要核对的卡正面金句（不传则自动读工作区 maoxin_flip_card.json）
    python scripts/check_flip_survival.py --html published.html --quote "尽量别把第三个人扯进来"

退出码 0 = 动画与文案全部存活；1 = 被清洗或缺失，需要排查发布链路。
"""
import argparse
import json
import os
import re
import sys
import urllib.request

WX_UA = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
         "AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 "
         "MicroMessenger/8.0.49(0x18003128) NetType/WIFI Language/zh_CN")


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": WX_UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", errors="replace")


def load_quote(arg):
    if arg:
        return [s.strip() for s in arg.split(",") if s.strip()]
    for p in (
        os.path.join(os.getcwd(), "maoxin_flip_card.json"),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "maoxin_flip_card.json"),
    ):
        if os.path.exists(p):
            try:
                d = json.load(open(p, encoding="utf-8"))
                return [s.strip() for s in d.get("lines", []) if s and s.strip()]
            except (ValueError, OSError):
                pass
    return []


def check(html, quote_lines):
    rows = []

    # 找含卡背文案的 <svg>...</svg>
    svgs = re.findall(r"<svg\b[^>]*>.*?</svg>", html, re.I | re.S)
    card = next((s for s in svgs if "轻触卡片" in s or "揭晓一句" in s), None)
    rows.append(("点击卡 SVG 存在", bool(card),
                 "未找到含「轻触卡片」的 SVG，整块被删或未插入" if not card else ""))
    if not card:
        return rows

    anims = re.findall(r"<\s*animate\b[^>]*>", card, re.I)
    rows.append(("<animate> 保留", bool(anims),
                 "0 条：微信把动画标签洗掉了，卡背点不动" if not anims else f"{len(anims)} 条"))

    begins = re.findall(r'begin\s*=\s*["\']([^"\']*)["\']', card, re.I)
    ok_begin = any("touchstart" in b.lower() and "click" in b.lower() for b in begins)
    rows.append(('begin="touchstart; click" 保留', ok_begin,
                 f"实际 begin={begins}" if not ok_begin else ""))

    rows.append(('restart="never" 保留', bool(re.search(r'restart\s*=\s*["\']never', card, re.I))))
    rows.append(('fill="freeze" 保留', bool(re.search(r'fill\s*=\s*["\']freeze', card, re.I))))
    rows.append(("卡背引导文案完整", "轻触卡片" in card and "揭晓一句送给你的话" in card))

    # 金句可能在 SVG 内被转义（&lt; / 空格变化），也可能只以纯文本留在服务端数据里
    if quote_lines:
        plain = html.replace("&lt;", "<").replace("&gt;", ">")
        missing = [q for q in quote_lines if q not in plain]
        rows.append(("卡正面金句完整", not missing,
                     "缺失：" + " / ".join(missing) if missing else ""))
    return rows


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--html", help="草稿箱/已发布页导出的 HTML 文件")
    g.add_argument("--url", help="已发布推文链接")
    ap.add_argument("--quote", help="要核对的金句，多句用英文逗号分隔；不传则读 maoxin_flip_card.json")
    a = ap.parse_args()

    body = open(a.html, encoding="utf-8", errors="replace").read() if a.html else fetch(a.url)
    rows = check(body, load_quote(a.quote))
    for row in rows:
        label, ok = row[0], row[1]
        note = row[2] if len(row) > 2 else ""
        print(f"  {'✓' if ok else '✗'} {label}" + (f"  — {note}" if note else ""))
    passed = all(row[1] for row in rows)
    print("\n" + ("✓ 动画与文案全部存活，点击一次可揭开金句。"
                  if passed else
                  "✗ 点击卡被微信清洗或缺失：不要交付，先排查粘贴/发布链路，必要时启用静态卡降级。"))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
