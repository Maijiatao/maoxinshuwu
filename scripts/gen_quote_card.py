#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""猫心书屋 · 金句海报生成器（1080 宽，高度自适应，内容上下居中）。

设计纪律（都是踩过的坑，别改）：
  1. 画布高度自适应：Hc = clamp(组高/0.72, 520, 700)，再垂直居中。
     固定画布会让短句海报上下堆白、长句海报顶到边缘。
  2. 折行用 DP 平衡（行长方差最小 + 中文避头尾），不要用 \\n 硬换行，
     否则末行会剩「惯。」这种孤字。
  3. 叶影用 L 蒙版 + 一次性上色，不要 RGBA 贴图（旋转会衰减 alpha）。
  4. 输出 PNG，不要 JPEG（4:2:0 抽样会把 1px 发丝线染成灰绿）。

用法：
  python gen_quote_card.py --text "真正让我们变得更好的…" --outdir ./quote_cards
  python gen_quote_card.py --json selected.json --outdir ./quote_cards   # [{idx, text}, …]
"""
import argparse
import json
import os
import sys

from PIL import ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import maoxin_brand as B  # noqa: E402

W = 1080
H_MIN, H_MAX, FILL = 520, 700, 0.72
QM_FONT = 56
LINE_H = 80
SIGN_FONT = 29
WM_INK_W = 154
GAP_WM_Q = 74
GAP_Q_GOLD = 70
GAP_GOLD_S = 30


def make_card(raw, out_path, wm_ink=WM_INK_W):
    probe = B.probe_draw()
    qf = B.font(B.FONT_WEI, QM_FONT)
    sf = B.font(B.FONT_YAHEI, SIGN_FONT)
    lines = B.balanced_wrap(raw, qf, W - 168, probe)

    wm, bb = B.wordmark_rgba((0xE8, 0xD8, 0xA8), wm_ink)
    ink_w, ink_h = bb[2] - bb[0], bb[3] - bb[1]
    cap_h = probe.textbbox((0, 0), "猫国金", font=qf)[3]
    quote_ink_h = (len(lines) - 1) * LINE_H + cap_h
    sign_h = probe.textbbox((0, 0), "猫心书屋", font=sf)[3]

    group_h = ink_h + GAP_WM_Q + quote_ink_h + GAP_Q_GOLD + 4 + GAP_GOLD_S + sign_h
    Hc = max(H_MIN, min(H_MAX, int(round(group_h / FILL))))

    img = B.make_bg(W, Hc)
    B.add_leaf_shadow(img)
    dr = ImageDraw.Draw(img)

    top = (Hc - group_h) // 2
    wm_left = (W - ink_w) // 2
    img.paste(wm, (wm_left - bb[0], top - bb[1]), wm)

    mid = top + ink_h // 2
    B.fade_rule(img, wm_left - 34, 96, mid)
    B.fade_rule(img, wm_left + ink_w + 34, W - 96, mid)

    y = top + ink_h + GAP_WM_Q
    for ln in lines:
        tw = dr.textlength(ln, font=qf)
        dr.text(((W - tw) // 2, y), ln, font=qf, fill=B.CREAM_Q)
        y += LINE_H

    gold_y = y - LINE_H + cap_h + GAP_Q_GOLD
    B.gold_rule(img, W // 2, gold_y, half=62, scale=1.0)
    sign = "猫心书屋 · 重拾心的力量"
    tw = dr.textlength(sign, font=sf)
    dr.text(((W - tw) // 2, gold_y + 4 + GAP_GOLD_S), sign, font=sf, fill=B.CREAM_S)

    B.save_png(img, out_path)
    print(f"  {os.path.basename(out_path)}: {len(lines)}行 画布{W}x{Hc} "
          f"组高{group_h} 上下留白{top} {lines}")
    return out_path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", action="append", default=[])
    ap.add_argument("--json", help='[{"idx":331,"text":"…"}, …]')
    ap.add_argument("--outdir", default="./quote_cards")
    a = ap.parse_args()

    os.makedirs(a.outdir, exist_ok=True)
    items = [(i, t) for i, t in enumerate(a.text)]
    if a.json:
        items += [(d.get("idx", 100 + i), d["text"])
                  for i, d in enumerate(json.load(open(a.json, encoding="utf-8")))]
    if not items:
        ap.error("至少给一条 --text 或 --json")

    manifest = []
    for idx, text in items:
        path = os.path.join(a.outdir, f"quote_{idx:02d}.png")
        make_card(text, path)
        manifest.append({"idx": idx, "text": text, "path": path,
                         "bytes": os.path.getsize(path)})
    json.dump(manifest, open(os.path.join(a.outdir, "manifest.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
