# -*- coding: utf-8 -*-
"""生成「一键复制」页：正文区可直接 Ctrl+A 复制为富文本，粘贴进公众号编辑器保留全部样式。
   —— 言序会剥离结构性 HTML（只留 strong 等行内标签），故排版改为富文本粘贴。"""
import json, os, importlib.util

BASE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("bh", os.path.join(BASE, "build_html.py"))
bh = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bh)

d = json.load(open(os.path.join(BASE, "maoxin_blocks_v2.json"), encoding="utf-8"))
body = "\n".join(bh.build(d["blocks"], d["title"], d.get("intro_span")))
title = d["title"]

# 复制区容器：不限制宽度（公众号自带容器），只承载基础字体与颜色
CONTAINER = (f'<section id="article" style="color:{bh.INK};font-size:16px;'
             f'line-height:1.85;letter-spacing:0.034em;font-family:{bh.FONT};">')

page = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>复制到公众号 · {bh.esc(title)}</title>
<style>
  *{{box-sizing:border-box;}}
  body{{margin:0;background:#F2F3F2;font-family:{bh.FONT};-webkit-font-smoothing:antialiased;}}
  .bar{{position:sticky;top:0;z-index:50;background:#fff;border-bottom:1px solid #E4EAE5;
       padding:14px 20px;display:flex;align-items:center;gap:14px;flex-wrap:wrap;
       box-shadow:0 1px 4px rgba(0,0,0,.04);}}
  .btn{{appearance:none;border:0;cursor:pointer;border-radius:6px;padding:11px 22px;
       font-size:15px;font-weight:700;letter-spacing:.04em;color:#fff;background:{bh.GREEN_DEEP};
       font-family:inherit;transition:background .15s;}}
  .btn:hover{{background:#1a3f27;}}
  .btn.ok{{background:#2F5D50;}}
  .hint{{font-size:13px;color:#7A857E;letter-spacing:.01em;line-height:1.6;}}
  .hint b{{color:{bh.GREEN_DEEP};}}
  .paper{{max-width:720px;margin:26px auto 70px;background:#fff;padding:38px 30px 50px;
         border-radius:2px;box-shadow:0 2px 10px rgba(0,0,0,.06);}}
  .paper .h1{{margin:0 0 8px;font-size:23px;font-weight:700;line-height:1.45;color:#111;}}
  .paper .meta{{margin:0 0 30px;font-size:13px;color:#9AA49E;letter-spacing:.06em;}}
  .tip{{max-width:720px;margin:18px auto 0;padding:14px 18px;background:#FFF9E8;
       border-left:3px solid #D9B45A;border-radius:0 4px 4px 0;font-size:13px;
       color:#6B5A2E;line-height:1.75;}}
  .tip code{{background:#fff;padding:1px 5px;border-radius:3px;font-size:12px;}}
</style></head>
<body>

<div class="bar">
  <button class="btn" id="copyBtn" onclick="copyArticle()">复制全文（点击后去公众号粘贴）</button>
  <span class="hint" id="status">复制的是<b>富文本</b>，字号/颜色/色块/圆角都会保留</span>
</div>

<div class="tip">
  操作：点上方按钮 → 打开公众号编辑器 → <code>Ctrl+V</code> 粘贴。<br>
  <b>封面</b>：正文第一张图就是封面，后台「封面和摘要 → 从正文选择」点它即可；另用「上传封面」补 2.35:1 与 1:1 两版。<br>
  <b>文末</b>：已固定附「关于猫心书屋」；作者提供二维码时，全文最后附读书群引流。<br>
  粘贴后请检查<b>那张墨绿金句海报</b>是否显示；若显示为空白或灰框，手动把海报 PNG 拖进正文替换。
</div>

<div class="paper">
  <h1 class="h1">{bh.esc(title)}</h1>
  <p class="meta">猫心书屋 · 重拾心的力量</p>
  {CONTAINER}
{body}
  </section>
</div>

<script>
function copyArticle() {{
  var el = document.getElementById('article');
  var sel = window.getSelection();
  sel.removeAllRanges();
  var range = document.createRange();
  range.selectNodeContents(el);
  sel.addRange(range);
  var ok = false;
  try {{ ok = document.execCommand('copy'); }} catch (e) {{ ok = false; }}
  sel.removeAllRanges();

  var st = document.getElementById('status');
  var btn = document.getElementById('copyBtn');
  if (ok) {{
    btn.textContent = '已复制 ✓  去公众号按 Ctrl+V';
    btn.classList.add('ok');
    st.innerHTML = '样式已完整写入剪贴板，共 ' +
      el.querySelectorAll('p,h2,h3,div,img').length + ' 个排版元素';
    setTimeout(function () {{
      btn.textContent = '再次复制';
    }}, 4000);
  }} else {{
    st.innerHTML = '自动复制被浏览器拦截了，请手动 <b>Ctrl+A</b> 全选页面正文 → <b>Ctrl+C</b>';
  }}
}}
</script>
</body></html>"""

open(os.path.join(BASE, "paste_to_wechat.html"), "w", encoding="utf-8").write(page)
print("ok  bytes:", os.path.getsize(os.path.join(BASE, "paste_to_wechat.html")))
print("正文元素:", body.count("<p "), "p /", body.count("<h2"), "h2 /",
      body.count("<h3"), "h3 /", body.count("<img"), "img")
