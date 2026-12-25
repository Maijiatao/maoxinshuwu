# -*- coding: utf-8 -*-
"""猫心书屋 · 文末「点击一次揭开金句」卡（SVG + SMIL，单元素自触发）。

固定位置：文章正文最后一段之后、【关于猫心书屋】之前（`build_html.py` 的 `end` 分支自动插入）。

2026-12-25 定稿修订（务必别退回 2026-12-17 的双层同步动画写法）：
    实测定案：双层写法（卡背 opacity 淡出 + 外层翻转组 scale 同时 begin="click"）
    在正式发布后失效。按 2026 下半年公众号 SVG 逐标签实测规矩重写为最简「点一下揭开」：
      · 卡背与卡正面叠在同一坐标，卡背在上、不透明，初始只看到卡背；
      · 卡背 <g> 是**唯一**点击目标，身上只挂**一条** <animate>：
        attributeName="opacity" values="1;0" begin="touchstart; click"
        dur="0.42s" fill="freeze" restart="never"
      · 卡正面 <g pointer-events="none"> 静止在下层，卡背一淡出即露出金句；
      · 不做 3D/scale 翻面、不切回卡背、不做任何装饰性无限循环动画。

为什么这样写（微信实测规矩，每条都是推进草稿箱再拉回源码比对得出）：
    ✅ 保留：<animate> 的 opacity / transform、begin="click" / touchstart、restart="never"
    ❌ 删除：所有 id（「点 A 让 B 动」做不了）、<style>、JS、滤镜、渐变、clipPath、xlink:href
    ⚠ 一个元素只响应一次点击；opacity:0 的元素仍拦截点击，所以下层不写 pointer-events 抢焦点，
       卡正面显式 pointer-events="none"，保证点击永远命中卡背。
    ⚠ begin 必须同时声明 touchstart 与 click（微信官方《编辑器插件开发规范》1.7）；
       restart="never" 防止触摸后紧随的 click 二次触发。
    ⚠ 正文须控制在 1MB 内；发布链路不要过会洗 HTML 的工具。

卡背（初始面，2026-12-17「微光信笺」视觉母题，装饰全部静态化）：
    待拆开的细金线信封、封口星、双层细环、柔光星尘与涟漪；主文案分两行
    「轻触卡片，」27px 浅色 /「揭晓一句送给你的话」36px 加粗；底部小字「猫心书屋」+ 两侧细线。
    文字克制：不写金句、不加 eyebrow/副标题/额外落款；禁用「合上 / 翻开」书本隐喻。
卡正面（点开后露出）：
    「猫心书屋 · 每周一句」+ 金句 1–3 行（每行 ≤12 字，超出自动缩到 30px）
    + 「第 NNN 句」+ 落款。卡下不附海报位图、不写「长按保存」。

用法：
    import maoxin_flip_card as fc
    fc.flip_card_block(["两个人之间的事，", "尽量别把第三个人扯进来"], no="195")

发布前必做：
    python scripts/lint_for_wechat.py --html paste_to_wechat.html          # 静态规范检查
    python scripts/check_flip_survival.py --html <草稿箱/已发布页源码>      # 动画存活实证
"""
import html

SERIF = "'Noto Serif SC','Songti SC','STSong',serif"
SANS = "-apple-system,'PingFang SC','Microsoft YaHei',sans-serif"

# 卡背文案（固定，不随文章改动）：主文案分两行，别挤成一行
BACK_LINES = ["轻触卡片，", "揭晓一句送给你的话"]
BACK_SIGN = "猫心书屋"
# 卡正面固定小字
FRONT_EYEBROW = "猫心书屋 · 每周一句"
FRONT_SIGN = "猫心书屋"
FRONT_TAG = "重拾心的力量"


def esc(t):
    return html.escape(t, quote=False)


def _front_lines(lines):
    """卡正面金句行：≤12 字用 35px/72 行距；超过则 30px/64。返回 (texts, font-size, baselines)。"""
    n = len(lines)
    long_line = any(len(s) > 12 for s in lines)
    fs = 30 if long_line else 35
    lead = 64 if long_line else 72
    if n >= 3:
        y0 = 368
    elif n == 2:
        y0 = 404
    else:
        y0 = 452
    ys = [y0 + i * lead for i in range(n)]
    return lines, fs, ys


