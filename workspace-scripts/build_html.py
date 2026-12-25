# -*- coding: utf-8 -*-
"""
按「武志红」式排版骨架 + 猫心书屋品牌墨绿，把 blocks 渲染成可粘贴进公众号的完整 HTML。
2026-12 作者定稿参数：
  正文 16px / line-height:1.85 / letter-spacing:0.034em / rgba(0,0,0,0.9) / 左右 8px
  一级小节标题 H2：19px / 700 / 居中 / 墨绿 #1B4430（字距 0.08em）
  重点句 = 独立成段 + bold + 强调色
  小标题靠「居中 + 颜色 + 字重 + 字距」建立层级，不再用 22px 左竖线大字
"""
import json, os, html, re, importlib.util

BASE = os.path.dirname(os.path.abspath(__file__))

# 文末固定模块（关于猫心书屋 / 落款 / 可选读书群二维码）的唯一事实来源在排版技能里，
# 工作区脚本只负责加载它，避免两处文案各改各的。
FOOTER_PATH = os.path.expanduser(
    "~/.workbuddy/skills/maoxin-wechat-format/scripts/maoxin_footer.py")
_spec = importlib.util.spec_from_file_location("maoxin_footer", FOOTER_PATH)
footer = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(footer)

# 文末翻转金句卡（正文结束与「关于猫心书屋」之间的互动块）
FLIP_PATH = os.path.expanduser(
    "~/.workbuddy/skills/maoxin-wechat-format/scripts/maoxin_flip_card.py")
_fspec = importlib.util.spec_from_file_location("maoxin_flip_card", FLIP_PATH)
flip_card = importlib.util.module_from_spec(_fspec)
_fspec.loader.exec_module(flip_card)

# ---------------- 品牌与排版令牌 ----------------
GREEN_DEEP = "#225131"   # logo 实测深墨绿（竖线 / 金句 / 落款）
GREEN_H2   = "#1B4430"   # 小节标题专用：比 GREEN_DEEP 再深一档，和正文近黑拉开明度差
GREEN_MID  = "#2F5D50"   # 规范墨绿（三级标题）
INK        = "rgba(0,0,0,0.9)"      # 正文近黑
INK_SOFT   = "rgba(0,0,0,0.62)"     # 辅助文字
RULE       = "#E4EAE5"              # 细分隔线
TINT       = "#F5F8F5"              # 浅墨绿底

# 字体栈：与武志红正文实测抓到的 font-family 完全一致（2026-12 核对）
# 顺序有讲究：mp-quote 是微信内部字体别名（公众号内解析为系统字体，浏览器跳过），
# PingFang SC 提前到 system-ui 之前保证 iOS 必落苹方，YaHei UI 放在 YaHei 前吃 Win10 原生。
FONT = ('mp-quote,"PingFang SC",system-ui,-apple-system,BlinkMacSystemFont,'
        '"Helvetica Neue","Hiragino Sans GB","Microsoft YaHei UI","Microsoft YaHei",'
        'Arial,sans-serif')

# 需要墨绿强调的金句（其余金句用黑色加粗）
GREEN_QUOTES = [
    "笔记怎么分类，最大的作用就是要让自己看得懂、符合自己的使用习惯，而不是让别人觉得很酷。",
    "对于每天都要做的事，阻力越小越好。阻力越小，越容易坚持下去。",
]

H2_SET = {
    "卡片盒笔记法与Obsidian", "为什么是Obsidian?", "新手小白遇到的第一个坎",
    "如何搭建完美的文件夹体系", "万能的插件市场", "最后的一点建议",
}

# 海报：公网直链（言序 static 域名，实测 200 可访问）
POSTER_MAP = {
    "真正让我们变得更好的，不是工具，而是使用它的过程中慢慢养成的好习惯。":
        "https://yanxuvip.cn/static/mcp/20261213/a1ab271c8c38.jpg",
}


