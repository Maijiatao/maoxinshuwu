#!/usr/bin/env python3
"""把 Markdown 文章转换为言序 compose_article 的扁平 blocks JSON。

用法：
  python md_to_blocks.py input.md --title "文章标题" \
      --headings-json extra_headings.json --max-chars 110 --output blocks.json

说明：
- `#` 提取为顶层 title（不进 blocks）；`##`/`###` 转 heading。
- 原文中独立成行、语义上属于小节标题的短句，可通过 --headings-json 指定后提升为 heading。
- 段落过长时按句号/问号/叹号/分号切分，避免手机端文字墙。
- `**加粗**` 标记会保留在 block content 里，由 build_html.py 渲染成行内 `<strong>`。
- `![](url)` 转 image 块；`---` 忽略（章节留白由主题控制）。
"""

import argparse
import json
import re
import sys

SENTENCE_END = re.compile(r'(?<=[。！？；!?])')


def clean(text):
    """普通文本清理：去掉强调标记，用于标题/列表等不解析行内样式的字段。"""
    return text.replace('**', '').replace('__', '').strip()


def clean_rich(text):
    """正文清理：保留 ** 作为加粗边界，build_html.py 会转成 <strong>；__ 统一成 **。"""
    return text.replace('__', '**').strip()


def split_long(text, max_chars):
    if len(text) <= max_chars:
        return [text]
    parts = [p for p in SENTENCE_END.split(text) if p]
    chunks, current = [], ''
    for part in parts:
        if len(current) + len(part) <= max_chars:
            current += part
        else:
            if current:
                chunks.append(current)
            if len(part) > max_chars:
                # 超长单句按长度硬切，尽量不破坏太多语义
                chunks.extend(part[i:i + max_chars] for i in range(0, len(part), max_chars))
                current = ''
            else:
                current = part
    if current:
        chunks.append(current)
    return chunks


def convert(lines, title, extra_headings, max_chars, lead_text=None):
    blocks = []
    buf = []
    lead_used = bool(lead_text)

    def flush():
        nonlocal lead_used
        if not buf:
            return
        text = clean_rich(''.join(buf))
        buf.clear()
        if not text:
            return
        for chunk in split_long(text, max_chars):
            if not lead_used:
                blocks.append({'type': 'lead', 'content': chunk})
                lead_used = True
            else:
                blocks.append({'type': 'paragraph', 'content': chunk})

    i = 0
    n = len(lines)
    while i < n:
        line = lines[i].strip()

        if not line or line == '---':
            flush()
            i += 1
            continue

        if line.startswith('!['):
            flush()
            m = re.match(r'!\[(.*?)\]\((.*?)\)', line)
            if m:
                data = {'url': m.group(2).strip()}
                if m.group(1).strip():
                    data['alt'] = m.group(1).strip()
                blocks.append({'type': 'image', 'data': data})
            i += 1
            continue

        h = re.match(r'^(#{1,6})\s+(.*)$', line)
        if h:
            flush()
            level, text = len(h.group(1)), clean(h.group(2))
            if level == 1:
                if not title:
                    title = text
            else:
                # 保留层级：# 主标题不进正文，## → H2，### 及以下 → H3
                blocks.append({'type': 'heading', 'content': text,
                               'data': {'level': level}})
            i += 1
            continue

        if line in extra_headings:
            flush()
            blocks.append({'type': 'heading', 'content': clean(line),
                           'data': {'level': 2}})
            i += 1
            continue

        unordered = re.match(r'^[-*]\s+(.*)$', line)
        ordered = re.match(r'^\d+\.\s+(.*)$', line)
        if unordered or ordered:
            flush()
            style = 'unordered' if unordered else 'ordered'
            items = []
            while i < n:
                current = lines[i].strip()
                match = (re.match(r'^[-*]\s+(.*)$', current) if style == 'unordered'
                         else re.match(r'^\d+\.\s+(.*)$', current))
                if match:
                    items.append(clean_rich(match.group(1)))
                    i += 1
                elif not current:
                    # 允许列表项之间的空行，遇到下一个非空非列表行才结束
                    j = i + 1
                    while j < n and not lines[j].strip():
                        j += 1
                    if j < n and ((style == 'unordered' and re.match(r'^[-*]\s+', lines[j].strip()))
                                  or (style == 'ordered' and re.match(r'^\d+\.\s+', lines[j].strip()))):
                        i = j
                    else:
                        break
                else:
                    break
            # 同级列表若紧邻另一种列表，合并为同一 style（按首个 style）
            if items:
                blocks.append({'type': 'list', 'data': {'style': style, 'items': items}})
            continue

        if line.startswith('>'):
            flush()
            quote_lines = []
            while i < n and lines[i].strip().startswith('>'):
                quote_lines.append(clean_rich(lines[i].strip().lstrip('>').strip()))
                i += 1
            if quote_lines:
                blocks.append({'type': 'quote', 'content': '\n'.join(quote_lines)})
            continue

        buf.append(line)
        i += 1

    flush()
    if lead_text:
        blocks.insert(0, {'type': 'lead', 'content': lead_text})
    blocks.append({'type': 'end', 'data': {'text': 'END'}})
    return title, blocks


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('input')
    parser.add_argument('--title', default='')
    parser.add_argument('--headings-json', default='')
    parser.add_argument('--max-chars', type=int, default=110)
    parser.add_argument('--lead', default='')
    parser.add_argument('--skip-json', default='')
    parser.add_argument('--output', default='')
    args = parser.parse_args()

    with open(args.input, encoding='utf-8') as f:
        lines = f.read().splitlines()
    skip = set()
    if args.skip_json:
        with open(args.skip_json, encoding='utf-8') as f:
            skip = set(clean(x) for x in json.load(f) if clean(x))
        lines = [x for x in lines if clean(x.strip()) not in skip]
    extra = set()
    if args.headings_json:
        with open(args.headings_json, encoding='utf-8') as f:
            extra = set(clean(x) for x in json.load(f) if clean(x))
    title, blocks = convert(lines, args.title, extra, args.max_chars, args.lead)
    result = {'title': title, 'blocks': blocks}
    out = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        with open(args.output, 'w', encoding='utf-8') as f:
            f.write(out)
    else:
        sys.stdout.write(out)


if __name__ == '__main__':
    main()