def _star(cx, cy, r, opacity=0.6):
    """卡背装饰用的静态四角小星。"""
    return (f'<g transform="translate({cx} {cy})"><path '
            f'd="M 0 {-r} L {r*0.22} {-r*0.22} L {r} 0 L {r*0.22} {r*0.22} '
            f'L 0 {r} L {-r*0.22} {r*0.22} L {-r} 0 L {-r*0.22} {-r*0.22} Z" '
            f'fill="#E8D8A8" opacity="{opacity}"/></g>')


def _glow(cx, cy, rx, ry, color, layers=9, alpha=0.026):
    """羽化光晕：多层同心低透明椭圆叠加，中心叠得最多、越往外层越少，形成平滑淡出。

    不用 <filter>/feGaussianBlur（微信常过滤滤镜），也不用 radialGradient + url(#id)
    （微信会删 id，渐变引用会失效）。纯椭圆叠加在微信里最稳。
    """
    out = []
    for i in range(1, layers + 1):
        k = i / layers
        out.append(f'<ellipse cx="{cx}" cy="{cy}" rx="{rx*k:.1f}" ry="{ry*k:.1f}" '
                   f'fill="{color}" opacity="{alpha:.3f}"/>')
    return "\n        ".join(out)


def _face_frame(show_rule=True):
    """两面共用的双层金线边框与顶部四角星；show_rule=False 用于卡背（不显示 eyebrow 短线）。"""
    rule = ('<rect x="-26" y="158" width="52" height="1" '
            'fill="#C9B46A" opacity="0.6"/>') if show_rule else ''
    return """
      <rect x="-320" y="0" width="640" height="860" rx="18" fill="{bg}"/>
      <rect x="-297" y="23" width="594" height="814" rx="10" fill="none" stroke="#C9B46A" stroke-width="1.2" opacity="0.55"/>
      <rect x="-285" y="35" width="570" height="790" rx="6" fill="none" stroke="#C9B46A" stroke-width="0.8" opacity="0.25"/>
      <path d="M 0 74 L 2.6 82 L 10 85 L 2.6 88 L 0 96 L -2.6 88 L -10 85 L -2.6 82 Z" fill="#E8D8A8" opacity="0.9"/>""" + rule