def esc(t):
    return html.escape(t, quote=False)


def rich_text(t):
    """安全输出行内加粗标记：只认 **...**，其余文本先转义再拼 strong。"""
    out = []
    for i, part in enumerate(str(t).split("**")):
        if i % 2 == 1:
            out.append(f'<strong style="font-weight:700;">{esc(part)}</strong>')
        else:
            out.append(esc(part))
    return "".join(out)


def p_lead(t):
    # 非前言区的导语段：比正文略大一点点的编者按，16px / 1.9
    return (f'<p style="margin:0 0 1.9em;font-size:16px;line-height:1.9;'
            f'letter-spacing:0.03em;color:rgba(0,0,0,0.85);text-align:justify;">{rich_text(t)}</p>')


def p_meta(t):
    # 版次、作者、字数这类元信息：小灰字，不与正文争视觉权重
    # 「第 N 篇原创 / 全文 X 字」这行居中：它是封面下的元信息，左右对齐会显得像正文残留
    return (f'<p style="margin:0 0 1.7em;font-size:14px;line-height:1.7;'
            f'letter-spacing:0.02em;color:rgba(0,0,0,0.45);text-align:center;">{esc(t)}</p>')


# 前言区间（含首尾、0 基）：文章开头那段导语 + 它的配图，到「第 N 篇原创文章」图注为止。
# 作者要的前言就是这一段（不是图注之后那些铺垫段落）。整体套一层浅灰底。
INTRO_SPAN = (0, 1)
GREY_TINT = "#F4F4F1"   # 前言灰底：中性暖灰，与目录的浅墨绿底 #F5F8F5 区分开


def intro_block(items):
    """前言块：导语段 + 配图，套一个灰底 section。
    items 按原顺序为 ("lead", 文字) / ("image", url)。

    必须用 <section>：微信会把 <div> 上的 background/padding 整组剥掉。
    字号 15.5px——导语比正文 16px 小一档，读起来像「编者按」而不是正文开头。
    """
    rows = []
    last = len(items) - 1
    for i, (kind, val) in enumerate(items):
        mb = "0" if i == last else "1.3em"
        if kind == "lead":
            rows.append(
                f'<p style="margin:0 0 {mb};font-size:15.5px;line-height:1.9;'
                f'letter-spacing:0.03em;color:rgba(0,0,0,0.82);text-align:justify;">{rich_text(val)}</p>')
        else:
            rows.append(
                f'<p style="margin:0;"><img src="{val}" style="max-width:100%;'
                f'height:auto;display:block;margin:0 auto;border-radius:4px;" /></p>')
    return (f'<section style="margin:0 0 0.6em;padding:24px 22px 22px;'
            f'background:{GREY_TINT};">{"".join(rows)}</section>')


def p_body(t):
    return (f'<p style="margin:0 0 1.35em;font-size:16px;line-height:1.85;'
            f'letter-spacing:0.034em;color:{INK};text-align:justify;">{rich_text(t)}</p>')


def h2(t):
    """一级小节标题（作者 2026-12 定稿）：居中、19px、墨绿 #1B4430、字距 0.08em。
    正文 16px 后，19px 仍比正文大 19%；居中 + 墨绿 + 字重 + 字距四重信号，
    即使微信剥掉某一项，仍与两端对齐的近黑正文一眼区分。
    不再用旧版「22px + 左竖线 + 底部细线」——作者明确改为居中 18–19px。
    """
    return (f'<h2 style="margin:2.1em 0 1.1em;padding:0;'
            f'font-size:19px;font-weight:700;line-height:1.5;'
            f'letter-spacing:0.08em;color:{GREEN_H2};text-align:center;">{esc(t)}</h2>')


def h3(t):
    """二级小标题（作者 2026-12-17 定稿）：左对齐、17px、700，纯黑，不再加前置竖线。"""
    return (f'<h3 style="margin:2.05em 0 0.9em;font-size:17px;font-weight:700;'
            f'line-height:1.7;letter-spacing:0.03em;color:rgba(0,0,0,0.92);'
            f'text-align:left;">{esc(t)}</h3>')


