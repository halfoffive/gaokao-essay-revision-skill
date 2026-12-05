#!/usr/bin/env python3
"""统计高考作文口径字数：所有非空白字符（汉字、标点、数字、字母都占格）。

用法：
    python scripts/count_chars.py 升格-例文.md
    python scripts/count_chars.py 升格-例文.md --section "## 四、升格稿"
"""

import argparse
import re
import sys
from pathlib import Path


def extract_section(text: str, heading: str) -> str:
    lines = text.splitlines()
    target = heading.strip()
    out = []
    start = False
    level = 0
    for line in lines:
        if not start:
            if line.strip() == target:
                start = True
                level = len(line) - len(line.lstrip("#"))
            continue
        m = re.match(r"^(#{1,6})\s", line)
        if m and len(m.group(1)) <= level:
            break
        out.append(line)
    if not start:
        print(f"找不到标题：{heading}", file=sys.stderr)
        sys.exit(1)
    return "\n".join(out)


def strip_markdown(text: str) -> str:
    """去掉 Markdown 语法，只留下正文，供字数统计复用。"""
    # 去掉 Markdown 语法，避免把标题、引用、加粗等格式符号算进正文
    text = re.sub(r"^\s*>.*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\s*#.*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\s*(?:---+|\*\*\*)\s*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"^\s*(?:[\x60]{3}|~~~).*$", "", text, flags=re.MULTILINE)
    return text


def count_text(text: str) -> int:
    """统计高考口径字数（非空白字符）。"""
    return len(re.sub(r"\s+", "", strip_markdown(text)))


def main() -> None:
    # Windows 控制台默认 GBK，强制用 UTF-8 输出，避免中文与符号乱码
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    parser = argparse.ArgumentParser(description="统计作文口径字数（非空白字符）")
    parser.add_argument("file", help="Markdown 文件路径")
    parser.add_argument("--section", help="只统计该标题之后、下一个同级或更高级标题之前的内容")
    parser.add_argument("--min", type=int, default=800, help="下限，默认 800")
    parser.add_argument("--max", type=int, default=900, help="上限，默认 900")
    args = parser.parse_args()

    path = Path(args.file)
    if not path.exists():
        print(f"文件不存在：{path}", file=sys.stderr)
        sys.exit(1)

    text = path.read_text(encoding="utf-8")
    if args.section:
        text = extract_section(text, args.section)
    body = re.sub(r"\s+", "", strip_markdown(text))

    total = len(body)
    cjk = len(re.findall(r"[\u4e00-\u9fff]", body))
    punct = len(re.findall(r"[^\u4e00-\u9fffA-Za-z0-9]", body))

    print(f"文件：{args.file}")
    if args.section:
        print(f"范围：{args.section}")
    print(f"汉字：{cjk}")
    print(f"标点等符号：{punct}")
    print(f"高考口径字数（非空白字符）：{total}")
    if total < args.min:
        print(f"⚠️  不足 {args.min} 字，还差 {args.min - total} 字")
    elif total > args.max:
        print(f"⚠️  超过 {args.max} 字，多了 {total - args.max} 字")
    else:
        print(f"✅ 在 {args.min}–{args.max} 字范围内")


if __name__ == "__main__":
    main()
