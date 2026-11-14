# AGENTS.md — 高考作文修改技能仓库

## 仓库结构

```
作文/
├── skills/gaokao-essay-revision/ # 技能本体
│   ├── SKILL.md                  # 技能主文件（YAML 头不可随意改）
│   ├── references/               # 分类技法资料，按需查阅
│   ├── appendix/                 # 技巧原文与书稿原文件（附录，只读）
│   └── scripts/count_chars.py    # 字数统计
├── .gitignore
├── README.md
└── AGENTS.md
```

运行时材料（题目、学生作文、修改计划、升格稿）放在工作目录，但不入库。

## 约定

- 技巧原文在 `skills/gaokao-essay-revision/appendix/`，是**只读素材**。需要调整参考文件时，改 `references/`，不要回头改原文。
- `references/` 的文件按主题拆分，文件开头有来源说明；保持“保留原文、只做分段整理”的原则。
- `SKILL.md` 的 YAML 头部是技能清单，改 `name` 会破坏触发；只改正文或按需同步 `description`。
- 新增参考文件时，同步更新 `references/00-索引.md` 的文件清单与路由表。
- 字数以 `python skills/gaokao-essay-revision/scripts/count_chars.py` 为准，800–900 字（含标点，不含标题）。
- 提交信息用中文，一步一提交；涉及技能的改动与输出文件分开提交。
- 技能运行时要求“每次产出都提交 git，没有仓库先创建”；仓库本身的开发提交也按步骤进行。

## 修改建议

- 这是纯 Markdown + 一个 Python 脚本的仓库，没有构建步骤和依赖安装。
- 修改技能流程后，用自己准备的题目与学生作文完整跑一遍：审题 → 诊断 → 计划 → 审批 → 升格稿 → 字数核对。
- 学生作文、题目解析、修改计划、升格稿属于运行时材料，默认不入库（见 `.gitignore`）。
- 输出给学生的语言要“像学生自己写的”，不要把技法资料里的真题例子、口头禅直接搬进升格稿。