def p_quote(t, green=False):
    color = GREEN_DEEP if green else "rgba(0,0,0,0.92)"
    return (f'<p style="margin:1.75em 0;font-size:16px;line-height:1.85;'
            f'letter-spacing:0.034em;font-weight:700;color:{color};'
            f'text-align:justify;">{rich_text(t)}</p>')


def p_img(url):
    return (f'<p style="margin:1.8em 0;text-align:center;line-height:0;">'
            f'<img src="{url}" style="max-width:100%;height:auto;'
            f'border-radius:5px;border:1px solid {RULE};" /></p>')


def cover_url():
    """正文首图用的封面图。由工作区 cover_url.txt 提供一行地址（公网直链或本地文件名）。"""
    p = os.path.join(BASE, "cover_url.txt")
    if os.path.exists(p):
        return open(p, encoding="utf-8").read().strip()
    return ""


HEAD_BANNER = os.path.expanduser(
    "~/.workbuddy/skills/maoxin-wechat-format/assets/head_banner.gif")


def head_sticker_url():
    """开头品牌横幅动画：默认每篇都带（V1 光带擦除版，技能内置）。

    工作区 head_sticker.txt 可覆盖：写一行公网直链/本地文件名即可换图或换版；
    写 none/off 才关闭。没有该文件或写空 → 自动把技能内置的 head_banner.gif
    复制到工作区并返回相对文件名，保证预览页能看到。
    """
    import shutil
    p = os.path.join(BASE, "head_sticker.txt")
    if os.path.exists(p):
        v = open(p, encoding="utf-8").read().strip()
        if v.lower() in ("none", "off", "0", "-"):
            return ""
        if v:
            return v
    if os.path.exists(HEAD_BANNER):
        dst = os.path.join(BASE, "head_banner.gif")
        if not os.path.exists(dst) or os.path.getsize(dst) != os.path.getsize(HEAD_BANNER):
            shutil.copyfile(HEAD_BANNER, dst)
        return "head_banner.gif"
    return ""


def p_head_sticker(url):
    """封面之后、导语之前的品牌横幅动画：撑满正文整行、无边框圆角。

    动画为 1080×280 横幅，max-width:100% 让它在手机正文里撑满一横屏宽度；
    居中靠 display:block + margin:0 auto（不写 text-align，避免微信结构检测告警）。
    """
    return (f'<p style="margin:0 0 1.6em;">'
            f'<img src="{url}" style="max-width:100%;height:auto;display:block;'
            f'margin:0 auto;" /></p>')


def p_cover(url):
    """封面头图放正文最前方：公众号后台「封面和摘要 → 从正文选择」可直接点中它设为封面。

    写法受微信「内容结构检测」约束（踩过的坑）：
    - 不能同时写 text-align:center + display:block + width:100%，微信判「居中布局不一致」并报 #1.4 width。
    - 宽度一律用 max-width:100% 不用 width:100%，否则不同屏幕宽度下会溢出。
    - 居中交给 display:block + margin:0 auto，不靠 text-align。
    - 不加圆角/边框/阴影——裁封面时会把边框一起带进去。
    """
    return (f'<p data-cover="1" style="margin:0 0 2.1em;">'
            f'<img src="{url}" style="max-width:100%;height:auto;display:block;'
            f'margin:0 auto;" /></p>')