def flip_card_svg(lines, no="001"):
    """生成整张卡（卡背在上、卡正面在下）。lines 为 1–3 行金句。

    整张 SVG 只保留 1 个 <animate>，挂在卡背 <g> 上：点击一次，卡背 opacity 1→0 冻结，
    露出下方静止的卡正面。全程无 id、无脚本、无外部样式、无装饰循环动画。
    """
    lines = [s.strip() for s in lines if s and s.strip()][:3]
    if not lines:
        raise ValueError("点击揭开金句卡至少需要一行金句")
    texts, fs, ys = _front_lines(lines)
    front = "".join(
        f'<text x="0" y="{y}" text-anchor="middle" font-size="{fs}" fill="#F2E8CE"\n'
        f'            font-family="{SERIF}" font-weight="700" letter-spacing="2">{esc(s)}</text>\n      '
        for s, y in zip(texts, ys))
    # 卡背主文案：引导句轻、落点句重，形成节奏；全部静态
    back_lines = "".join(
        f'<text x="0" y="{y}" text-anchor="middle" font-size="{fs}" fill="{color}"\n'
        f'              font-family="{SERIF}" font-weight="{weight}" letter-spacing="{spacing}">{esc(s)}</text>\n        '
        for s, y, fs, color, weight, spacing in (
            (BACK_LINES[0], 458, 27, "#D7CEB5", 400, 4),
            (BACK_LINES[1], 520, 36, "#F2E8CE", 700, 2),
        ))
    return f"""
<svg viewBox="0 0 640 860" width="100%" xmlns="http://www.w3.org/2000/svg" style="display:block;">
  <g transform="translate(320 0)">
    <!-- ===== 卡正面（下层，静止，不接收点击；卡背淡出后自然显露）===== -->
    <g pointer-events="none">
      {_face_frame().format(bg="#143526")}
      <text x="0" y="138" text-anchor="middle" font-size="15" fill="#D9C887"
            font-family="{SANS}" letter-spacing="6">{esc(FRONT_EYEBROW)}</text>

      {front}
      <rect x="-34" y="600" width="68" height="1" fill="#C9B46A" opacity="0.65"/>
      <text x="0" y="650" text-anchor="middle" font-size="13" fill="#A9A48E"
            font-family="{SANS}" letter-spacing="4">第 {esc(str(no))} 句</text>

      <text x="0" y="730" text-anchor="middle" font-size="14" fill="#CFC6A8"
            font-family="{SANS}" letter-spacing="5">{esc(FRONT_SIGN)}</text>
      <text x="0" y="760" text-anchor="middle" font-size="11" fill="#8F9482"
            font-family="{SANS}" letter-spacing="4">{esc(FRONT_TAG)}</text>
    </g>

    <!-- ===== 卡背（上层，唯一点击目标）：微光信笺，点一下自己淡出 ===== -->
    <g>
      {_face_frame(show_rule=False).format(bg="#173D2B")}

      <!-- 背景明暗：四周深、信笺处亮；光晕多层叠加做羽化，边缘平滑淡出无硬边 -->
      <ellipse cx="0" cy="390" rx="282" ry="328" fill="#0C291C" opacity="0.18"/>
      <g opacity="0.86">
        {_glow(0, 282, 208, 172, "#62836A", layers=9, alpha=0.026)}
      </g>
      <g opacity="0.82">
        {_glow(0, 282, 138, 108, "#D6C58D", layers=8, alpha=0.020)}
      </g>

      <!-- 信笺外的两道细环，像尚未开启的微光 -->
      <circle cx="0" cy="282" r="103" fill="none" stroke="#D6C282" stroke-width="0.8" opacity="0.20"/>
      <circle cx="0" cy="282" r="87" fill="none" stroke="#D6C282" stroke-width="0.6" opacity="0.10"/>
      {_star(-104, 218, 5, 0.42)}
      {_star(110, 320, 4, 0.34)}
      {_star(84, 198, 3, 0.28)}

      <!-- 待拆开的信笺：封口处藏着一颗星 -->
      <g transform="translate(0 282)">
        <rect x="-68" y="-44" width="136" height="88" rx="6" fill="#1D4934"
              stroke="#D8C486" stroke-width="1.4"/>
        <path d="M -66 -38 L 0 8 L 66 -38" fill="none" stroke="#E2CE94"
              stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M -66 38 L -22 3 M 66 38 L 22 3" fill="none" stroke="#C9B46A"
              stroke-width="0.9" opacity="0.38"/>
        <circle cx="0" cy="9" r="14" fill="#C9B46A" opacity="0.16"
                stroke="#D8C486" stroke-width="0.7"/>
        <path d="M 0 1 L 2 7 L 8 9 L 2 11 L 0 17 L -2 11 L -8 9 L -2 7 Z"
              fill="#F0DEAC" opacity="0.88"/>
      </g>

      <!-- 两行文案：上轻下重 -->
      <g opacity="0.86">
        {back_lines}
      </g>

      <!-- 无文字的触控暗示：中心亮点与涟漪 -->
      <circle cx="0" cy="618" r="17" fill="none" stroke="#C9B46A" stroke-width="0.8" opacity="0.24"/>
      <circle cx="0" cy="618" r="4" fill="#E8D8A8" opacity="0.78"/>

      <!-- 底部落款：两侧细线，安静地收住画面 -->
      <rect x="-116" y="779" width="56" height="1" fill="#C9B46A" opacity="0.32"/>
      <rect x="60" y="779" width="56" height="1" fill="#C9B46A" opacity="0.32"/>
      <text x="0" y="784" text-anchor="middle" font-size="13" fill="#D9C887"
            font-family="{SANS}" letter-spacing="6">{esc(BACK_SIGN)}</text>

      <!-- 全卡唯一动画：点一下，卡背自己淡出并冻结，露出下层金句。
           begin 同时声明 touchstart 与 click（官方规范 1.7），restart="never" 只响应一次。 -->
      <animate attributeName="opacity" values="1;0" begin="touchstart; click"
        dur="0.42s" fill="freeze" restart="never"/>
    </g>
  </g>
</svg>
"""


def flip_card_block(lines, no="001"):
    """放进正文的整块：仅点击揭开 SVG，卡片下方不再附海报位图。

    微信安全写法：<section> 居中、max-width:330px，不用 width:100%、不写 text-align:center。

    历史：曾尝试在卡下方配「长按保存」金句海报位图，作者 2026-12-17 取消——
    不再渲染任何海报/<img>，poster 字段也已从 build_html 与 JSON 中移除。
    """
    return ('<section style="margin:0 auto;max-width:330px;">'
            + flip_card_svg(lines, no) + '</section>')
