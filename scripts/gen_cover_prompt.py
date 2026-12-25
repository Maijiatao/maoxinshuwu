# -*- coding: utf-8 -*-
"""按文章主题推导封面底图提示词（给 ImageGen 用）。

封面版式是固定的（品牌一致性），但**底图必须每篇随主题换**。这个脚本把「文章讲什么」
映射成 3 条可直接投喂图像模型的英文提示词：同一主题、三种机位/光线，挑一条最像的。

用法：
    python scripts/gen_cover_prompt.py --title "如何用 Obsidian 打造人生级操作系统"
    python scripts/gen_cover_prompt.py --title "孩子为什么突然不想上学" --json
"""
import argparse
import json
import re

# 主题 → 场景键。顺序即优先级，先匹配先赢。
RULES = [
    # 卡片盒 / 知识图谱 / 第二大脑：必须是能一眼指认的物件，不能退化成泛泛的书桌
    (("卡片盒", "zettelkasten", "知识图谱", "第二大脑", "obsidian", "笔记法", "卡片笔记",
      "知识库", "知识管理", "双链"), "cardbox"),
    (("笔记", "工具", "效率", "软件", "插件", "工作流", "系统", "方法", "卡片",
      "学习", "读书方法", "知识"), "desk"),
    (("情绪", "焦虑", "内耗", "抑郁", "恐惧", "压力", "愤怒", "委屈", "崩溃", "emo",
      "羞耻", "悲伤"), "rain"),
    (("关系", "亲密", "婚姻", "伴侣", "恋爱", "分手", "父母", "亲子", "孩子", "家庭",
      "婆媳", "朋友"), "chairs"),
    (("孤独", "一个人", "独处", "安静", "沉默", "无人", "漂泊"), "window"),
    (("成长", "改变", "勇气", "边界", "拒绝", "自我", "重启", "开始", "选择", "决定"), "sprout"),
    (("时间", "习惯", "坚持", "慢", "节奏", "长期", "复利", "积累", "早起"), "watch"),
    (("阅读", "书", "思考", "认知", "学习", "写作", "表达"), "book"),
    (("工作", "职场", "倦怠", "辞职", "加班", "老板", "同事", "创业", "赚钱"), "office"),
    (("睡眠", "失眠", "休息", "身体", "生病", "疲惫", "恢复"), "bed"),
    (("死亡", "告别", "失去", "哀伤", "遗憾", "回忆"), "lamp_street"),
]

# 场景：主体描述（英文），后面拼机位与光线
SCENES = {
    "cardbox": "a wooden desk at night with a stack of handwritten index cards fanned out, "
               "thin cotton threads linking one card to another, and beside them a laptop "
               "screen showing a glowing network of nodes and thin lines, like a "
               "constellation, slightly out of focus",
    "desk": "a wooden desk at night holding an open notebook, loose index cards, "
            "a ceramic mug, and a leafy plant entering the frame from the right",
    "rain": "rain running down a window pane at night, street lights dissolved into "
            "soft bokeh behind the wet glass",
    "chairs": "two empty wooden chairs facing each other across a small table, "
              "sheer curtains half drawn",
    "window": "a single lit window in a dark building facade, seen from a distance "
              "in light rain",
    "sprout": "a young plant pushing up through cracked dry soil, leaves still curled",
    "watch": "an old wooden desk edge with a mechanical wristwatch, a stack of worn "
             "books, and dust motes floating in a shaft of light",
    "book": "an open book lying face down on a linen surface beside a pair of "
            "wire-rimmed glasses",
    "office": "an empty office at dusk: one desk lamp still on, a chair pushed back, "
              "city lights blurred beyond the window",
    "bed": "rumpled white bedding in low blue pre-dawn light, the corner of a room "
           "softly out of focus",
    "lamp_street": "an empty road at night lit by one sodium street lamp, the rest "
                   "falling into darkness",
    "default": "a quiet interior at dusk: a sheer curtain lifted slightly by air, "
               "the edge of a wooden table, deep shadows beyond",
}