def block_toc(items):
    """目录块。容器必须用 <section> 不能用 <div>：
    微信粘贴时会把 <div> 上的 background / border-left / padding 整组剥掉（实测，
    手机上目录变成白底无竖线）。<section> 是公众号编辑器的原生布局元素，装饰样式能留住。
    """
    rows = "".join(
        f'<p style="margin:0 0 8px;font-size:15px;line-height:1.8;'
        f'color:rgba(0,0,0,0.76);letter-spacing:0.02em;">'
        f'<span style="color:{GREEN_DEEP};font-weight:700;">{i:02d}</span>'
        f'&nbsp;&nbsp;{rich_text(t)}</p>'
        for i, t in enumerate(items, 1))
    return (f'<section style="margin:2.2em 0;padding:22px 24px;background:{TINT};'
            f'border-left:3px solid {GREEN_DEEP};">'
            f'<p style="margin:0 0 14px;font-size:13px;font-weight:700;'
            f'color:{GREEN_DEEP};letter-spacing:0.22em;">目 录</p>{rows}</section>')


def block_end():
    """品牌落款，实现已移到技能脚本 maoxin_footer.py，此处保留旧调用入口。"""
    return footer.signature_block()


def reading_group_qr_url():
    """读书群二维码公网直链：工作区 reading_group_qr.txt 一行一个 URL。
    作者没提供就返回空串，引流块整块不渲染（绝不占位、不放空图）。
    """
    p = os.path.join(BASE, "reading_group_qr.txt")
    if not os.path.exists(p):
        return ""
    return open(p, encoding="utf-8").read().strip()


def flip_card_static_url():
    """降级开关（默认关闭）：工作区 `flip_card_static.txt` 写一行图片地址时，
    文末改渲染「静态金句卡正面」位图，不再渲染 SVG 点击卡。

    用途：当发布链路把 SMIL 动画洗掉（`check_flip_survival.py` 报不通过）时，
    把备用 PNG 传成公网直链写进这个文件，重跑 build_html.py + gen_paste_page.py，
    即可让所有通道都看到完整金句。删掉这个文件重跑 = 恢复点击揭开卡。
    """
    p = os.path.join(BASE, "flip_card_static.txt")
    if os.path.exists(p):
        return open(p, encoding="utf-8").read().strip()
    return ""


def p_flip_static(url):
    """静态卡正面：与点击卡同宽的居中块，图不加圆角/边框，微信安全写法。"""
    return (f'<section style="margin:3.2em auto 0.4em;max-width:330px;">'
            f'<p style="margin:0;"><img src="{url}" style="max-width:100%;'
            f'height:auto;display:block;margin:0 auto;" /></p></section>')


def flip_card_payload():
    """文末翻转金句卡数据：工作区 `maoxin_flip_card.json`（{"lines": ["…","…","…"], "no": "001"}）。
    金句由编辑从全文中挑选，或基于全文提炼的一句温暖祝福与启发；没提供就不渲染整张卡，
    绝不占位。位置固定：正文最后一段之后、【关于猫心书屋】之前。
    """
    p = os.path.join(BASE, "maoxin_flip_card.json")
    if not os.path.exists(p):
        return None
    data = json.load(open(p, encoding="utf-8"))
    lines = [s.strip() for s in data.get("lines", []) if s and s.strip()]
    if not lines:
        return None
    return {"lines": lines[:3], "no": data.get("no", "001")}


