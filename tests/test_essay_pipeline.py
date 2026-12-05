#!/usr/bin/env python3
"""essay_pipeline.py 的结构测试：不依赖子智能体，只验证流水线文件与评分闸门。"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "gaokao-essay-revision"
SCRIPT = SKILL / "scripts" / "essay_pipeline.py"
COUNT = SKILL / "scripts" / "count_chars.py"

sys.path.insert(0, str(SKILL / "scripts"))
from count_chars import count_text  # noqa: E402


def run_cmd(args: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT)] + args,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class PipelineTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.parent = Path(self.tmp.name)

    def init_run(self, target: int = 50, scope: str = "中") -> Path:
        result = run_cmd(
            ["init", "--title", "未知之境", "--scope", scope, "--target", str(target), "--out", str(self.parent)],
            self.parent,
        )
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        run_line = [line for line in result.stdout.splitlines() if line.startswith("RUN_DIR=")]
        self.assertTrue(run_line, result.stdout)
        return Path(run_line[0].split("=", 1)[1])

    def write_materials(self, run: Path) -> None:
        write(
            run / "00-材料" / "01-题目.md",
            "# 题目\n\n## 材料原文\n\n未知之境。\n\n## 写作要求\n\n确定立意。\n",
        )
        write(
            run / "00-材料" / "02-学生作文.md",
            "# 学生作文\n\n## 原文\n\n学生原文。\n",
        )
        write(
            run / "00-材料" / "03-评分标准.md",
            "# 评分标准\n\n## 本题要求\n\n- 满分：60\n\n## 量表\n\n内容20+表达20+发展20。\n",
        )
        write(run / "00-材料" / "04-材料清单.md", "# 材料清单\n\n- 题目：完整\n")
        write(
            run / "01-审题立意.md",
            "# 一、审题立意\n\n## 6. 推荐立意\n\n> 保持好奇，探索未知。\n\n## 7. 分论点方向\n\n1. 好奇\n2. 创新\n3. 坚持\n\n## 9. 独立审题声明\n\n只读题目。\n",
        )
        write(
            run / "02-分论点.md",
            "# 二、分论点\n\n## 3. 分论点\n\n| 1 | 好奇 | 贴 |\n\n## 5. 原文对照与取舍\n\n| 原文 | 保留 |\n",
        )

    def write_blocks(self, run: Path, intro_len: int = 130, body_len: int = 200, outro_len: int = 120) -> None:
        body = "\n\n".join("字" * body_len for _ in range(3))
        write(
            run / "03-分论点段.md",
            "# 三、分论点段\n\n## 2. 成稿\n\n<!-- BEGIN:BODY -->\n" + body + "\n<!-- END:BODY -->\n",
        )
        write(
            run / "04-开头结尾标题.md",
            "# 四、开头结尾与标题\n\n## 4. 成稿\n\n"
            "<!-- BEGIN:TITLE -->\n未知之境\n<!-- END:TITLE -->\n\n"
            "<!-- BEGIN:INTRO -->\n" + "字" * intro_len + "\n<!-- END:INTRO -->\n\n"
            "<!-- BEGIN:OUTRO -->\n" + "字" * outro_len + "\n<!-- END:OUTRO -->\n",
        )

    def draft(self, run: Path) -> subprocess.CompletedProcess[str]:
        return run_cmd(["draft", str(run)], self.parent)

    def score_payload(
        self,
        run: Path,
        total: int = 52,
        scores: tuple[int, int, int] = (18, 17, 17),
        passed: bool = True,
        scope_conflict: bool = False,
        next_round_scope: list[str] | None = None,
    ) -> dict:
        word_count = count_text((run / "05-升格稿.md").read_text(encoding="utf-8"))
        return {
            "round": 1,
            "scope": "中",
            "target": {"total": 50, "floors": {"content": 16, "expression": 16, "development": 15}},
            "scores": {"content": scores[0], "expression": scores[1], "development": scores[2]},
            "total": total,
            "word_count": word_count,
            "baseline": {"total": 45, "source": "教师给分", "note": "原文例子未回扣"},
            "fidelity": {"level": "中", "new_chars": 100, "budget": 300, "kept": ["原文例子"], "removed": []},
            "fatal_issues": [],
            "scope_conflict": scope_conflict,
            "conflict_reason": "超出中改幅度" if scope_conflict else "",
            "passed": passed,
            "strengths": ["结构清楚", "例子扣题", "结尾回扣"],
            "deductions": [],
            "fixes": [] if passed else [{"section": "03-分论点段", "issue": "第2段例子后缺回扣", "instruction": "补一句因果回扣", "limit": "只改第2段，新增≤40字"}],
            "next_round_scope": [] if passed else (next_round_scope or ["03-分论点段"]),
            "notes": "结构完整，论证还可再推进。",
        }

    def write_score(self, run: Path, payload: dict, md_total: int | None = None) -> None:
        write(run / "06-评分.json", json.dumps(payload, ensure_ascii=False, indent=2))
        total = md_total if md_total is not None else payload["total"]
        write(
            run / "06-评分.md",
            "# 六、评分报告\n\n> 总分：" + str(total) + "/60｜目标：50/60｜达标：" + ("是" if payload["passed"] else "否") + "\n\n## 1. 结论\n\n测试。\n",
        )

    def test_init_layout_and_placeholder(self) -> None:
        run = self.init_run()
        self.assertTrue((run / "任务书.md").exists())
        self.assertTrue((run / "00-材料" / "03-评分标准.md").exists())
        self.assertIn("目标分数：50/60", (run / "任务书.md").read_text(encoding="utf-8"))
        self.assertIn("待整理", (run / "00-材料" / "01-题目.md").read_text(encoding="utf-8"))

    def test_full_pass_pipeline(self) -> None:
        run = self.init_run()
        self.write_materials(run)
        self.write_blocks(run)
        result = self.draft(run)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn("正文合计：850", result.stdout)
        self.write_score(run, self.score_payload(run))
        result = run_cmd(["check", "--stage", "all", str(run)], self.parent)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        result = run_cmd(["report", str(run)], self.parent)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        report = (run / "作文批改报告.md").read_text(encoding="utf-8")
        for text in ["# 《未知之境》作文批改报告", "## 评分速览", "# 一、审题立意", "# 五、升格稿", "# 六、评分报告", "# 附：原始材料"]:
            self.assertIn(text, report)

    def test_draft_word_count_fails(self) -> None:
        run = self.init_run()
        self.write_materials(run)
        self.write_blocks(run, intro_len=120, body_len=180, outro_len=120)
        result = self.draft(run)
        self.assertEqual(result.returncode, 2, result.stderr + result.stdout)
        result = run_cmd(["check", "--stage", "draft", str(run)], self.parent)
        self.assertEqual(result.returncode, 1, result.stderr + result.stdout)

    def test_score_total_mismatch(self) -> None:
        run = self.init_run()
        self.write_materials(run)
        self.write_blocks(run)
        self.assertEqual(self.draft(run).returncode, 0)
        payload = self.score_payload(run)
        payload["total"] = 50
        self.write_score(run, payload)
        result = run_cmd(["check", "--stage", "score", str(run)], self.parent)
        self.assertEqual(result.returncode, 4, result.stderr + result.stdout)

    def test_fail_then_revise(self) -> None:
        run = self.init_run()
        self.write_materials(run)
        self.write_blocks(run)
        self.assertEqual(self.draft(run).returncode, 0)
        payload = self.score_payload(run, total=49, scores=(17, 16, 16), passed=False)
        self.write_score(run, payload)
        result = run_cmd(["check", "--stage", "score", str(run)], self.parent)
        self.assertEqual(result.returncode, 2, result.stderr + result.stdout)
        result = run_cmd(["revise", str(run)], self.parent)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        task = (run / "任务书.md").read_text(encoding="utf-8")
        self.assertIn("## 第2轮返修指令", task)
        self.assertIn("当前轮次：2", task)
        self.assertIn("03-分论点段", task)

    def test_score_round_mismatch(self) -> None:
        run = self.init_run()
        self.write_materials(run)
        self.write_blocks(run)
        self.assertEqual(self.draft(run).returncode, 0)
        payload = self.score_payload(run)
        payload["round"] = 2
        self.write_score(run, payload)
        result = run_cmd(["check", "--stage", "score", str(run)], self.parent)
        self.assertEqual(result.returncode, 4, result.stderr + result.stdout)

    def test_scope_conflict_stops(self) -> None:
        run = self.init_run()
        self.write_materials(run)
        self.write_blocks(run)
        self.assertEqual(self.draft(run).returncode, 0)
        payload = self.score_payload(run, passed=False, scope_conflict=True)
        self.write_score(run, payload)
        result = run_cmd(["check", "--stage", "score", str(run)], self.parent)
        self.assertEqual(result.returncode, 3, result.stderr + result.stdout)
        before = (run / "任务书.md").read_text(encoding="utf-8")
        result = run_cmd(["revise", str(run)], self.parent)
        self.assertEqual(result.returncode, 3, result.stderr + result.stdout)
        after = (run / "任务书.md").read_text(encoding="utf-8")
        self.assertEqual(before, after)

    def test_revise_expands_scope(self) -> None:
        run = self.init_run()
        self.write_materials(run)
        self.write_blocks(run)
        self.assertEqual(self.draft(run).returncode, 0)
        payload = self.score_payload(run, total=49, scores=(17, 16, 16), passed=False, next_round_scope=["01-审题立意"])
        self.write_score(run, payload)
        result = run_cmd(["revise", str(run)], self.parent)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        task = (run / "任务书.md").read_text(encoding="utf-8")
        for name in ["01-审题立意", "02-分论点", "03-分论点段", "04-开头结尾标题"]:
            self.assertIn(name, task)

    def test_init_target_58_floors(self) -> None:
        run = self.init_run(target=58)
        task = (run / "任务书.md").read_text(encoding="utf-8")
        self.assertIn("目标分数：58/60", task)
        self.assertIn("内容≥19，表达≥19，发展≥18", task)

    def test_init_rejects_48(self) -> None:
        result = run_cmd(["init", "--title", "未知之境", "--target", "48", "--out", str(self.parent)], self.parent)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("48", result.stderr + result.stdout)

    def test_init_names_are_unique(self) -> None:
        first = self.init_run()
        second = self.init_run()
        self.assertNotEqual(first, second)

    def test_count_chars_cli(self) -> None:
        sample = self.parent / "sample.md"
        write(sample, "# 标题\n\n你好，世界。\n")
        result = subprocess.run(
            [sys.executable, str(COUNT), str(sample)],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("高考口径字数（非空白字符）：6", result.stdout)


if __name__ == "__main__":
    unittest.main()