# 三种机位 × 光线组合，同一场景给三个选择
SHOTS = [
    ("shot from slightly above with a very shallow depth of field",
     "warm lamp light raking in from the upper left"),
    ("eye-level and set slightly back, 50mm, wide open aperture",
     "cool window light from behind, the room itself dim"),
    ("extreme close-up, only one detail in focus",
     "a single distant light source, everything else in shadow"),
]

STYLE = ("Realistic editorial photography, not illustration. A cohesive cinematic palette "
         "that suits the subject, rich but not oversaturated. The composition is centered and "
         "balanced, with a calm, slightly darker area across the middle of the frame for a large "
         "white title to sit on. Subtle 35mm film grain, muted highlights, no harsh contrast. "
         "Strictly no text, no lettering, no logos, no watermark, no faces, no people. "
         "The subject must be a concrete, nameable object that a reader could point at and "
         "connect to the article, never a vague mood.")


def pick_scene(title, body=""):
    text = (title + " " + body).lower()
    for keys, scene in RULES:
        for k in keys:
            if k.lower() in text:
                return scene, k
    return "default", ""


def split_headline(title, max_len=10):
    """把文章标题拆成封面上的一到两行。

    规则：先丢掉括号里的副标题与末尾标点；≤max_len 就单行；否则在正中间附近找切点，
    让两行尽量等长，且优先落在标点或空格处（别把词从中间劈开，也别切出「如何用|」这种碎头）。
    """
    t = re.sub(r"[（(][^）)]*[）)]", "", title)          # 副标题整段丢掉
    t = re.sub(r"[「」“”\"'《》]", "", t).strip()
    t = re.sub(r"[，。！？；：、？!?]+$", "", t)
    if len(t) <= max_len:
        return [t]

    mid = len(t) // 2
    best = None
    for cut in range(max(1, mid - 5), min(len(t) - 1, mid + 5) + 1):
        l1 = t[:cut].strip("，。；：、 ")
        l2 = t[cut:].strip("，。；：、 ")
        if not l1 or not l2:
            continue
        prev, nxt = t[cut - 1], t[cut]
        if prev in "，。；：、 ":
            seam = 0                      # 断在标点/空格后：最自然
        elif prev.isascii() and nxt.isascii() and prev.isalnum() and nxt.isalnum():
            seam = 8                      # 把英文单词劈开：最难看
        else:
            seam = 3                      # 汉字中间：能接受
        score = seam * 10 + abs(len(l1) - len(l2))
        if best is None or score < best[0]:
            best = (score, cut)
    cut = best[1]
    return [t[:cut].strip("，。；：、 "), t[cut:].strip("，。；：、 ")]


def build_prompts(title, body=""):
    scene, hit = pick_scene(title, body)
    desc = SCENES[scene]
    out = []
    for cam, light in SHOTS:
        out.append({
            "scene": scene,
            "matched_keyword": hit,
            "prompt": f"{cam.capitalize()}: {desc}. {light.capitalize()}. {STYLE}",
        })
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--title", required=True, help="文章标题")
    ap.add_argument("--body", default="", help="可选：摘要或前几段，帮助判定主题")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    res = build_prompts(a.title, a.body)
    lines = split_headline(a.title)

    if a.json:
        print(json.dumps({"headline": lines, "prompts": res}, ensure_ascii=False, indent=2))
        return

    scene = res[0]["scene"]
    kw = res[0]["matched_keyword"] or "未命中，用通用静物"
    print("封面短标题（喂 --title，按文意提炼 3–6 字，4 字最佳）：")
    print(f"  {a.title}")
    print("  ↑ 例：攻击欲 / 人生意义 / 评判系统 / 纯粹快乐；英文名可配副标题：")
    print("    --title \"Obsidian\" --sub \"让想法在笔记之间生长\" --title-font sans")
    print("\n长标题拆行（仅 --style shidian 备用，喂 --headline）：")
    print("  " + "|".join(lines))
    print(f"\n主题场景：{scene}（命中关键词：{kw}）")
    print("同一主题给三条，挑一条最贴近你想象的：\n")
    for i, r in enumerate(res, 1):
        print(f"[{i}] {r['prompt']}\n")
    print("提示：出图后先切掉底部 64px（右下角有 AI 水印），再喂给 gen_cover_photo.py --bg。")


if __name__ == "__main__":
    main()
