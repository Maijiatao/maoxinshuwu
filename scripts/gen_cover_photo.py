#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""猫心书屋 · 实拍摄影封面。

默认 / 定稿版式 classic（作者 2026-12 指定，参考往期封面）：
  满幅摄影 + 正中白色大字（3–6 字，4 字最佳，字距 0.30em）
  + 下方「猫心书屋」小字（默认不加短横线；加 --sub-dash 变「- 猫心书屋 -」）。
  英文名 / 标签式封面：--title "Obsidian" --sub "让想法在笔记之间生长" --title-font sans。
  不压暗整幅、不加胶囊、不做左下分层标题，靠字重 + 字号 + 字影在照片上压白字。

备用版式（仅作者明确要换风格时用）：
  shidian  十点读书式：底部渐变压暗 + 左下多级标题 + 元信息 + 左上品牌胶囊。
  blurred  评判系统式：重虚焦/抽象底 + 正中宋体大字 + 「- 猫心书屋 -」，几乎无具体形体。

纪律：
  · 文字压照片必须做「阴影层」：先画一张模糊的黑色字影再叠白字，否则亮背景上读不出。
  · 只出 PNG。标题不做描边、不加发光，靠字重 + 字号 + 影调分层。
  · 图片里若有生成水印，裁切时从底部切掉；成品不允许残留水印。

用法：
  python gen_cover_photo.py --bg ./bg/xxx.png --title "攻击欲" \
      --trim-bottom 130 --outdir ./cover
  # 英文 / 副标题款：
  python gen_cover_photo.py --bg ./bg/xxx.png --title "Obsidian" \
      --sub "让想法在笔记之间生长" --title-font sans --outdir ./cover
