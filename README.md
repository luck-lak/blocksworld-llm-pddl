# Blocksworld LLM Planning

[课程项目网址](https://www.lamda.nju.edu.cn/guolz/IntroAI/sp2026/project5.html)

用大语言模型做积木世界（Blocksworld）规划 —— 南京大学《人工智能导论》（IntroAI, Spring 2026）Project 5。

> **Q1 25/25 · Q2 25/25 · 机器评分 55/55** · 评测模型 `deepseek-chat`（temperature=0）

## 目录

1. [项目简介](#项目简介)
2. [最终成绩](#最终成绩)
3. [解题思路：Q1 与 Q2](#解题思路q1-与-q2)
4. [Q1 Prompt 设计过程（三阶段迭代）](#q1-prompt-设计过程三阶段迭代)
5. [Q2 Prompt 设计过程（三个问题逐一击破）](#q2-prompt-设计过程三个问题逐一击破)
6. [Q1 vs Q2 对比](#q1-vs-q2-对比)
7. [调试迭代记录](#调试迭代记录)
8. [如何复现](#如何复现)
9. [仓库结构](#仓库结构)
10. [致谢与来源](#致谢与来源)

## 项目简介

Blocksworld 是经典规划问题：给定积木的初始摆放与目标摆放，智能体通过 `PICKUP / PUTDOWN / UNSTACK / STACK` 四种动作完成任务。本项目不写搜索算法，核心是 **Prompt 工程** —— 让 LLM 自己规划：

- **Q1（25 分）**：让 LLM 直接输出动作序列
- **Q2（30 分）**：让 LLM 把题目翻译成 PDDL problem 文件，再交给 `pyperplan` 规划器求解

25 个任务分五档：`public`（4 个，结构化状态 + 自然语言）、`nl_only`（5 个）、`hidden`（3 个）、`hard`（3 个）、`extreme`（10 个，最多 9 块、26 步）。其中**只有 4 个任务带结构化状态，其余 21 个只给自然语言** —— 真正的难点是让 LLM 从自然语言里准确读出状态，这也是本项目调试中花时间最多的地方。

## 最终成绩

| 项目 | 通过率 | 得分 |
|:---:|:---:|:---:|
| Q1（LLM 直接出动作） | 25/25（100%） | 25 / 25 |
| Q2（LLM + PDDL） | 25/25（100%） | 30 / 30 |
| **机器评分合计** | **50/50** | **55 / 55** |

逐题明细（每个 task 的 Q1/Q2 是否通过、步数、耗时）见 [`results/results.json`](results/results.json)。

📄 **完整实验报告（11 页）**：Q1/Q2 的 Prompt 设计全过程、25 题结果表、Q1 vs Q2 对比分析 —— 见 [reports/Blockworld实验报告.pdf](reports/Blockworld实验报告.pdf)。

## 解题思路：Q1 与 Q2

**Q1 —— LLM 直接输出动作序列。** LLM 既要读懂题目，又要保证整条计划每一步都合法。Prompt 里的关键设计：

- 写明 4 类动作的前提条件与易错点（如：只能 `PICKUP` 状态为 `clear` 的积木）
- 要求每一步动作先自查合法性
- 要求用【推理】部分逐步记录执行后的所有积木状态（谓词形式），避免步与步之间遗忘状态
- 输出约束：在【动作序列】标记后每行只输出一个动作；解析函数优先从标记提取，兼容编号和 Markdown 围栏等旧格式

**Q2 —— LLM 生成 PDDL，规划器保证正确性。** LLM 只负责把题目“翻译”成合法的 `problem.pddl`，正确性交给 `pyperplan` 的 BFS 求解。Prompt 里的关键设计：

- 强调 PDDL 语法：参数用空格分隔（`(on A B)` 而非 `(on A,B)`）、`:objects` 不遗漏、`:goal` 只写 `on`/`ontable`
- 加入自然语言 → PDDL 的翻译规则（“从底到顶”的翻译、`on(x,y)` 方向）
- 硬性输出约束：必须以 `(define` 开头、以 `)` 结尾，禁止任何 PDDL 之外的内容
- 要求完成后按自查清单核验状态是否有矛盾

## Q1 Prompt 设计过程（三阶段迭代）

| 阶段 | 做法 | 结果 |
|:---:|------|------|
| 一 | 往 prompt 里罗列更具体的要求（从自然语言推断状态要对照复查、逐步检查状态、输出前自检） | **失败**：LLM 始终过不了 `task_02`，经常忽略动作前提，比如直接拿起上面还压着积木的积木 |
| 二 | 人为规定解题策略：先把所有积木放到桌上，再按目标状态从底向上堆 | 正确率很高，但 LLM 更像“翻译器”而不是“规划器”，不符合题目意图 |
| 三 | 放开规划权，只保留前提条件、自检、状态跟踪和格式约束，让 LLM 自己决定构建顺序 | **25/25 全部通过**。分析原因：解题流程 + 格式示例起到了 few-shot 的作用 |

最终版 Prompt 见 [`my_planner/prompt_templates/q1_prompt.txt`](my_planner/prompt_templates/q1_prompt.txt) 和 [`my_planner/q1_llm_prompt_planner.py`](my_planner/q1_llm_prompt_planner.py)。

## Q2 Prompt 设计过程（三个问题逐一击破）

调试中主要遇到三个问题，逐一“打补丁”解决：

1. **`on` 方向写反** → 在解题流程中加入“逐条自查 `on` 方向”（写完每条 `(on x y)` 朗读“x 在 y 上面”），并附自查清单
2. **自然语言翻译把底/顶搞反** → 加入翻译规则：自然语言“从底到顶 X, Y, Z”应翻译为 `(ontable X)`、`(on Y X)`、`(on Z Y)`，并给出禁止的常见反例
3. **输出格式不可控**（LLM 会附带自查清单、Markdown 等）→ 硬性要求以 `(define` 开头、以 `)` 结尾，禁止输出任何 PDDL 之外的内容

几轮迭代后 Q2 同样达到 **25/25**。最终版见 [`my_planner/prompt_templates/q2_pddl_prompt.txt`](my_planner/prompt_templates/q2_pddl_prompt.txt)。

## Q1 vs Q2 对比

| 维度 | Q1 | Q2 |
|------|------|------|
| 分工 | LLM 负责全部规划 | LLM 只做 NL → PDDL 翻译，规划器求解 |
| 关键设计 | 推理过程实现步间状态跟踪 | 翻译规则 + PDDL 语法/格式约束 |
| 稳定性 | 同一问题输出不一定相同（即使 `temperature=0`），偶尔会解错 | 更稳定，出错多集中在输出格式没约束好 |
| 速度 | 直接输出动作，快 | `task_20` 等难题调用规划器求解耗时较长 |

## 调试迭代记录

从“先全放到桌子”的粗糙策略到 25/25 全通过，共保留了 7 个版本的评测结果：

| 版本 | Q1 | Q2 | 总分 | 说明 |
|:---:|:---:|:---:|:---:|------|
| 1 | 92% | 64% | 42.2 | 先全放到桌子再搭目标，步骤多、容易错 |
| 2 | 100% | 76% | 47.8 | Q1 先行跑通 |
| 3 | 100% | 92% | 52.6 | Q2 自然语言提取状态出错 |
| 4 | 96% | 96% | 52.8 | Q1/Q2 各差一题 |
| 5 | 100% | 96% | 53.8 | Q2 输出格式没约束好 |
| 6 | 92% | 100% | 53.0 | Q2 已满分，Q1 回退出错 |
| 7 | 100% | 100% | **55.0** | 最终版：全部通过 |

原始 JSON 见 [`results/iterations/`](results/iterations/)，更详细的说明见 [results/iterations/README.md](results/iterations/README.md)。

## 如何复现

```bash
pip install -r requirements.txt

# 配置环境变量（评测统一使用 deepseek-chat，只需填 API Key，请勿把 Key 提交到仓库）
export OPENAI_API_KEY="你的 deepseek-key"
export LLM_PROVIDER="openai-compatible"
export LLM_BASE_URL="https://api.deepseek.com"
export LLM_MODEL="deepseek-chat"

# 调试单个任务
python run_q1.py --task tasks/public/task_01.json
python run_q2.py --task tasks/public/task_02.json

# 一键自测全部 25 个任务，生成 results.json
python evaluate.py --output results.json
```

## 仓库结构

```
├── my_planner/                  # 学生实现（本仓库核心，课程允许修改的唯一目录）
│   ├── q1_llm_prompt_planner.py # Q1：拼 Prompt、解析输出、串流程
│   ├── q2_llm_pddl_planner.py   # Q2：生成 PDDL、清洗、调规划器、串流程
│   └── prompt_templates/        # Prompt 草稿
├── env/                         # 课程提供的积木世界环境（勿改）
├── pddl/                        # 课程提供的 domain.pddl（勿改）
├── tasks/                       # 课程提供的 25 个任务（勿改）
├── run_q1.py / run_q2.py        # 调试单个任务
├── evaluate.py / llm_client.py  # 评测脚本 / LLM 客户端
├── requirements.txt             # 依赖（openai、pyperplan）
├── STUDENT_GUIDE.md             # 课程学生指南
├── results/
│   ├── results.json             # 最终评测结果（25/25）
│   └── iterations/              # 调试过程 7 个历史版本
├── outputs/                     # Q2 生成的 25 个 problem.pddl
└── reports/
    └── Blockworld实验报告.pdf   # 11 页实验报告
```

## 致谢与来源

- 课程页面：[Project 5: 用大语言模型做积木世界规划](https://www.lamda.nju.edu.cn/guolz/IntroAI/sp2026/project5.html)
- 代码框架（`env/`、`pddl/`、`tasks/`、`run_*.py`、`evaluate.py`、`llm_client.py`、`STUDENT_GUIDE.md`）来自课程提供的 `blockworld_student` 脚手架
- `my_planner/` 为学生实现，只修改了课程允许的目录
