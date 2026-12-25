# -*- coding: utf-8 -*-
"""发布前静态体检：找出「浏览器里好看、粘进公众号就掉样式」的写法。

起因是两次真实翻车：
1. 首图写了 text-align:center + display:block + width:100% → 微信「内容结构检测」报
   「居中布局不一致（#1.4 width）」。
2. 目录与文末落款用 <div> 承载 background / border-left / text-align → 微信把这些
   装饰样式整组剥掉，手机上目录变白底、落款变左对齐。

用法：
    python scripts/lint_for_wechat.py --html paste_to_wechat.html
退出码 0 = 干净，1 = 有问题。
"""
import argparse
import re
import sys

CSS_WITH_STYLE = re.compile(r"<(div|span)([^>]*style=\"[^\"]*\"[^>]*)>", re.I)
IMG_TAG = re.compile(r"<img[^>]*>", re.I)
SECTION_STYLE = re.compile(r"<section([^>]*style=\"[^\"]*\")[^>]*>", re.I)


def lint(html):
    issues = []

    # 1) div 承载装饰样式：微信会剥掉 background / border / padding / text-align
    for m in CSS_WITH_STYLE.finditer(html):
        tag, attrs = m.group(1).lower(), m.group(2)
        if tag == "div":
            risky = [p for p in ("background", "border", "text-align", "border-radius")
                     if p in attrs]
            if risky:
                issues.append(
                    f'<div> 上写了 {"、".join(risky)}：微信粘贴会剥离，改用 <section>')

    # 2) 图片宽度用 width:100%
    for m in IMG_TAG.finditer(html):
        tag = m.group(0)
        if re.search(r"width\s*:\s*100%", tag) and "max-width" not in tag:
            issues.append('<img> 用了 width:100%：窄屏会溢出，改用 max-width:100%')

    # 3) 声明居中却又把图片设成块级（微信判「居中布局不一致」）
    for m in re.finditer(r"<p[^>]*text-align\s*:\s*center[^>]*>\s*<img[^>]*display\s*:\s*block", html, re.I):
        issues.append('同一段里 text-align:center 与 img display:block 并存：微信判「居中布局不一致」，居中改用 block + margin:0 auto')

    # 4) text-align 只在 section/div 上写、内部 p 没有 → 微信剥掉父级后就不居中了
    for m in SECTION_STYLE.finditer(html):
        attrs = m.group(1)
        if "text-align" not in attrs:
            continue
        # 取该 section 的内容范围（粗略：到下一个 section 结束或 3000 字）
        start = m.end()
        chunk = html[start:start + 3000]
        if "<p" in chunk and not re.search(r"<p[^>]*text-align", chunk):
            issues.append('<section>/<div> 上写了 text-align，但内部 <p> 没写：父级被剥离后会失焦，居中要写进每个 <p>')

    # 5) 用 height+background 画细线（空元素高度常被微信吃掉）
    if re.search(r"<section[^>]*height\s*:\s*1px[^>]*background", html, re.I):
        issues.append('细线用 height:1px + background 画：微信用空元素高度不可靠，改用 border-top')

    # 6) 文末点击揭开金句卡：按 2026 下半年公众号 SVG 逐标签实测规矩检查
    #    微信删所有 id、不支持「点 A 让 B 动」、一个元素只响应一次点击；
    #    双层同步动画（卡背淡出 + 外层 scale）已实测在正式发布后失效。
    for m in re.finditer(r"<svg\b[^>]*>.*?</svg>", html, re.I | re.S):
        svg = m.group(0)
        if "轻触卡片" not in svg:
            continue
        for label, pat in (
            ("id 属性", r"\bid\s*="),
            ("<style> 标签", r"<\s*style\b"),
            ("<script> 标签", r"<\s*script\b"),
            ("滤镜/渐变/clipPath", r"\b(?:filter|url\(#|xlink:href|clipPath)\b"),
            ("装饰性无限循环动画", r'repeatCount\s*=\s*["\']indefinite'),
            ("<animateTransform> 双层翻面", r"<\s*animateTransform\b"),
            ("跨元素同步触发 click+ / id.click", r'begin\s*=\s*["\'][^"\']*(?:click\+|\w+\.click)'),
        ):
            if re.search(pat, svg, re.I):
                issues.append(f'点击卡 SVG 含{label}：微信会删 id/样式/滤镜或不支持跨元素触发，改用单元素 opacity 淡出')

        anims = re.findall(r"<\s*animate\b[^>]*>", svg, re.I)
        if not anims:
            issues.append('点击卡没有 <animate>：卡背会变成永远点不动的静态卡')
        else:
            if len(anims) != 1:
                issues.append(f'点击卡有 {len(anims)} 条 <animate>：一个元素只响应一次点击，多动画同步不可靠，只保留卡背 1 条')
            for a in anims:
                if not re.search(r'begin\s*=\s*["\'][^"\']*touchstart[^"\']*click', a, re.I):
                    issues.append('点击卡 begin 未同时声明 touchstart 与 click：违反官方规范 1.7，手机触摸/PC 点击无法兼顾')
                if not re.search(r'restart\s*=\s*["\']never', a, re.I):
                    issues.append('点击卡缺少 restart="never"：触摸后紧随的 click 可能二次触发')
                if not re.search(r'fill\s*=\s*["\']freeze', a, re.I):
                    issues.append('点击卡缺少 fill="freeze"：动画结束后卡背会弹回')

    # 7) 正文体积（微信正文上限 1MB）
    if len(html.encode("utf-8")) > 1024 * 1024:
        issues.append('HTML 超过 1MB：微信正文存不下，压缩图片/精简 SVG')

    return issues


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--html", required=True)
    a = ap.parse_args()
    html = open(a.html, encoding="utf-8").read()
    issues = lint(html)

    if not issues:
        print(f"✓ {a.html}：未发现微信会剥离的写法")
        return 0

    # 同类问题合并计数，别刷屏
    from collections import Counter
    c = Counter(issues)
    print(f"✗ {a.html}：发现 {len(issues)} 处风险")
    for msg, n in c.most_common():
        print(f"  [{n}×] {msg}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