def build(blocks, title, intro_span=None):
    """intro_span: 可选 [首, 末]（0 基），供没有配图、只有一段导语的文章把灰底收在导语本身。"""
    out = []
    cu = cover_url()
    if cu:
        out.append(p_cover(cu))  # 封面头图永远在正文最前，供后台设为封面
    hs = head_sticker_url()
    if hs:
        out.append(p_head_sticker(hs))  # 封面之后、导语之前的品牌动画贴图
    i0, i1 = intro_span if intro_span else INTRO_SPAN
    intro = []
    for idx, b in enumerate(blocks):
        t = b.get("type")
        # 前言（导语段 + 配图）整体收进一个灰底 section，而不是逐段加底
        if i0 <= idx <= i1 and t in ("lead", "image"):
            intro.append((t, b["content"] if t == "lead" else b["data"]["url"]))
            if idx == i1:
                out.append(intro_block(intro))
            continue
        if t == "lead":
            out.append(p_lead(b["content"]))
        elif t == "heading":
            c = b["content"].strip()
            level = (b.get("data") or {}).get("level")
            # 新稿：md_to_blocks 会把 ## 标成 level=2、### 标成 level=3，直接按层级走；
            # 旧 blocks 没有 level 时退回 H2_SET 兼容。
            if level == 2 or (level is None and c in H2_SET):
                out.append(h2(c))
            else:
                out.append(h3(c))
        elif t == "paragraph":
            c = b["content"]
            if re.match(r"^第\s*\d+\s*篇原创", c) or re.match(r"^作者\s*[|｜：]", c):
                out.append(p_meta(c))
            else:
                out.append(p_body(c))
        elif t == "quote":
            c = b["content"].strip()
            if c == "猫心书屋 · 重拾心的力量":
                continue  # 品牌落款改由 block_end 统一处理
            out.append(p_quote(c, green=c in GREEN_QUOTES))
            if c in POSTER_MAP:
                out.append(p_img(POSTER_MAP[c]))
        elif t == "image":
            out.append(p_img(b["data"]["url"]))
        elif t == "list":
            out.append(block_toc(b["data"]["items"]))
        elif t == "end":
            # 文末固定顺序：点击揭开金句卡（或降级静态卡）→ 关于猫心书屋 → 落款 →（有二维码才）读书群引流
            fs_url = flip_card_static_url()
            if fs_url:
                out.append(p_flip_static(fs_url))
            else:
                fc = flip_card_payload()
                if fc:
                    # 卡片上方留白由自己的 margin-top 给，与正文末段自然隔开
                    out.append('<section style="margin:3.2em auto 0.4em;max-width:330px;">'
                               + flip_card.flip_card_block(fc["lines"], fc["no"])
                               + '</section>')
            out.append(footer.about_block())
            out.append(block_end())
            out.append(footer.reading_group_block(reading_group_qr_url()))
    return out


def main():
    data = json.load(open(os.path.join(BASE, "maoxin_blocks_v2.json"), encoding="utf-8"))
    body = "\n".join(build(data["blocks"], data["title"], data.get("intro_span")))
    title = data["title"]

    # 可粘贴片段（只含正文，供复制进公众号编辑器）
    frag = (f'<section style="max-width:677px;margin:0 auto;padding:0 8px;'
            f'color:{INK};font-size:16px;line-height:1.85;letter-spacing:0.034em;'
            f'font-family:{FONT};">\n{body}\n</section>')
    open(os.path.join(BASE, "maoxin_article_fragment.html"), "w", encoding="utf-8").write(frag)

    # 预览页（模拟公众号阅读界面）
    page = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<style>
  body{{margin:0;padding:32px 16px 80px;background:#EDEDED;font-family:{FONT};}}
  .phone{{max-width:677px;margin:0 auto;background:#fff;padding:40px 32px 56px;
         border-radius:2px;box-shadow:0 1px 3px rgba(0,0,0,.08);}}
  .h1{{margin:0 0 10px;font-size:23px;font-weight:700;line-height:1.45;
       color:#111;letter-spacing:0.01em;}}
  .meta{{margin:0 0 30px;font-size:13px;color:#999;letter-spacing:0.06em;}}
  h2,h3{{font-weight:700;}}
</style></head><body>
<div class="phone">
  <h1 class="h1">{esc(title)}</h1>
  <p class="meta">猫心书屋 · 重拾心的力量</p>
  {body}
</div>
</body></html>"""
    open(os.path.join(BASE, "maoxin_preview.html"), "w", encoding="utf-8").write(page)
    print("OK  blocks:", len(data["blocks"]))
    print("fragment bytes:", os.path.getsize(os.path.join(BASE, "maoxin_article_fragment.html")))


if __name__ == "__main__":
    main()
