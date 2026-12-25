#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""猫心书屋 · 公众号封面头图生成器。

同一条视觉血脉（墨绿底 + 左上叶影 + 金色「猫心」字 + 发丝线 + 金色短横线），
一次产出两版：
  ·  2.35:1 头图（1800×766，公众号「封面」大图位置）
  ·  1:1   次图（1080×1080，朋友圈/转发小图位置）

用法：
  python gen_cover.py --l1 "如何用 Obsidian 打造" --l2 "「人生级操作系统」" \
      --eyebrow "万字长文 · 第 193 篇原创" --outdir ./cover
分组：第 1 行常色，第 2 行金色强调。两行长度要接近，封面才稳。
"""
import argparse
import os
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import maoxin_brand as B  # noqa: E402


def render(l1, l2, eyebrow, sign, W, H, fs_title, fs_eyebrow, fs_sign, wm_ink,
           latin=None, frame=False):
    draw = B.probe_draw()
    f_title, fs_title = B.fit_title([l1, l2], fs_title, int(W * 0.84), draw)
    f_eb = B.font(B.FONT_YAHEI, fs_eyebrow)
    f_sign = B.font(B.FONT_YAHEI, fs_sign)
    f_latin = B.font(B.FONT_YAHEI, max(12, fs_sign - 12))

    gap_wm = int(H * 0.085)
    gap_eb = int(H * 0.052)
    line_h = int(fs_title * 1.26)
    gap_gold = int(H * 0.065)
    gap_sign = int(H * 0.042)

    cap = draw.textbbox((0, 0), "猫国金", font=f_title)
    cap_h = cap[3] - cap[1]
    eb_cap = draw.textbbox((0, 0), "猫国", font=f_eb)[3]
    sign_cap = draw.textbbox((0, 0), "猫心书屋", font=f_sign)[3]

    wm, wbb = B.wordmark_rgba((0xE8, 0xD8, 0xA8), wm_ink)
    wm_h = wbb[3] - wbb[1]
    wm_w = wbb[2] - wbb[0]

    group_h = (wm_h + gap_wm + eb_cap + gap_eb + cap_h + line_h
               + gap_gold + 3 + gap_sign + sign_cap)
    top = (H - group_h) // 2

    img = B.make_bg(W, H)
    B.add_leaf_shadow(img)
    dr = ImageDraw.Draw(img)

    # 1. 品牌字
    wm_left = (W - wm_w) // 2
    img.paste(wm, (wm_left - wbb[0], top - wbb[1]), wm)
    mid = top + wm_h // 2
    margin = int(W * 0.085)
    B.fade_rule(img, wm_left - int(W * 0.022), margin, mid)
    B.fade_rule(img, wm_left + wm_w + int(W * 0.022), W - margin, mid)

    # 2. 引题（金色小字 + 两侧短横）
    y = top + wm_h + gap_wm
    tw = B.spaced_width(dr, eyebrow, f_eb, spacing=fs_eyebrow * 0.22)
    x0 = (W - tw) // 2
    B.spaced_text(dr, (x0, y), eyebrow, f_eb, (0xE8, 0xD8, 0xA8), spacing=fs_eyebrow * 0.22)
    dash_y = y + eb_cap // 2
    dash = int(W * 0.045)
    for sgn, anchor in ((-1, x0), (1, x0 + tw)):
        xa = anchor - int(fs_eyebrow * 0.9) - dash
        xb = anchor - int(fs_eyebrow * 0.9)
        if sgn > 0:
            xa, xb = anchor + int(fs_eyebrow * 0.9), anchor + int(fs_eyebrow * 0.9) + dash
        B.fade_rule(img, xa, xb, dash_y, peak=150, color=(0xD8, 0xC4, 0x8E), decay=0.0)

    # 3. 主标题（两行）
    y += eb_cap + gap_eb
    for line, color in ((l1, B.CREAM_Q), (l2, (0xE8, 0xD8, 0xA8))):
        lw = dr.textlength(line, font=f_title)
        bb = dr.textbbox((0, 0), line, font=f_title)
        dr.text(((W - lw) // 2, y - bb[1]), line, font=f_title, fill=color)
        y += line_h

    # 4. 金色短横线
    gold_y = y - line_h + cap_h + gap_gold
    scale = W / 1080.0
    B.gold_rule(img, W // 2, gold_y, half=62, scale=min(1.8, max(1.0, scale)))

    # 5. 落款
    tw = dr.textlength(sign, font=f_sign)
    dr.text(((W - tw) // 2, gold_y + 3 + gap_sign), sign, font=f_sign, fill=B.CREAM_S)

    # 6. 页脚拉丁字（可选，压在底边，不参与居中组）
    if latin:
        lw = B.spaced_width(dr, latin, f_latin, spacing=fs_sign * 0.18)
        B.spaced_text(dr, ((W - lw) // 2, H - int(H * 0.075)), latin, f_latin,
                      (0xE8, 0xD8, 0xA8), spacing=fs_sign * 0.18)

    # 7. 内框细线（可选）
    if frame:
        inset = int(min(W, H) * 0.045)
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(layer).rectangle([inset, inset, W - inset - 1, H - inset - 1],
                                        outline=(0xE8, 0xD8, 0xA8, 40), width=1)
        img.paste(layer, (0, 0), layer)

    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--l1", required=True)
    ap.add_argument("--l2", required=True)
    ap.add_argument("--eyebrow", default="")
    ap.add_argument("--sign", default="猫心书屋 · 重拾心的力量")
    ap.add_argument("--latin", default="MAOXIN BOOKSTORE  ·  RECOVER THE POWER OF THE HEART")
    ap.add_argument("--outdir", default="./cover")
    ap.add_argument("--frame", action="store_true")
    a = ap.parse_args()

    os.makedirs(a.outdir, exist_ok=True)

    wide = render(a.l1, a.l2, a.eyebrow, a.sign, 1800, 766,
                  fs_title=104, fs_eyebrow=28, fs_sign=30, wm_ink=248,
                  latin=a.latin, frame=a.frame)
    wide_path = B.save_png(wide, os.path.join(a.outdir, "cover_235.png"))

    sq = render(a.l1, a.l2, a.eyebrow, a.sign, 1080, 1080,
                fs_title=86, fs_eyebrow=26, fs_sign=27, wm_ink=230,
                latin=(a.latin.split("·")[0].strip() if a.latin else None),
                frame=a.frame)
    sq_path = B.save_png(sq, os.path.join(a.outdir, "cover_11.png"))

    for p in (wide_path, sq_path):
        print(p, os.path.getsize(p))


if __name__ == "__main__":
    main()
