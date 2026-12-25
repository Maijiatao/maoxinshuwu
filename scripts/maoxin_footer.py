# -*- coding: utf-8 -*-
"""猫心书屋 · 文末固定模块（每篇必带 / 二维码可选）。

设计依据：作者《00 公众号的定位.md》原文，文案固定，不随文章主题改动。
顺序固定：正文 → 【关于猫心书屋】 → 落款 → 【读书群引流（仅当提供二维码）】。

微信粘贴安全规则（都是实测踩过的坑）：
- 容器一律 <section>，不用 <div> 承载 background / border / padding。
- 居中写进每个 <p> 自己身上，父容器 text-align 会被微信剥掉。
- 图片居中用 display:block + margin:0 auto，不要在 p 上写 text-align:center；
  宽度用 max-width 不用 width:100%（否则触发「居中布局不一致」告警）。
- 细线用 border-top，不用 height:1px + background。
"""
import html

GREEN_DEEP = "#225131"
GREEN_H2 = "#1B4430"
INK_SOFT = "rgba(0,0,0,0.62)"
PAPER_TINT = "#F7F6F1"  # 暖纸白：像一张品牌名片，区别于目录浅绿 / 前言中性灰
GREY_TINT = "#F4F4F1"   # 二维码块用中性灰，与暖纸白的介绍块区分

ABOUT_LABEL = "关于猫心书屋"
ABOUT_LEAD = "「猫心书屋」是我的心灵归处"
ABOUT_PARAS = [
    ("它记录我的个人成长，也连接起我的精神世界与现实世界。", False),
    ("不考虑商业变现，只为了真实表达。", True),  # 品牌立场：加粗墨绿，视觉锤
    ("每周分享心理学、阅读与自我觉察，愿这些文字能带给你一点理解和疗愈，陪你慢慢重拾心的力量。", False),
    ("也许有一天，这些文字会汇编成书。也许有一天，这里会生长出一个「向内求」的成长共同体。", False),
]

GROUP_TITLE = "加入猫心读书群"
GROUP_LEAD = "想一起读书、一起向内求？欢迎加入猫心读书群。"
GROUP_HINT = "长按识别二维码，和我们一起慢慢读。"
GROUP_IMG_MAX = 220  # px，手机上二维码够扫又不喧宾夺主


def esc(t):
    return html.escape(t, quote=False)


def about_block():
    """固定介绍块：品牌名片式版式，不是平铺直叙的说明文。

    层次：栏目标签 → 品牌宣言（大字居中）→ 细线 → 品牌叙事（含一句墨绿加粗宣言）。
    底色用暖纸白 + 顶部墨绿粗线，和目录浅墨绿、前言中性灰都区分开。
    """
    rows = []
    for i, (text, emph) in enumerate(ABOUT_PARAS):
        mb = "0" if i == len(ABOUT_PARAS) - 1 else "11px"
        if emph:
            # 强调句单独成段落并整段加粗墨绿：微信会剥 strong 上的 style，
            # 写在 <p> 上才稳；同时它本身就是一句可截图转发的品牌宣言。
            st = (f'font-size:15px;line-height:1.85;letter-spacing:0.02em;'
                  f'color:{GREEN_DEEP};font-weight:700;text-align:justify;')
        else:
            st = (f'font-size:15px;line-height:1.85;letter-spacing:0.02em;'
                  f'color:rgba(0,0,0,0.76);text-align:justify;')
        rows.append(f'<p style="margin:0 0 {mb};{st}">{esc(text)}</p>')
    return (
        f'<section style="margin:3.4em 0 0;padding:26px 24px 28px;'
        f'background:{PAPER_TINT};border-top:3px solid {GREEN_DEEP};'
        f'border-bottom:1px solid rgba(34,81,49,0.18);">'
        f'<p style="margin:0 0 13px;font-size:12px;font-weight:700;'
        f'letter-spacing:0.3em;color:{GREEN_DEEP};text-align:center;">{ABOUT_LABEL}</p>'
        f'<p style="margin:0 0 18px;font-size:18px;font-weight:700;line-height:1.6;'
        f'letter-spacing:0.02em;color:{GREEN_H2};text-align:center;">{esc(ABOUT_LEAD)}</p>'
        f'<section style="width:46px;border-top:1px solid rgba(34,81,49,0.4);'
        f'margin:0 auto 20px;"></section>'
        f'{"".join(rows)}</section>')


def signature_block():
    """品牌落款：细线 + 猫心书屋 + 重拾心的力量。居中必须逐个 <p> 写。"""
    return (
        f'<section style="margin:2.6em 0 0;">'
        f'<section style="width:46px;border-top:1px solid rgba(34,81,49,0.4);'
        f'margin:0 auto 22px;"></section>'
        f'<p style="margin:0 0 9px;font-size:15px;font-weight:700;text-align:center;'
        f'color:{GREEN_DEEP};letter-spacing:0.34em;padding-left:0.34em;">猫心书屋</p>'
        f'<p style="margin:0;font-size:13px;color:{INK_SOFT};text-align:center;'
        f'letter-spacing:0.16em;padding-left:0.16em;">重拾心的力量</p>'
        f'</section>')


def reading_group_block(qr_url):
    """读书群引流块。只有作者提供二维码公网直链时才渲染，绝不占位、不放空图。

    二维码不圆角、不加边框，避免影响扫码识别；居中靠 img 自身 block+margin。
    """
    if not qr_url:
        return ""
    return (
        f'<section style="margin:2.8em 0 0;padding:22px 22px 26px;'
        f'background:{GREY_TINT};">'
        f'<p style="margin:0 0 12px;font-size:15px;font-weight:700;'
        f'letter-spacing:0.18em;color:{GREEN_DEEP};text-align:center;">{GROUP_TITLE}</p>'
        f'<p style="margin:0;font-size:14px;line-height:1.8;'
        f'color:rgba(0,0,0,0.76);text-align:center;">{esc(GROUP_LEAD)}</p>'
        f'<p style="margin:18px 0 10px;">'
        f'<img src="{esc(qr_url)}" style="max-width:{GROUP_IMG_MAX}px;height:auto;'
        f'display:block;margin:0 auto;" /></p>'
        f'<p style="margin:0;font-size:13px;line-height:1.8;color:{INK_SOFT};'
        f'text-align:center;">{esc(GROUP_HINT)}</p>'
        f'</section>')


def footer_block(qr_url=None):
    """完整文末：固定介绍 + 落款 +（可选）读书群二维码。"""
    return about_block() + signature_block() + reading_group_block(qr_url)
