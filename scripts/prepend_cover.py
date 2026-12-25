# -*- coding: utf-8 -*-
"""把封面头图插到正文最前方（幂等）。

为什么：公众号后台「封面和摘要 → 从正文选择」只能从正文里挑图。封面图必须在正文
第一张，否则每次都要单独上传一遍。

用法：
    python scripts/prepend_cover.py --html paste_to_wechat.html \
        --url https://yanxuvip.cn/static/cover/20261213/xxxx.jpg

默认锚点 id="article"（复制页的正文容器）。重复执行只会替换 src，不会插两张。
"""
import argparse
import re
import sys

MARK = 'data-cover="1"'

# 微信「内容结构检测」会对 text-align:center + display:block + width:100% 的组合报
# 「居中布局不一致（#1.4 width）」。居中改用 block + margin auto，宽度用 max-width。
TMPL = ('<p data-cover="1" style="margin:0 0 2.1em;">'
        '<img src="{url}" style="max-width:100%;height:auto;display:block;'
        'margin:0 auto;" /></p>')


def prepend(html, url, anchor):
    """在 anchor 元素的起始标签之后插入封面；已存在则只替换图片地址。"""
    if MARK in html:
        pat = re.compile(r'(<p data-cover="1"[^>]*>\s*<img src=")([^"]+)(")')
        if not pat.search(html):
            sys.exit("已有 data-cover 标记但没找到对应 img，请手工检查")
        return pat.sub(lambda m: m.group(1) + url + m.group(3), html, count=1), "replaced"

    i = html.find(anchor)
    if i < 0:
        sys.exit(f'找不到锚点 {anchor}；用 --anchor 指定正文容器的特征串')
    j = html.find(">", i)
    if j < 0:
        sys.exit(f"锚点 {anchor} 后没有闭合尖括号，HTML 可能不完整")
    return html[:j + 1] + TMPL.format(url=url) + html[j + 1:], "inserted"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--html", required=True, help="要修改的 HTML 文件（就地写回）")
    ap.add_argument("--url", required=True, help="封面的公网直链")
    ap.add_argument("--anchor", default='id="article"', help="正文容器特征串")
    a = ap.parse_args()

    src = open(a.html, encoding="utf-8").read()
    out, action = prepend(src, a.url, a.anchor)
    open(a.html, "w", encoding="utf-8").write(out)
    print(f"{action}: {a.html}  ({len(src)} → {len(out)} bytes)")


if __name__ == "__main__":
    main()
