#!/usr/bin/env python3
"""静态检查子智能体提示词与技能文档的关键内容。"""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "gaokao-essay-revision"
AGENTS = SKILL / "agents"

ROLE_FILES = ["整理.md", "审题立意.md", "分论点.md", "分论点段.md", "开头结尾标题.md", "评分.md"]


class AgentPromptTest(unittest.TestCase):
    def read(self, path: Path) -> str:
        self.assertTrue(path.exists(), "缺少文件：" + str(path))
        return path.read_text(encoding="utf-8")

    def test_common_rules(self) -> None:
        text = self.read(AGENTS / "00-通用规则.md")
        for keyword in ["修改幅度", "输出规范", "返修模式", "返回格式", "阻塞"]:
            self.assertIn(keyword, text)

    def test_six_roles_have_method_examples_and_return(self) -> None:
        for name in ROLE_FILES:
            text = self.read(AGENTS / name)
            self.assertIn("方法", text, name + " 缺少方法段")
            self.assertIn("真题", text, name + " 缺少真题")
            self.assertIn("示例", text, name + " 缺少示例")
            self.assertIn("返回格式", text, name + " 缺少返回格式")
            self.assertIn("2024", text, name + " 缺少 2024 真题")
            self.assertIn("2023", text, name + " 缺少 2023 真题")

    def test_blocks(self) -> None:
        text = self.read(AGENTS / "分论点段.md")
        self.assertIn("BEGIN:BODY", text)
        self.assertIn("END:BODY", text)
        text = self.read(AGENTS / "开头结尾标题.md")
        for marker in ["BEGIN:TITLE", "BEGIN:INTRO", "BEGIN:OUTRO"]:
            self.assertIn(marker, text)

    def test_scoring_schema(self) -> None:
        text = self.read(AGENTS / "评分.md")
        for keyword in ["06-评分.json", "passed", "fidelity", "scope_conflict", "next_round_scope"]:
            self.assertIn(keyword, text)

    def test_readme_and_rubric(self) -> None:
        text = self.read(AGENTS / "README.md")
        for name in ROLE_FILES:
            self.assertIn(name.replace(".md", ""), text)
        rubric = self.read(SKILL / "assets" / "评分标准模板.md")
        for target in ["50", "52", "55", "58"]:
            self.assertIn(target, rubric)
        self.assertNotIn("| 48 |", rubric)

    def test_skill_routes_to_pipeline(self) -> None:
        text = self.read(SKILL / "SKILL.md")
        for name in ROLE_FILES:
            self.assertIn(name.replace(".md", ""), text)
        for keyword in ["essay_pipeline.py", "init", "draft", "check", "revise", "report"]:
            self.assertIn(keyword, text)
        self.assertIn("50", text)
        self.assertIn("58", text)


if __name__ == "__main__":
    unittest.main()