"""
import argparse
import os
import random
import re
import sys

from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import maoxin_brand as B  # noqa: E402

W_WIDE, H_WIDE = 1800, 766          # 2.35:1
W_SQ, H_SQ = 1080, 1080             # 1:1
WHITE = (0xFA, 0xF7, 0xF0)
GOLD = (0xE8, 0xD8, 0xA8)           # 品牌金
META_C = (0xD9, 0xD2, 0xC2)
SUB_C = (0xF5, 0xEF, 0xE0)          # classic 副品牌字：暖白，别太黄
FONT_SANS_BOLD = "C:/Windows/Fonts/msyhbd.ttc"
EMPH_SCALE = 1.06                   # *强调词* 相对放大


# ---------------- 底图处理 ----------------
def load_bg(path, W, H, anchor="top", grain=0.035, vignette=0.22, blur=0.4,
            desat=0.0, seed=4321, trim_bottom=64):
    im = Image.open(path).convert("RGB")
    # 生成图右下角常带「AI生成」水印：先切掉底部一条，再做任何裁切
    if trim_bottom:
        im = im.crop((0, 0, im.width, im.height - trim_bottom))
    # 2.35:1 从顶部锚定裁切：底部通常有水印/杂物，顶部是主体
    target = W / H
    iw, ih = im.size
    if iw / ih > target:
        nh = ih
        nw = int(ih * target)
        x0 = (iw - nw) // 2
        box = (x0, 0, x0 + nw, nh)
    else:
        nw = iw
        nh = int(iw / target)
        y0 = 0 if anchor == "top" else (ih - nh) // 2
        box = (0, y0, nw, y0 + nh)
    im = im.crop(box).resize((W, H), Image.LANCZOS)

    if blur:
        im = im.filter(ImageFilter.GaussianBlur(blur))
    if desat:
        gray = im.convert("L").convert("RGB")
        im = Image.blend(im, gray, desat)

    # 暗角
    if vignette:
        vig = Image.new("L", (W, H), 0)
        ImageDraw.Draw(vig).ellipse([-int(W * 0.22), -int(H * 0.30),
                                     int(W * 1.22), int(H * 1.30)], fill=255)
        vig = vig.filter(ImageFilter.GaussianBlur(int(min(W, H) * 0.12)))
        im.paste(Image.new("RGB", (W, H), (0, 0, 0)), (0, 0),
                 vig.point(lambda p: int((255 - p) * vignette)))

    # 胶片颗粒
    if grain:
        rnd = random.Random(seed)
        px = im.load()
        for _ in range(int(W * H * grain)):
            x, y = rnd.randrange(W), rnd.randrange(H)
            r, g, b = px[x, y]
            k = rnd.choice((-1, 1)) * rnd.randint(1, 4)
            px[x, y] = (max(0, min(255, r + k)), max(0, min(255, g + k)), max(0, min(255, b + k)))
    return im


def text_shadow(img, items, alpha=125, radius=9):
    """先铺一层模糊黑字影，再叠白字。亮背景上白字不加影会直接糊掉。

    items: [(text, font, (x, baseline_y))] 或 [(text, font, (x, baseline_y), spacing)]，
    按基线绘制，混排不同字体时才不会上下错位；spacing 不为 0 时逐字排，和 spaced_text 对齐。
    """
    w, h = img.size
    shadow = Image.new("L", (w, h), 0)
    sd = ImageDraw.Draw(shadow)
    for item in items:
        if len(item) == 4:
            text, font, pos, spacing = item
        else:
            text, font, pos = item
            spacing = 0
        if spacing:
            x, y = pos
            for ch in text:
                sd.text((x, y), ch, font=font, fill=255, anchor="ls")
                x += sd.textlength(ch, font=font) + spacing
        else:
            sd.text(pos, text, font=font, fill=255, anchor="ls")
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius))
    img.paste(Image.new("RGB", (w, h), (0, 0, 0)), (0, 0),
              shadow.point(lambda p: int(p * alpha / 255)))


def gradient_scrim(img, start_ratio=0.42, strength=0.86):
    w, h = img.size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    y0 = int(h * start_ratio)
    for y in range(y0, h):
        t = (y - y0) / max(1, h - y0)
        a = int(255 * strength * (t ** 1.45))
        ld.line([(0, y), (w, y)], fill=(0, 0, 0, a))
    img.paste(layer, (0, 0), layer)


def corner_scrim(img, cx, cy, rx, ry, strength=0.55):
    """椭圆径向压暗：只压文字所在的那一角，不把整条底部压黑。

    整条底部强压暗会把画面下方的叙事主体（例如卡片、书页）一起吞掉，
    底图和文章的关系就没了。标题有字影兜底，角落给够暗就够。
    """
    w, h = img.size
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(int(min(rx, ry) * 0.55)))
    img.paste(Image.new("RGB", (w, h), (0, 0, 0)), (0, 0),
              mask.point(lambda p: int(p * strength)))


def brand_chip(img, x, y, scale=1.0, wm_px=96):
    """左上角品牌胶囊：半透明黑底 + 金色「猫心」字（不再重复写猫心书屋）。

    wm_px 是猫心字的像素高（按 W/1800 缩放）。62 太小像水印，96 才读得清是招牌。
    """
    w, h = img.size
    wm, wbb = B.wordmark_rgba(GOLD, int(wm_px * scale))
    ink_w, ink_h = wbb[2] - wbb[0], wbb[3] - wbb[1]
    pad_x, pad_y = int(wm_px * 0.36 * scale), int(wm_px * 0.20 * scale)
    chip_w = pad_x * 2 + ink_w
    chip_h = pad_y * 2 + ink_h
    # 不描边：1px 金线在照片上会变成一圈生硬的「相框」，而且和右侧那枚大水印抢戏。
    # 改成无描边的全圆角胶囊 + 更淡的底，logo 自己就是招牌，底只负责托住它。
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(layer).rounded_rectangle(
        [x, y, x + chip_w, y + chip_h], radius=chip_h // 2,
        fill=(0, 0, 0, 96))
    img.paste(layer, (0, 0), layer)
    img.paste(wm, (x + pad_x - wbb[0], y + pad_y - wbb[1]), wm)


def ghost_logo(img, cx, cy, ink_w, angle=-12.0, alpha=0.15, color=(0xF2, 0xE8, 0xCE)):
    """右侧半透明、歪着放的大号「猫心」水印。

    品牌不只靠左上角那枚小胶囊：把 logo 放大、倾斜、压到 15% 不透明度，
    变成画面里的一块「纹理」，比规规矩矩摆着更耐看，也不抢标题。
    """
    wm, bb = B.wordmark_rgba(color, int(ink_w))
    wm = wm.crop((bb[0], bb[1], bb[2], bb[3]))          # 只留墨迹，旋转后定位才准
    S = 2                                                # 2× 超采样旋转，避免边缘锯齿
    big = wm.resize((wm.width * S, wm.height * S), Image.LANCZOS)
    big = big.rotate(angle, expand=True, resample=Image.BICUBIC)
    rot = big.resize((max(1, big.width // S), max(1, big.height // S)), Image.LANCZOS)
    rot.putalpha(rot.split()[3].point(lambda p: int(p * alpha)))
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    layer.alpha_composite(rot, (int(cx - rot.width / 2), int(cy - rot.height / 2)))
    img.paste(layer, (0, 0), layer)


# ---------------- 标题：分层 + 强调 ----------------
def parse_line(line):
    """'打造*人生级操作系统*' → [('打造', False), ('人生级操作系统', True)]"""
    out = []
    for part in re.split(r"(\*[^*]+\*)", line):
        if not part:
            continue
        if len(part) > 2 and part.startswith("*") and part.endswith("*"):
            out.append((part[1:-1], True))
        else:
            out.append((part, False))
    return out


def font_of(kind, size):
    return B.title_font(size, "Black") if kind == "serif" else B.font(FONT_SANS_BOLD, size)


def rich_width(d, runs, size, kind):
    return sum(d.textlength(t, font=font_of(kind, int(size * (EMPH_SCALE if e else 1.0))))
               for t, e in runs)


def fit_size(d, runs, size, kind, max_w, min_size):
    while size > min_size and rich_width(d, runs, size, kind) > max_w:
        size -= 1
    return size


def style_shidian(img, headline_lines, meta="", eyebrow="", kind="serif",
                  logo=False, logo_angle=-12.0, logo_alpha=0.15, chip=True):
    """十点读书式（v2）：底部压暗 + 左下分层标题 + 元信息 + 左上胶囊 + 右侧倾斜水印。"""
    W, H = img.size
    square = abs(W - H) < 10

    # 底部只轻压（保住画面下方的叙事主体），真正压暗集中在左下文字角
    gradient_scrim(img, start_ratio=0.46 if not square else 0.58,
                   strength=0.66 if not square else 0.70)
    corner_scrim(img, W * 0.24, H * (0.74 if not square else 0.78),
                 W * 0.50, H * (0.52 if not square else 0.40),
                 strength=0.58 if not square else 0.62)
    if logo:
        if square:
            ghost_logo(img, W * 0.66, H * 0.24, W * 0.42, logo_angle, logo_alpha)
        else:
            ghost_logo(img, W * 0.775, H * 0.40, W * 0.34, logo_angle, logo_alpha)
    if chip:
        brand_chip(img, int(W * 0.045), int(H * (0.085 if not square else 0.06)),
                   scale=W / 1800.0)

    d = B.probe_draw()
    max_w = W * 0.80 if not square else W * 0.84
    x0 = int(W * (0.055 if not square else 0.062))

    # 字号分层：最后一行是落点，最大；前面几行是引导句，小一档
    n = len(headline_lines)
    sizes = []
    for i, ln in enumerate(headline_lines):
        runs = parse_line(ln)
        if n == 1:
            base = W * 0.050
        else:
            base = W * (0.054 if i == n - 1 else 0.036)
        if square:
            base *= 1.10
        sizes.append(fit_size(d, runs, int(base), kind, max_w, int(W * 0.024)))

    fs_eyebrow = int(W * (0.0170 if not square else 0.021))
    fs_meta = int(W * (0.0150 if not square else 0.0185))
    gap_eyebrow = int(W * 0.018)
    gap_meta = int(W * 0.020)
    line_gap = int(W * 0.008)

    # 自下而上排：meta → 最后一行 → … → eyebrow。
    # 每行占一个固定行盒、文字在盒内垂直居中——衬线字体的 ascent 比行高大得多，
    # 直接拿 baseline 递减会让相邻两行叠在一起（第一版就翻车了）。
    block_bottom = H - int(H * (0.105 if not square else 0.085))
    y = block_bottom
    meta_base = y
    y -= int(fs_meta * 1.30) + gap_meta
    baselines = [None] * n
    for i in range(n - 1, -1, -1):
        box_h = int(sizes[i] * 1.30)
        box_top = y - box_h
        asc, desc = font_of(kind, sizes[i]).getmetrics()
        baselines[i] = box_top + (box_h - (asc + desc)) // 2 + asc
        y = box_top - line_gap

    # eyebrow + 金色短线
    shadow_items, draw_items = [], []
    if eyebrow:
        eb_box = int(fs_eyebrow * 1.75)
        eb_top = y - eb_box
        asc, desc = B.font(B.FONT_YAHEI, fs_eyebrow).getmetrics()
        eb_base = eb_top + (eb_box - (asc + desc)) // 2 + asc
        rule_w = int(W * 0.042)
        B.fade_rule(img, x0, x0 + rule_w, eb_base - int(fs_eyebrow * 0.36), peak=215,
                    color=GOLD, decay=0.0)
        eb_font = B.font(B.FONT_YAHEI, fs_eyebrow)
        eb_x = x0 + rule_w + int(W * 0.012)
        shadow_items.append((eyebrow, eb_font, (eb_x, eb_base)))
        draw_items.append((eyebrow, eb_font, (eb_x, eb_base), GOLD))

    # 标题各段（按 run 拆开，强调词换色 + 略放大）
    for i, ln in enumerate(headline_lines):
        cx = x0
        for text, emph in parse_line(ln):
            f = font_of(kind, int(sizes[i] * (EMPH_SCALE if emph else 1.0)))
            shadow_items.append((text, f, (cx, baselines[i])))
            draw_items.append((text, f, (cx, baselines[i]),
                               GOLD if emph else (WHITE if i == n - 1 else (0xEE, 0xEA, 0xE0))))
            cx += d.textlength(text, font=f)

    if meta:
        fm = B.font(B.FONT_YAHEI, fs_meta)
        shadow_items.append((meta, fm, (x0, meta_base)))
        draw_items.append((meta, fm, (x0, meta_base), META_C))

    text_shadow(img, shadow_items, alpha=150, radius=int(W * 0.005))
    dr = ImageDraw.Draw(img)
    for text, f, pos, fill in draw_items:
        dr.text(pos, text, font=f, fill=fill, anchor="ls")


def _classic_font(kind, size):
    """classic / blurred 的标题字体：serif=思源宋体 Black（缺字体自动兜底），sans=雅黑粗体。"""
    return B.title_font(size, "Black") if kind == "serif" else B.font(FONT_SANS_BOLD, size)


def style_classic(img, title, sub="猫心书屋", kind="serif", sub_dash=False, tracking=None):
    """往期同款（作者 2026-12 定稿默认）：满幅摄影 + 正中白色大字 + 下方小字落款。

    - 标题 3–6 字（4 字最佳），中文宽字距 0.30em；英文名自动收紧到 0.06em。
    - 不压暗整幅、不加黑色遮罩：白字靠 text_shadow 字影 + 轻暗角在照片上站住。
    - 下方默认「猫心书屋」（宽字距、无短横线）；--sub-dash 才是往期「- 猫心书屋 -」款。
    - 标题过长时自动缩字号，保证不顶到左右 14% 安全边。
    """
    W, H = img.size
    square = abs(W - H) < 10
    d = B.probe_draw()

    is_latin = bool(re.fullmatch(r"[\x20-\x7E]+", title.strip()))
    if tracking is None:
        tracking = 0.06 if is_latin else 0.30

    # 标题字号：4 字以内基准 0.098W；5 字以上基准 0.086W，再按实际宽度自动收缩
    base = W * (0.098 if len(title) <= 4 else 0.086)
    if square:
        base *= 1.28
    fs = int(base)
    max_w = W * 0.86
    ft = _classic_font(kind, fs)
    while fs > int(W * 0.045) and B.spaced_width(d, title, ft, spacing=fs * tracking) > max_w:
        fs -= 2
        ft = _classic_font(kind, fs)
    tw = B.spaced_width(d, title, ft, spacing=fs * tracking)
    cap = d.textbbox((0, 0), title, font=ft)
    cap_h = cap[3] - cap[1]

    # 下方小字：默认「猫心书屋」，也允许传副标题（如 Obsidian 那类「让想法在笔记之间生长」）
    st = f"- {sub} -" if sub_dash else sub
    fs_sub = int(W * (0.0215 if not square else 0.027))
    sub_track = fs_sub * (0.42 if sub_dash else 0.55)
    fsub = B.font(B.FONT_YAHEI, fs_sub)
    while fs_sub > int(W * 0.014) and B.spaced_width(d, st, fsub, spacing=sub_track) > W * 0.80:
        fs_sub -= 1
        fsub = B.font(B.FONT_YAHEI, fs_sub)
        sub_track = fs_sub * (0.42 if sub_dash else 0.55)
    sw = B.spaced_width(d, st, fsub, spacing=sub_track)
    sub_h = d.textbbox((0, 0), st, font=fsub)[3]

    gap = int(H * (0.075 if not square else 0.055))
    group_h = cap_h + gap + sub_h
    # 往期封面标题略高于正中（视觉重心偏上 2.5%），完全居中会显得下沉；方图不需要偏
    ty = (H - group_h) // 2 - cap[1] - int(H * (0.025 if not square else 0.0))
    tx = (W - tw) // 2
    sx = (W - sw) // 2
    sy = ty + cap[1] + cap_h + gap

    # 字影用基线坐标，spaced_text 用 top-left 落笔：这里补上 ascent，阴影与正文才对齐
    asc_t = ft.getmetrics()[0]
    asc_s = fsub.getmetrics()[0]
    text_shadow(img, [(title, ft, (tx, ty + asc_t), fs * tracking),
                      (st, fsub, (sx, sy + asc_s), sub_track)],
                alpha=120, radius=int(W * 0.006))
    dr = ImageDraw.Draw(img)
    B.spaced_text(dr, (tx, ty), title, ft, WHITE, spacing=fs * tracking)
    B.spaced_text(dr, (sx, sy), st, fsub, SUB_C, spacing=sub_track)


def style_blurred(img, title, sub="猫心书屋", tracking=0.34):
    """评判系统式：宋体细字重 + 更宽字距，字更小、更疏。"""
    W, H = img.size
    d = B.probe_draw()
    fs = int(W * 0.098)
    ft = B.title_font(fs, "Medium")
    tw = B.spaced_width(d, title, ft, spacing=fs * tracking)
    cap = d.textbbox((0, 0), title, font=ft)
    cap_h = cap[3] - cap[1]

    fsub = B.font(B.FONT_YAHEI, int(W * 0.0175))
    st = f"- {sub} -"
    sw = B.spaced_width(d, st, fsub, spacing=int(W * 0.012))
    sub_h = d.textbbox((0, 0), st, font=fsub)[3]

    gap = int(H * 0.085)
    group_h = cap_h + gap + sub_h
    ty = (H - group_h) // 2 - cap[1]
    tx, sx = (W - tw) // 2, (W - sw) // 2
    sy = ty + cap[1] + cap_h + gap

    dr = ImageDraw.Draw(img)
    B.spaced_text(dr, (tx, ty), title, ft, WHITE, spacing=fs * tracking)
    B.spaced_text(dr, (sx, sy), st, fsub, META_C, spacing=int(W * 0.012))


def compose(bg_path, style, title, sub, headline, meta, W, H, out_path, anchor="top",
            eyebrow="", kind="serif", logo=True, logo_angle=-12.0, logo_alpha=0.15,
            trim_bottom=64, sub_dash=False):
    img = load_bg(bg_path, W, H, anchor=anchor, trim_bottom=trim_bottom,
                  desat=0.35 if style == "blurred" else 0.0)
    if style == "classic":
        style_classic(img, title, sub, kind=kind, sub_dash=sub_dash)
    elif style == "blurred":
        style_blurred(img, title, sub)
    elif style == "shidian":
        style_shidian(img, headline, meta, eyebrow, kind, logo, logo_angle, logo_alpha)
    else:
        raise SystemExit(f"未知版式: {style}")
    B.save_png(img, out_path)
    print(out_path, os.path.getsize(out_path), img.size)
    return out_path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bg", required=True)
    ap.add_argument("--style", default="classic", choices=["classic", "blurred", "shidian"],
                    help="classic 为作者定稿默认（往期正中大字）；shidian / blurred 仅在明确换风格时用")
    ap.add_argument("--title", default="人生系统", help="classic/blurred 用：3–6 字短标题，4 字最佳")
    ap.add_argument("--sub", default="猫心书屋",
                    help="classic 下方小字；默认「猫心书屋」，也可传副标题如「让想法在笔记之间生长」")
    ap.add_argument("--sub-dash", action="store_true",
                    help="classic 下方小字加短横线，变成「- 猫心书屋 -」（评判系统款）")
    ap.add_argument("--title-font", default="serif", choices=["serif", "sans"],
                    help="serif=思源宋体 Black（默认，书卷气）；sans=雅黑粗体（纯粹快乐 / Obsidian 款）")
    ap.add_argument("--headline", default="",
                    help="仅 shidian 用，两行用 | 分隔；*星号* 包住的词变金色并略放大")
    ap.add_argument("--eyebrow", default="", help="仅 shidian 用：标题上方的小字，如「万字长文」")
    ap.add_argument("--meta", default="")
    ap.add_argument("--logo", action="store_true",
                    help="仅 shidian 用：右侧半透明倾斜「猫心」大水印（默认关闭）")
    ap.add_argument("--logo-angle", type=float, default=-12.0)
    ap.add_argument("--logo-alpha", type=float, default=0.15)
    ap.add_argument("--trim-bottom", type=int, default=64,
                    help="裁切前先切掉底部多少像素（生成图右下角有 AI 水印）")
    ap.add_argument("--outdir", default="./cover")
    a = ap.parse_args()

    os.makedirs(a.outdir, exist_ok=True)
    lines = [s for s in a.headline.split("|") if s]
    if a.style == "shidian" and not lines:
        lines = [a.title]  # 没给 headline 就退回用 --title 作单行标题，别出空标题

    kw = dict(eyebrow=a.eyebrow, kind=a.title_font, logo=a.logo,
              logo_angle=a.logo_angle, logo_alpha=a.logo_alpha, trim_bottom=a.trim_bottom,
              sub_dash=a.sub_dash)
    wide = compose(a.bg, a.style, a.title, a.sub, lines, a.meta,
                   W_WIDE, H_WIDE, os.path.join(a.outdir, f"cover_{a.style}_235.png"), **kw)
    sq = compose(a.bg, a.style, a.title, a.sub, lines, a.meta,
                 W_SQ, H_SQ, os.path.join(a.outdir, f"cover_{a.style}_11.png"),
                 anchor="center", **kw)
    return wide, sq


if __name__ == "__main__":
    main()
