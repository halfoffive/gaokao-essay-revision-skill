#!/usr/bin/env python3
"""高考作文子智能体流水线：建目录、拼稿、校验、返修、总装。"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPT_DIR.parent
RUBRIC_TEMPLATE = SKILL_DIR / "assets" / "评分标准模板.md"

if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
from count_chars import count_text  # noqa: E402

SCOPES: dict[str, dict[str, Any]] = {
    "轻": {
        "label": "轻改",
        "budget": 150,
        "desc": "只改中心句、段首句、例子后的回扣句、病句错字；保留原文段落数/顺序/全部素材；新增 ≤150 字",
    },
    "中": {
        "label": "中改",
        "budget": 300,
        "desc": "可重写标题、开头、结尾、段首句、论证句；可换跑题例子；保留五段结构与至少 2/3 原素材；新增 ≤300 字",
    },
    "重": {
        "label": "大改",
        "budget": 500,
        "desc": "可重搭分论点、换素材、调段落顺序；保留至少 1 个学生真实经历/素材和基本观点；新增 ≤500 字为宜",
    },
}
SCOPE_ALIASES = {
    "轻": "轻",
    "轻改": "轻",
    "中": "中",
    "中改": "中",
    "重": "重",
    "大改": "重",
    "大": "重",
}
TARGETS = (50, 52, 55, 58)
SECTION_FILES = [
    ("01-审题立意.md", "一、审题立意"),
    ("02-分论点.md", "二、分论点"),
    ("03-分论点段.md", "三、分论点段"),
    ("04-开头结尾标题.md", "四、开头结尾与标题"),
    ("05-升格稿.md", "五、升格稿"),
    ("06-评分.md", "六、评分报告"),
]
APPENDIX_FILES = [
    ("00-材料/01-题目.md", "附一、题目"),
    ("00-材料/02-学生作文.md", "附二、学生原文"),
    ("00-材料/03-评分标准.md", "附三、评分标准"),
]


def out(text: str = "") -> None:
    print(text)


def fail(message: str, code: int = 1) -> None:
    print("错误：" + message, file=sys.stderr)
    raise SystemExit(code)


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def strip_title_marks(value: str) -> str:
    value = value.strip()
    if value.startswith("《") and value.endswith("》"):
        return value[1:-1].strip()
    return value


def slugify(value: str) -> str:
    value = strip_title_marks(value)
    value = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "", value)
    value = re.sub(r"\s+", "-", value)
    value = value.strip(".-")[:30]
    return value or "未命名"


def unique_dir(path: Path) -> Path:
    if not path.exists():
        return path
    for i in range(2, 1000):
        candidate = path.with_name(path.name + "-" + str(i))
        if not candidate.exists():
            return candidate
    fail("同名运行目录太多，请手动指定 --slug", 1)
    return path


def floors_for(target: int) -> dict[str, int]:
    content = max(15, min(19, int(round(target * 0.32))))
    development = max(14, content - 1)
    return {"content": content, "expression": content, "development": development}


def parse_floors(value: str) -> dict[str, int]:
    parts = [p.strip() for p in value.split(",")]
    if len(parts) != 3:
        fail("--floors 格式应为 content,expression,development，例如 16,16,15", 1)
    try:
        content, expression, development = (int(p) for p in parts)
    except ValueError:
        fail("--floors 三项都必须是整数", 1)
    for name, number in (("content", content), ("expression", expression), ("development", development)):
        if not 0 <= number <= 20:
            fail("--floors 的 " + name + " 必须在 0–20", 1)
    return {"content": content, "expression": expression, "development": development}


def copy_input(src: str, dest_dir: Path, prefix: str) -> Path:
    source = Path(src)
    if not source.exists():
        fail("输入文件不存在：" + str(source), 1)
    if source.is_dir():
        fail("输入路径是目录，不是文件：" + str(source), 1)
    suffix = source.suffix or ".txt"
    target = dest_dir / (prefix + "-原始" + suffix)
    shutil.copy2(source, target)
    return target


def task_book_text(
    run: Path,
    title: str,
    scope: str,
    target: int,
    floors: dict[str, int],
    auto_rounds: int,
    keep: list[str],
    avoid: list[str],
    original_score: int | None,
) -> str:
    scope_info = SCOPES[scope]
    keep_text = "；".join(keep) if keep else "无"
    avoid_text = "；".join(avoid) if avoid else "无"
    score_text = (str(original_score) + "/60（用户提供）") if original_score is not None else "未提供（由评分智能体估分）"
    lines = [
        "# 任务书",
        "",
        "- 运行目录：" + str(run),
        "- 题目关键词：" + title,
        "- 修改幅度：" + scope_info["label"] + "（" + scope_info["desc"] + "）",
        "- 目标分数：" + str(target) + "/60（内容≥" + str(floors["content"]) + "，表达≥" + str(floors["expression"]) + "，发展≥" + str(floors["development"]) + "）",
        "- 原文得分：" + score_text,
        "- 当前轮次：1",
        "- 自动返修上限：" + str(auto_rounds),
        "- 正文字数：800–900（含标点，不含标题）",
        "",
        "## 用户要求",
        "",
        "- 必须保留：" + keep_text,
        "- 绝对不能出现：" + avoid_text,
        "- 其他：无",
        "",
        "## 文件地图",
        "",
        "| 步骤 | 子智能体 | 提示词 | 必读 | 输出 |",
        "| --- | --- | --- | --- | --- |",
        "| 0 | 整理 | agents/整理.md | 原始材料、评分模板 | 00-材料/01-题目.md、02-学生作文.md、03-评分标准.md、04-材料清单.md |",
        "| 1 | 审题立意 | agents/审题立意.md | 00-材料/01-题目.md（不读学生作文） | 01-审题立意.md |",
        "| 2 | 分论点 | agents/分论点.md | 01、00-材料/01、02 | 02-分论点.md |",
        "| 3 | 分论点段 | agents/分论点段.md | 01、02、00-材料/02 | 03-分论点段.md |",
        "| 4 | 开头结尾标题 | agents/开头结尾标题.md | 01、02、03、00-材料/02 | 04-开头结尾标题.md |",
        "| 5 | 评分 | agents/评分.md | 00-材料/01、02、03、05（不读 01–04） | 06-评分.md、06-评分.json |",
        "",
        "## 第1轮返修指令",
        "",
        "（首轮无；不达标后由 essay_pipeline.py revise 追加。）",
        "",
    ]
    return "\n".join(lines)


def cmd_init(args: argparse.Namespace) -> None:
    if args.target == 48:
        fail("目标分 48 已移除；可选 50 / 52 / 55 / 58", 1)
    if not 40 <= args.target <= 60:
        fail("目标分必须在 40–60 之间", 1)
    scope = SCOPE_ALIASES.get(args.scope)
    if scope is None:
        fail("--scope 只支持 轻/中/重（或 轻改/中改/大改）", 1)
    if not 0 <= args.auto_rounds <= 3:
        fail("--auto-rounds 必须在 0–3 之间", 1)
    if args.original_score is not None and not 0 <= args.original_score <= 60:
        fail("--original-score 必须在 0–60 之间", 1)
    floors = parse_floors(args.floors) if args.floors else floors_for(args.target)
    title = args.title.strip() or "未命名"
    slug = args.slug or title
    parent = Path(args.out).expanduser().resolve()
    parent.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    run = unique_dir(parent / ("作文升格-" + slugify(slug) + "-" + stamp))
    (run / "00-材料" / "原始").mkdir(parents=True, exist_ok=True)

    if args.topic:
        copy_input(args.topic, run / "00-材料" / "原始", "题目")
    if args.essay:
        copy_input(args.essay, run / "00-材料" / "原始", "学生作文")
    if args.rubric:
        copy_input(args.rubric, run / "00-材料" / "原始", "评分标准")

    task_text = task_book_text(
        run=run,
        title=title,
        scope=scope,
        target=args.target,
        floors=floors,
        auto_rounds=args.auto_rounds,
        keep=args.keep,
        avoid=args.avoid,
        original_score=args.original_score,
    )
    write_text(run / "任务书.md", task_text)

    write_text(
        run / "00-材料" / "01-题目.md",
        "# 题目\n\n> 待整理：请整理智能体把题目原文、来源、写作要求填入本文件。\n",
    )
    write_text(
        run / "00-材料" / "02-学生作文.md",
        "# 学生作文\n\n> 待整理：请整理智能体把学生原文、得分、批注、自改填入本文件。\n",
    )
    write_text(
        run / "00-材料" / "04-材料清单.md",
        "# 材料清单\n\n> 待整理：请整理智能体填写材料状态、缺失与风险。\n",
    )
    rubric = Path(args.rubric) if args.rubric else RUBRIC_TEMPLATE
    if not rubric.exists():
        fail("评分标准模板不存在：" + str(rubric), 1)
    write_text(run / "00-材料" / "03-评分标准.md", read_text(rubric))

    out("RUN_DIR=" + str(run))
    out("创建完成：" + str(run))
    out("下一步：启动整理智能体，按任务书整理 00-材料/。")


def extract_block(text: str, name: str) -> str:
    pattern = re.compile(
        r"<!--\s*BEGIN:" + re.escape(name) + r"\s*-->(.*?)<!--\s*END:" + re.escape(name) + r"\s*-->",
        re.S,
    )
    match = pattern.search(text)
    if not match:
        fail("缺少成稿标记 BEGIN:" + name + " / END:" + name, 1)
    block = match.group(1).strip()
    if not block:
        fail("成稿标记 " + name + " 里是空的", 1)
    return block


def body_paragraphs(body: str) -> list[str]:
    return [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]


def cmd_draft(args: argparse.Namespace) -> None:
    run = Path(args.run).resolve()
    path_03 = run / "03-分论点段.md"
    path_04 = run / "04-开头结尾标题.md"
    if not path_03.exists():
        fail("缺少 03-分论点段.md", 1)
    if not path_04.exists():
        fail("缺少 04-开头结尾标题.md", 1)
    body = extract_block(read_text(path_03), "BODY")
    title = extract_block(read_text(path_04), "TITLE")
    intro = extract_block(read_text(path_04), "INTRO")
    outro = extract_block(read_text(path_04), "OUTRO")
    title = strip_title_marks(title)
    paras = body_paragraphs(body)
    if not paras:
        fail("BODY 里没有段落", 1)

    title_count = count_text(title)
    intro_count = count_text(intro)
    body_counts = [count_text(p) for p in paras]
    outro_count = count_text(outro)
    total = intro_count + sum(body_counts) + outro_count

    draft = "\n".join(
        [
            "# 五、升格稿",
            "",
            "> 标题：" + title,
            "> 字数：" + str(total) + "（高考口径，不含标题；由 essay_pipeline.py 统计）",
            "",
            "### " + title,
            "",
            intro,
            "",
            body,
            "",
            outro,
            "",
        ]
    )
    write_text(run / "05-升格稿.md", draft)

    out("标题：" + str(title_count) + "（不计入）")
    out("开头：" + str(intro_count))
    for i, count in enumerate(body_counts, 1):
        out("主体段" + str(i) + "：" + str(count))
    out("主体合计：" + str(sum(body_counts)))
    out("结尾：" + str(outro_count))
    out("正文合计：" + str(total))
    if total < 800:
        out("⚠️  不足 800 字，还差 " + str(800 - total) + " 字；退回 03/04 调整后再评分。")
        raise SystemExit(2)
    if total > 900:
        out("⚠️  超过 900 字，多了 " + str(total - 900) + " 字；退回 03/04 调整后再评分。")
        raise SystemExit(2)
    out("✅ 在 800–900 字范围内")


def read_task_field(text: str, label: str) -> str:
    match = re.search(r"^- " + re.escape(label) + r"：(.+)$", text, re.M)
    return match.group(1).strip() if match else ""


def current_round(task_text: str) -> int:
    value = read_task_field(task_text, "当前轮次")
    try:
        return int(value)
    except ValueError:
        fail("任务书里的“当前轮次”不是整数：" + value, 1)
    return 1


def check_materials(run: Path) -> list[str]:
    errors: list[str] = []
    if not (run / "任务书.md").exists():
        errors.append("缺少 任务书.md")
    for rel in ["00-材料/01-题目.md", "00-材料/02-学生作文.md", "00-材料/03-评分标准.md", "00-材料/04-材料清单.md"]:
        path = run / rel
        if not path.exists():
            errors.append("缺少 " + rel)
            continue
        text = read_text(path)
        if "待整理" in text:
            errors.append(rel + " 仍是占位文件（含“待整理”）")
    rubric = run / "00-材料/03-评分标准.md"
    if rubric.exists() and "## 本题要求" not in read_text(rubric):
        errors.append("00-材料/03-评分标准.md 缺少“## 本题要求”")
    return errors


def check_plan(run: Path) -> list[str]:
    errors: list[str] = []
    p01 = run / "01-审题立意.md"
    if not p01.exists():
        errors.append("缺少 01-审题立意.md")
    else:
        text = read_text(p01)
        for heading in ["## 6. 推荐立意", "## 7. 分论点方向", "## 9. 独立审题声明"]:
            if heading not in text:
                errors.append("01-审题立意.md 缺少 " + heading)
    p02 = run / "02-分论点.md"
    if not p02.exists():
        errors.append("缺少 02-分论点.md")
    else:
        text = read_text(p02)
        for heading in ["## 3. 分论点", "## 5. 原文对照与取舍"]:
            if heading not in text:
                errors.append("02-分论点.md 缺少 " + heading)
    return errors


def draft_word_count(run: Path) -> int:
    path = run / "05-升格稿.md"
    if not path.exists():
        return -1
    return count_text(read_text(path))


def check_draft(run: Path) -> list[str]:
    errors: list[str] = []
    for rel in ["03-分论点段.md", "04-开头结尾标题.md", "05-升格稿.md"]:
        if not (run / rel).exists():
            errors.append("缺少 " + rel)
    if errors:
        return errors
    try:
        extract_block(read_text(run / "03-分论点段.md"), "BODY")
    except SystemExit:
        errors.append("03-分论点段.md 缺少 BODY 成稿块")
    for name in ["TITLE", "INTRO", "OUTRO"]:
        try:
            extract_block(read_text(run / "04-开头结尾标题.md"), name)
        except SystemExit:
            errors.append("04-开头结尾标题.md 缺少 " + name + " 成稿块")
    total = draft_word_count(run)
    if total < 0:
        errors.append("05-升格稿.md 不存在")
    elif total < 800 or total > 900:
        errors.append("05-升格稿.md 字数 " + str(total) + "，不在 800–900")
    return errors


def load_score(run: Path) -> dict[str, Any]:
    path = run / "06-评分.json"
    if not path.exists():
        fail("缺少 06-评分.json", 1)
    try:
        data = json.loads(read_text(path))
    except Exception as exc:
        fail("06-评分.json 不是合法 JSON：" + str(exc), 4)
    if not isinstance(data, dict):
        fail("06-评分.json 顶层必须是对象", 4)
    for key in ["round", "scope", "target", "scores", "total", "word_count", "fidelity", "fatal_issues", "scope_conflict", "passed", "strengths", "deductions", "fixes", "next_round_scope", "notes"]:
        if key not in data:
            fail("06-评分.json 缺少字段：" + key, 4)
    task_text = read_text(run / "任务书.md") if (run / "任务书.md").exists() else ""
    if task_text:
        task_round = current_round(task_text)
        if data["round"] != task_round:
            fail("06-评分.json 的 round=" + str(data["round"]) + "，任务书当前轮次是 " + str(task_round), 4)
        scope_text = read_task_field(task_text, "修改幅度")
        expected_scope = "轻" if scope_text.startswith("轻改") else "重" if scope_text.startswith("大改") else "中"
        if data["scope"] != expected_scope:
            fail("06-评分.json 的 scope 与任务书修改幅度不一致", 4)
        target_text = read_task_field(task_text, "目标分数")
        target_match = re.match(r"(\d+)/60", target_text)
        if target_match and data["target"]["total"] != int(target_match.group(1)):
            fail("06-评分.json 的目标分与任务书不一致", 4)
    scores = data["scores"]
    target = data["target"]
    fidelity = data["fidelity"]
    if not isinstance(scores, dict) or not isinstance(target, dict) or not isinstance(fidelity, dict):
        fail("06-评分.json 的 scores/target/fidelity 必须是对象", 4)
    for key in ["content", "expression", "development"]:
        if key not in scores or not isinstance(scores[key], int) or not 0 <= scores[key] <= 20:
            fail("06-评分.json 的 " + key + " 必须是 0–20 的整数", 4)
    if not isinstance(data["total"], int):
        fail("06-评分.json 的 total 必须是整数", 4)
    if data["total"] != sum(scores[k] for k in ["content", "expression", "development"]):
        fail("06-评分.json 的 total 不等于三项之和", 4)
    if not isinstance(target.get("total"), int):
        fail("06-评分.json 的 target.total 必须是整数", 4)
    floors = target.get("floors")
    if not isinstance(floors, dict):
        fail("06-评分.json 的 target.floors 必须是对象", 4)
    for key in ["content", "expression", "development"]:
        if key not in floors or not isinstance(floors[key], int) or not 0 <= floors[key] <= 20:
            fail("06-评分.json 的 floors." + key + " 必须是 0–20 的整数", 4)
    if not isinstance(data["fatal_issues"], list):
        fail("06-评分.json 的 fatal_issues 必须是数组", 4)
    if not isinstance(data["scope_conflict"], bool):
        fail("06-评分.json 的 scope_conflict 必须是布尔值", 4)
    if not isinstance(data["passed"], bool):
        fail("06-评分.json 的 passed 必须是布尔值", 4)
    if not isinstance(data["fixes"], list):
        fail("06-评分.json 的 fixes 必须是数组", 4)
    if not isinstance(data["next_round_scope"], list):
        fail("06-评分.json 的 next_round_scope 必须是数组", 4)
    score_pass = (
        data["total"] >= target["total"]
        and all(scores[k] >= floors[k] for k in ["content", "expression", "development"])
        and not data["fatal_issues"]
    )
    expected = score_pass and not data["scope_conflict"]
    if data["passed"] != expected:
        fail("06-评分.json 的 passed 与总分/底线/硬伤/幅度冲突不一致", 4)
    if not data["passed"]:
        if not data["fixes"]:
            fail("未达标但 fixes 为空", 4)
        if not data["next_round_scope"]:
            fail("未达标但 next_round_scope 为空", 4)
    scope = data.get("scope")
    budget = SCOPES.get(scope, {}).get("budget") if isinstance(scope, str) else None
    if scope in ("轻", "中"):
        if fidelity.get("budget") != budget:
            fail("06-评分.json 的 fidelity.budget 与修改幅度不一致", 4)
        new_chars = fidelity.get("new_chars")
        if not isinstance(new_chars, int) or new_chars < 0:
            fail("06-评分.json 的 fidelity.new_chars 必须是非负整数", 4)
        if new_chars > budget and not data["scope_conflict"]:
            fail("新增字数超过预算但 scope_conflict 不是 true", 4)
    word_count = draft_word_count(run)
    if word_count < 0:
        fail("缺少 05-升格稿.md，无法核对字数", 1)
    if data["word_count"] != word_count:
        fail("06-评分.json 的 word_count=" + str(data["word_count"]) + "，但 05 实际是 " + str(word_count), 4)
    md = run / "06-评分.md"
    if not md.exists():
        fail("缺少 06-评分.md", 1)
    md_text = read_text(md)
    match = re.search(r"总分[：:]\s*(\d+)\s*/\s*60", md_text)
    if not match:
        fail("06-评分.md 头部缺少“总分：X/60”", 4)
    if int(match.group(1)) != data["total"]:
        fail("06-评分.md 的总分与 JSON 不一致", 4)
    status = re.search(r"达标[：:]\s*([是否])", md_text)
    if status and (status.group(1) == "是") != data["passed"]:
        fail("06-评分.md 的达标状态与 JSON 不一致", 4)
    return data


def print_check_line(ok: bool, message: str) -> None:
    out(("[OK] " if ok else "[FAIL] ") + message)


def cmd_check(args: argparse.Namespace) -> None:
    run = Path(args.run).resolve()
    stage = args.stage
    all_errors: list[str] = []

    if stage in ("materials", "all"):
        errors = check_materials(run)
        print_check_line(not errors, "00-材料")
        all_errors.extend(errors)
    if stage in ("plan", "all"):
        errors = check_plan(run)
        print_check_line(not errors, "01/02 审题与分论点")
        all_errors.extend(errors)
    if stage in ("draft", "all"):
        errors = check_draft(run)
        print_check_line(not errors, "03/04/05 拼稿")
        all_errors.extend(errors)

    if all_errors:
        out("")
        for error in all_errors:
            out("  - " + error)
        fail("结构检查未通过", 1)

    if stage in ("score", "all"):
        data = load_score(run)
        out(
            "[OK] 评分："
            + str(data["total"])
            + "/60（内容 "
            + str(data["scores"]["content"])
            + " / 表达 "
            + str(data["scores"]["expression"])
            + " / 发展 "
            + str(data["scores"]["development"])
            + "），目标 "
            + str(data["target"]["total"])
            + "，"
            + ("达标" if data["passed"] else "未达标")
        )
        if data["scope_conflict"]:
            out("修改幅度冲突：" + str(data.get("conflict_reason", "")))
            raise SystemExit(3)
        if not data["passed"]:
            out("未达标，下一步：python essay_pipeline.py revise <运行目录>")
            raise SystemExit(2)
    out("检查通过。")


def cmd_revise(args: argparse.Namespace) -> None:
    run = Path(args.run).resolve()
    data = load_score(run)
    if data["passed"]:
        out("已达标，不需要返修。")
        return
    if data["scope_conflict"]:
        out("修改幅度冲突，先问用户是否升幅/降目标：" + str(data.get("conflict_reason", "")))
        raise SystemExit(3)
    task_path = run / "任务书.md"
    if not task_path.exists():
        fail("缺少 任务书.md", 1)
    task_text = read_text(task_path)
    round_no = data["round"]
    current = current_round(task_text)
    if round_no < current:
        out("本轮返修指令已处理过（当前轮次 " + str(current) + "）。")
        return
    if round_no > current:
        fail("评分 JSON 的轮次 " + str(round_no) + " 大于任务书当前轮次 " + str(current), 4)
    heading = "## 第" + str(round_no + 1) + "轮返修指令"
    if heading in task_text:
        out("返修指令已存在：" + heading)
        return
    order = ["01-审题立意", "02-分论点", "03-分论点段", "04-开头结尾标题"]
    requested = []
    for item in data.get("next_round_scope", []):
        if not isinstance(item, str):
            continue
        for name in order:
            if item == name or item.startswith(name.split("-")[0] + "-") and item in name:
                if name not in requested:
                    requested.append(name)
    if not requested:
        fail("next_round_scope 里没有可识别的范围", 4)
    scope_set = set(requested)
    if "01-审题立意" in scope_set:
        scope_set.update(["02-分论点", "03-分论点段", "04-开头结尾标题"])
    if "02-分论点" in scope_set:
        scope_set.add("03-分论点段")
    ordered = [name for name in order if name in scope_set]
    fix_lines = []
    for i, fix in enumerate(data.get("fixes", []), 1):
        if not isinstance(fix, dict):
            continue
        section = str(fix.get("section", "")).strip()
        issue = str(fix.get("issue", "")).strip()
        instruction = str(fix.get("instruction", "")).strip()
        limit = str(fix.get("limit", "")).strip()
        fix_lines.append(
            "  " + str(i) + ". [" + (section or "未指定") + "] " + issue + " → " + instruction + ("（" + limit + "）" if limit else "")
        )
    if not fix_lines:
        fail("未达标但 fixes 里没有可用指令", 4)
    block = "\n".join(
        [
            "",
            heading,
            "",
            "- 来源：06-评分.json（第 " + str(round_no) + " 轮，" + str(data["total"]) + "/60）",
            "- 返修范围：" + "、".join(ordered),
            "- 必须修：",
            "\n".join(fix_lines),
            "- 不得改：用户“必须保留”项与未列入返修范围的文件。",
            "",
        ]
    )
    task_text = re.sub(r"^- 当前轮次：\d+$", "- 当前轮次：" + str(round_no + 1), task_text, flags=re.M)
    task_text = task_text.rstrip() + "\n" + block
    write_text(task_path, task_text)
    out("已写入第 " + str(round_no + 1) + " 轮返修指令。")
    out("返修范围：" + "、".join(ordered))
    out("下一步：按顺序重跑这些子智能体，然后 draft → check --stage score。")


def build_summary(data: dict[str, Any], title: str, word_count: int) -> str:
    target = data["target"]
    scores = data["scores"]
    baseline = data.get("baseline")
    if isinstance(baseline, dict) and isinstance(baseline.get("total"), int):
        baseline_text = str(baseline["total"]) + "/60（" + str(baseline.get("source", "未注明")) + "）"
    else:
        baseline_text = "无原文（从零生成）"
    passed_text = "达标" if data["passed"] else "未达标"
    scope_label = SCOPES.get(str(data.get("scope", "")), {}).get("label", str(data.get("scope", "")))
    lines = [
        "| 项目 | 结果 |",
        "| --- | --- |",
        "| 原文得分 | " + baseline_text + " |",
        "| 终评 | " + str(data["total"]) + "/60 |",
        "| 目标 | " + str(target["total"]) + "/60 |",
        "| 结论 | " + passed_text + " |",
        "| 内容 | " + str(scores["content"]) + "/20（底线 " + str(target["floors"]["content"]) + "） |",
        "| 表达 | " + str(scores["expression"]) + "/20（底线 " + str(target["floors"]["expression"]) + "） |",
        "| 发展 | " + str(scores["development"]) + "/20（底线 " + str(target["floors"]["development"]) + "） |",
        "| 正文字数 | " + str(word_count) + " |",
        "| 修改幅度 | " + scope_label + " |",
        "| 返修轮次 | " + str(max(0, int(data["round"]) - 1)) + " |",
    ]
    return "\n".join(lines)


def cmd_report(args: argparse.Namespace) -> None:
    run = Path(args.run).resolve()
    if not (run / "05-升格稿.md").exists():
        fail("缺少 05-升格稿.md，请先运行 draft", 1)
    if not (run / "06-评分.md").exists():
        fail("缺少 06-评分.md，请先完成评分", 1)
    data = load_score(run)
    task_text = read_text(run / "任务书.md") if (run / "任务书.md").exists() else ""
    title = read_task_field(task_text, "题目关键词") or "未命名"
    word_count = draft_word_count(run)
    summary = build_summary(data, title, word_count)
    baseline = data.get("baseline")
    if isinstance(baseline, dict) and isinstance(baseline.get("total"), int):
        baseline_text = str(baseline["total"]) + "/60（" + str(baseline.get("source", "未注明")) + "）"
    else:
        baseline_text = "无原文（从零生成）"
    passed_text = "达标" if data["passed"] else "未达标"
    scope_label = SCOPES.get(str(data.get("scope", "")), {}).get("label", str(data.get("scope", "")))
    header = "\n".join(
        [
            "# 《" + strip_title_marks(title) + "》作文批改报告",
            "",
            "> 原文得分：" + baseline_text + "｜终评：" + str(data["total"]) + "/60（目标 " + str(data["target"]["total"]) + "，" + passed_text + "）",
            "> 修改幅度：" + scope_label + "｜返修：" + str(max(0, int(data["round"]) - 1)) + " 轮｜正文字数：" + str(word_count),
            "> 生成时间：" + datetime.now().strftime("%Y-%m-%d %H:%M"),
            "> 说明：本报告由 essay_pipeline.py 拼接；评分为技能内部量表，不是官方阅卷分数。",
            "",
            "## 评分速览",
            "",
            summary,
            "",
            "> " + str(data.get("notes", "")),
            "",
            "## 目录",
            "",
        ]
    )
    toc = "\n".join(str(i + 1) + ". " + label for i, (_, label) in enumerate(SECTION_FILES))
    parts = [header + "\n" + toc]
    for filename, label in SECTION_FILES:
        path = run / filename
        if not path.exists():
            fail("缺少 " + filename + "，无法总装", 1)
        parts.append("\n---\n\n" + read_text(path).strip())
    appendix_parts = ["\n---\n\n# 附：原始材料\n"]
    for filename, label in APPENDIX_FILES:
        path = run / filename
        if path.exists():
            appendix_parts.append("\n## " + label + "\n\n" + read_text(path).strip())
    history = run / "07-返修记录.md"
    if history.exists():
        appendix_parts.append("\n## 附四、返修记录\n\n" + read_text(history).strip())
    report = "\n\n".join(parts + appendix_parts) + "\n"
    out_path = run / "作文批改报告.md"
    write_text(out_path, report)
    out("REPORT=" + str(out_path))
    out("总评：" + str(data["total"]) + "/60（目标 " + str(data["target"]["total"]) + "，" + passed_text + "）")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="高考作文子智能体流水线")
    sub = parser.add_subparsers(dest="command", required=True)

    init = sub.add_parser("init", help="创建运行目录与任务书")
    init.add_argument("--title", required=True, help="题目关键词")
    init.add_argument("--topic", help="题目原始文件")
    init.add_argument("--essay", help="学生作文原始文件")
    init.add_argument("--rubric", help="用户提供的评分标准文件")
    init.add_argument("--scope", default="中", help="轻/中/重（或 轻改/中改/大改）")
    init.add_argument("--target", type=int, default=50, help="目标分：50/52/55/58")
    init.add_argument("--floors", help="覆盖底线，格式 content,expression,development")
    init.add_argument("--auto-rounds", type=int, default=2, help="自动返修上限，0–3")
    init.add_argument("--keep", action="append", default=[], help="必须保留，可重复")
    init.add_argument("--avoid", action="append", default=[], help="绝对不能出现，可重复")
    init.add_argument("--original-score", type=int, help="原文得分（60 分制）")
    init.add_argument("--out", default=".", help="运行目录的父目录")
    init.add_argument("--slug", help="运行目录名里的题目关键词")
    init.set_defaults(func=cmd_init)

    draft = sub.add_parser("draft", help="从 03/04 拼出 05 升格稿")
    draft.add_argument("run", help="运行目录")
    draft.set_defaults(func=cmd_draft)

    check = sub.add_parser("check", help="分阶段检查文件与评分")
    check.add_argument("run", help="运行目录")
    check.add_argument("--stage", choices=["materials", "plan", "draft", "score", "all"], default="all")
    check.set_defaults(func=cmd_check)

    revise = sub.add_parser("revise", help="把未达标的返修指令写入任务书")
    revise.add_argument("run", help="运行目录")
    revise.set_defaults(func=cmd_revise)

    report = sub.add_parser("report", help="拼作文批改报告")
    report.add_argument("run", help="运行目录")
    report.set_defaults(func=cmd_report)
    return parser


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
