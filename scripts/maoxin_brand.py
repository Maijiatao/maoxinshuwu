#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""猫心书屋 · 品牌视觉底座（金句海报 / 封面头图 共用）。

所有尺寸都以 1080 宽为基准设计；换画布时用 scale 参数等比放大，
不要把坐标硬编码到新画布上，否则叶影会被拉伸、线条变粗。

字体：华文新魏（书法金句）、思源宋体 Heavy（封面主标题）、微软雅黑（落款/小字）
素材：assets/wordmark_crop.png（墨绿「猫心」字）、assets/logo.jpg。注意：旧版月猫剪影已弃用删除，不要再引用。
"""
import math
import os
import random
from functools import lru_cache

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

# ---------------- 品牌色 ----------------
BRAND = (0x22, 0x51, 0x31)        # 墨绿（logo 实测）
BRAND_DARK = (0x14, 0x33, 0x1F)
CREAM_Q = (0xF2, 0xE8, 0xCE)      # 金句正文奶油色
CREAM_S = (0xDD, 0xCE, 0xAB)      # 落款浅金
LINE_C = (0xEE, 0xE4, 0xC6)       # 发丝线
LEAF_CORE = (0xA8, 0xD6, 0x66)    # 叶影主体（叠在墨绿底上峰值≈104,154,72）
LEAF_VEIN = (0xC4, 0xE6, 0x92)
GOLD_BASE = (0xD2, 0xBE, 0x5A)
GOLD_HI = (0xF2, 0xE8, 0xB4)

# ---------------- 字体 ----------------
FONT_WEI = "C:/Windows/Fonts/STXINWEI.TTF"
# ⚠️ 不要用 "Source Han Serif SC Heavy (TrueType).ttf"：该文件缺空格与「」的字形，
#    PIL 会画成豆腐块方框。标题一律用 NotoSerifSC-VF 并设 Black 字重。
FONT_TITLE = "C:/Windows/Fonts/NotoSerifSC-VF.ttf"
# 兜底：不是每台机器都装了 NotoSerifSC-VF。依次退到华文中宋（最接近 Heavy 的宋体）、
# 华文宋体、微软雅黑粗体；有一款能读就不会让封面生成整条链路挂掉。
FONT_TITLE_FALLBACKS = [
    "C:/Windows/Fonts/STZHONGS.TTF",
    "C:/Windows/Fonts/STSONG.TTF",
    "C:/Windows/Fonts/msyhbd.ttc",
]
FONT_YAHEI = "C:/Windows/Fonts/msyh.ttc"
FONT_YAHEI_BOLD = "C:/Windows/Fonts/msyhbd.ttc"
FONT_SONG = "C:/Windows/Fonts/STSONG.TTF"

ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")
REF_W, REF_H = 1080, 620          # 叶影坐标的参考画布

NO_LINE_START = set("，。、；：？！）」』”’…—·%")
NO_LINE_END = set("（「『“‘")


def font(path, size):
    return ImageFont.truetype(path, size)


@lru_cache(maxsize=8)
def _title_font_path():
    """返回本机可用的标题字体路径；都没有就退回微软雅黑粗体。"""
    for p in [FONT_TITLE] + FONT_TITLE_FALLBACKS:
        if os.path.exists(p):
            return p
    return FONT_YAHEI_BOLD


def title_font(size, weight="Black"):
    """封面主标题：优先 Noto Serif SC 可变字体（Black，最重），缺字体时自动退到
    华文中宋 / 华文宋体 / 微软雅黑粗体，保证任何 Windows 机器都能出图。"""
    path = _title_font_path()
    f = ImageFont.truetype(path, size)
    if path == FONT_TITLE:
        try:
            f.set_variation_by_name(weight)
        except Exception:
            pass
    return f


def fit_title(lines, size, max_w, draw, weight="Black", min_size=38):
    """按最长一行自动缩字号，保证不顶边（封面左右至少留 8% 安全边）。"""
    while size > min_size:
        f = title_font(size, weight)
        if max(draw.textlength(l, font=f) for l in lines) <= max_w:
            return f, size
        size -= 2
    return title_font(min_size, weight), min_size


def probe_draw():
    return ImageDraw.Draw(Image.new("RGB", (8, 8)))


# ---------------- 底色 ----------------
def make_bg(w, h, grain=0.045, seed=20261213, vignette=0.07, gradient=0.18):
    """墨绿竖向渐变 + 径向暗角 + 极细噪点，避免纯色塑料感。"""
    img = Image.new("RGB", (w, h))
    dr = ImageDraw.Draw(img)
    for y in range(h):
        t = y / max(1, h - 1)
        c = tuple(int(BRAND[i] * (1 - gradient * t) + BRAND_DARK[i] * (gradient * t))
                  for i in range(3))
        dr.line([(0, y), (w, y)], fill=c)

    if vignette > 0:
        vig = Image.new("L", (w, h), 0)
        ImageDraw.Draw(vig).ellipse([-int(w * 0.28), -int(h * 0.34),
                                     int(w * 1.28), int(h * 1.34)], fill=255)
        vig = vig.filter(ImageFilter.GaussianBlur(int(min(w, h) * 0.10)))
        dark = Image.new("RGB", (w, h), (0, 0, 0))
        img.paste(dark, (0, 0), vig.point(lambda p: int((255 - p) * vignette)))

    if grain > 0:
        rnd = random.Random(seed)
        px = img.load()
        for _ in range(int(w * h * grain)):
            x, y = rnd.randrange(w), rnd.randrange(h)
            r, g, b = px[x, y]
            k = rnd.choice((-1, 1)) * rnd.randint(1, 3)
            px[x, y] = (max(0, min(255, r + k)), max(0, min(255, g + k)), max(0, min(255, b + k)))
    return img


# ---------------- 叶影 ----------------
def _leaf_polygon(L, Wd, pad, steps=200):
    top, bot = [], []
    for i in range(steps + 1):
        t = i / steps
        w = (math.sin(math.pi * (t ** 0.84)) ** 1.10) * Wd / 2
        top.append((t * L, -w))
        bot.append((t * L, w))
    return [(x + pad, y + Wd / 2 + pad) for x, y in top + bot[::-1]]


def _leaf_masks(length, width, ss=3):
    L, Wd = length * ss, width * ss
    pad = 6 * ss
    size = (L + 2 * pad, Wd + 2 * pad)
    body = Image.new("L", size, 0)
    ImageDraw.Draw(body).polygon(_leaf_polygon(L, Wd, pad), fill=255)

    vein = Image.new("L", size, 0)
    vd = ImageDraw.Draw(vein)
    vd.line([(pad + 2 * ss, pad + Wd / 2), (pad + L - 2 * ss, pad + Wd / 2)],
            fill=255, width=int(1.2 * ss))
    for k in (0.22, 0.38, 0.54, 0.70):
        cx = pad + L * k
        half = (math.sin(math.pi * (k ** 0.84)) ** 1.10) * Wd / 2
        for s in (-1, 1):
            vd.line([(cx, pad + Wd / 2),
                     (cx + L * 0.09, pad + Wd / 2 + s * half * 0.72)],
                    fill=255, width=max(1, int(0.8 * ss)))

    small = (size[0] // ss, size[1] // ss)
    body = body.resize(small, Image.LANCZOS)
    vein = vein.resize(small, Image.LANCZOS)
    return body, Image.composite(vein, Image.new("L", small, 0), body)


# (cx, cy, 长, 宽, 角度, 主体强度, 叶脉强度, 模糊) —— 参考画布 1080×620
LEAVES = [
    (94, 26, 244, 78, -17, 0.72, 0.18, 2.2),
    (24, 98, 200, 66, -58, 0.64, 0.16, 2.6),
    (-18, 4, 154, 54, 32, 0.58, 0.14, 2.0),
    (214, 58, 152, 52, -26, 0.52, 0.12, 2.8),
    (146, 150, 112, 38, -45, 0.20, 0.06, 5.5),
    (284, 10, 94, 32, -2, 0.13, 0.04, 6.5),
]


def leaf_layer(w, h, seed=7788, intensity=1.0):
    """左上角树叶光影。返回 (body_mask, vein_mask)，尺寸已缩放到目标画布。

    关键：全程用 L 蒙版，最后一次性 paste 纯色。
    RGBA 贴图旋转会衰减 alpha，并且多层半透明叠加会起灰雾。
    """
    rw, rh = REF_W, REF_H
    body_acc = Image.new("L", (rw, rh), 0)
    vein_acc = Image.new("L", (rw, rh), 0)

    stem = Image.new("L", (rw, rh), 0)
    ImageDraw.Draw(stem).line([(-90, -84), (18, 0), (98, 52), (188, 104), (276, 148)],
                              fill=255, width=3, joint="curve")
    body_acc = ImageChops.lighter(
        body_acc, stem.filter(ImageFilter.GaussianBlur(4.5)).point(lambda p: int(p * 0.22)))

    rnd = random.Random(seed)
    for cx, cy, length, width, ang, a_body, a_vein, blur in LEAVES:
        body, vein = _leaf_masks(length, width)
        lowres = Image.new("L", (10, 10))
        lowres.putdata([rnd.randint(150, 255) for _ in range(100)])
        mottle = lowres.resize(body.size, Image.BICUBIC)
        body = body.filter(ImageFilter.GaussianBlur(blur)).point(
            lambda p, a=a_body: int(p * a * intensity))
        body = ImageChops.multiply(body, mottle)
        vein = vein.filter(ImageFilter.GaussianBlur(blur * 1.1)).point(
            lambda p, a=a_vein: int(p * a * intensity))
        body = body.rotate(ang, resample=Image.BICUBIC, expand=True)
        vein = vein.rotate(ang, resample=Image.BICUBIC, expand=True)
        pos = (int(cx - body.width / 2), int(cy - body.height / 2))
        body_acc.paste(ImageChops.lighter(
            body_acc.crop((pos[0], pos[1], pos[0] + body.width, pos[1] + body.height)),
            body), pos)
        vein_acc.paste(ImageChops.lighter(
            vein_acc.crop((pos[0], pos[1], pos[0] + vein.width, pos[1] + vein.height)),
            vein), pos)

    body_acc = body_acc.filter(ImageFilter.GaussianBlur(0.8))
    vein_acc = vein_acc.filter(ImageFilter.GaussianBlur(1.2))
    if (w, h) != (rw, rh):
        body_acc = body_acc.resize((w, h), Image.LANCZOS)
        vein_acc = vein_acc.resize((w, h), Image.LANCZOS)
    return body_acc, vein_acc


def add_leaf_shadow(img, intensity=1.0):
    w, h = img.size
    body, vein = leaf_layer(w, h, intensity=intensity)
    img.paste(Image.new("RGB", (w, h), LEAF_CORE), (0, 0), body)
    img.paste(Image.new("RGB", (w, h), LEAF_VEIN), (0, 0), vein)
    return img


# ---------------- 线条 ----------------
def fade_rule(img, x_in, x_out, y, peak=252, color=LINE_C, decay=0.62):
    """发丝线：内端满亮、外端渐隐（alpha=(1-t)^0.62），1px。"""
    w, h = img.size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    sgn = 1 if x_out > x_in else -1
    n = max(1, abs(int(x_out - x_in)))
    for i in range(n + 1):
        t = i / n
        a = (1 - t) ** decay * min(1.0, t * 30)
        ld.line([(x_in + sgn * i, y), (x_in + sgn * i, y)], fill=color + (int(peak * a),))
    img.paste(layer, (0, 0), layer)


def gold_rule(img, cx, y_top, half=62, thickness=2.6, scale=1.0):
    """金色分隔线：4 倍超采样 + 圆角 + 中间提亮，成品 3px 高。"""
    w, h = img.size
    S = 4
    bw = max(8, int(half * 2 * scale))
    bar = Image.new("RGBA", (bw * S, 5 * S), (0, 0, 0, 0))
    ImageDraw.Draw(bar).rounded_rectangle(
        [0, S, bw * S - 1, S + thickness * S], radius=1.3 * S, fill=GOLD_BASE + (255,))
    bar = bar.resize((bw, 5), Image.LANCZOS)

    grad = Image.new("L", bar.size, 0)
    gd = ImageDraw.Draw(grad)
    for x in range(bar.width):
        t = x / max(1, bar.width - 1)
        gd.line([(x, 0), (x, bar.height)], fill=int(255 * (math.sin(math.pi * t) ** 0.55) * 0.95))
    hi = Image.new("RGBA", bar.size, GOLD_HI + (0,))
    hi.putalpha(Image.composite(grad, Image.new("L", bar.size, 0), bar.split()[3]))

    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ox = cx - bar.width // 2
    layer.paste(bar, (ox, y_top), bar)
    layer.alpha_composite(hi, (ox, y_top))
    img.paste(layer, (0, 0), layer)


# ---------------- 文字 ----------------
@lru_cache(maxsize=4)
def wordmark_rgba(target, ink_width):
    """墨绿「猫心」字样 → 目标色透明贴图，按墨迹宽度（不含留白）精确缩放。"""
    base = Image.open(os.path.join(ASSETS, "wordmark_crop.png")).convert("RGBA")
    px = base.load()
    for y in range(base.height):
        for x in range(base.width):
            r, g, b, _ = px[x, y]
            lum = (r + g + b) / 3
            alpha = max(0, min(255, int((235 - lum) * 2.2)))
            px[x, y] = target[0], target[1], target[2], alpha
    # 按 alpha 的墨迹宽高缩放，保证不同尺寸下笔画视觉重量一致
    bb = base.split()[3].getbbox()
    ink_w = bb[2] - bb[0]
    scale = ink_width / ink_w
    im = base.resize((max(1, int(base.width * scale)), max(1, int(base.height * scale))),
                     Image.LANCZOS)
    return im, tuple(int(v * scale) for v in bb)


def balanced_wrap(text, fnt, max_w, draw, hard_break=None):
    """平衡折行：DP 最小化各行长度方差 + 中文避头尾。返回行列表。"""
    if hard_break:
        return [s for s in hard_break]
    chars = list(text)
    n = len(chars)
    cache = {}

    def lw(i, j):
        key = (i, j)
        if key not in cache:
            cache[key] = draw.textlength("".join(chars[i:j]), font=fnt)
        return cache[key]

    minlines, cnt, i = 1, 1, 0
    while True:
        while cnt < n and lw(i, cnt + 1) <= max_w:
            cnt += 1
        if cnt >= n:
            break
        i, cnt = cnt, cnt + 1
        minlines += 1

    best = None
    INF = float("inf")
    for target in range(minlines, minlines + 2):
        dp = [[INF] * (n + 1) for _ in range(target + 1)]
        prev = [[-1] * (n + 1) for _ in range(target + 1)]
        dp[0][0] = 0
        for k in range(1, target + 1):
            for j in range(1, n + 1):
                for i2 in range(j):
                    if dp[k - 1][i2] == INF:
                        continue
                    if chars[i2] in NO_LINE_START or chars[j - 1] in NO_LINE_END:
                        continue
                    w = lw(i2, j)
                    if w > max_w:
                        continue
                    cost = dp[k - 1][i2] + (max_w - w) ** 2
                    if cost < dp[k][j]:
                        dp[k][j], prev[k][j] = cost, i2
        if dp[target][n] < INF and (best is None or dp[target][n] < best[0]):
            best = (dp[target][n], target)
    if best is None:
        return [text]

    target = best[1]
    cuts, j = [], n
    for k in range(target, 0, -1):
        i2 = prev[k][j]
        cuts.append((i2, j))
        j = i2
    cuts.reverse()
    return ["".join(chars[i2:j2]) for i2, j2 in cuts]


def spaced_text(draw, xy, text, fnt, fill, spacing=0):
    """带字距的居左文字（PIL 无 letter-spacing，只能逐字排）。"""
    x, y = xy
    for ch in text:
        draw.text((x, y), ch, font=fnt, fill=fill)
        x += draw.textlength(ch, font=fnt) + spacing
    return x


def spaced_width(draw, text, fnt, spacing=0):
    return sum(draw.textlength(ch, font=fnt) for ch in text) + spacing * max(0, len(text) - 1)


def save_png(img, path):
    """必须存 PNG：JPEG 4:2:0 抽样会把 1px 发丝线染成灰绿。"""
    img.save(path, optimize=True)
    return path
