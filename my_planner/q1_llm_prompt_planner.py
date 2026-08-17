"""
Q1: 纯 LLM Prompt 规划器 —— 学生实现

这是一个基础可用版本（弱 Prompt）。你需要在此基础上优化 Prompt 设计，
提升规划成功率。参考思路：
  - 在 Prompt 中明确四类动作的前提条件
  - 要求 LLM 逐步检查状态，但不输出推理过程
  - 通过 Few-shot 示例帮助 LLM 理解输出格式

当前版本问题（请改进）：
  - 未告知 LLM 动作的前提条件 → LLM 可能生成不可执行的动作/////（其实给的模板已经解决了）
  - 未要求 LLM 进行内部自检 → 长计划容易出错
  - NL-only 任务没有结构化状态时，LLM 需要自行从自然语言提取
"""

import re
from typing import List, Dict


def build_prompt(task: Dict) -> str:
    """
    构造发给 LLM 的 Prompt。当前为基础版本，请优化。
    """
    blocks = task["blocks"]
    initial = task.get("initial_state", [])
    goal = task.get("goal_state", [])
    nl = task.get("natural_language", "")

    # 如果有结构化状态就用，否则只靠自然语言
    if initial and goal:
        init_str = ", ".join(initial)
        goal_str = ", ".join(goal)
    else:
        init_str = f"[需要从自然语言中推断]"
        goal_str = f"[需要从自然语言中推断]"

    prompt = f"""Solve this Blocksworld planning problem.

前置知识：
blockworld状态由 5 个谓词描述：ontable(A)（A 在桌上）、on(A,B)（A 摞在 B 上）、clear(A)（A 顶上没东西）、holding(A)（手拿着 A）、handempty（手空）。

Available actions (use exact format):
  PICKUP(x)  — pick up x from table (requires: x on table, x clear, hand empty)
  PUTDOWN(x) — put x on table (requires: holding x)
  UNSTACK(x,y) — take x off y (requires: x on y, x clear, hand empty)
  STACK(x,y)  — put x on y (requires: holding x, y clear)

易错点（采取相应动作时要自查是否有相应错误，如果有，不能进行这步动作）：
1.PICKUP一个积木的时候，要保证它的上面没有其它积木，也就是说只能PICKUP状态为clear的积木
2.UNSTACK(x,y) — x 必须在 y 上面，且 x不能被积木压着
3.STACK(x,y) — y 必须 clear，手必须拿着 x
4.PUTDOWN(x) — 手必须拿着 x

解题流程：
1.先确定有哪些积木
2.确定初始状态的积木情况，如果有结构化状态就用，否则要自己从自然语言中推断
3.确定最终状态的积木情况，如果有结构化状态就用，否则要自己从自然语言中推断
4.你要自己规划方案，条理清晰地采取动作从初始状态到目标状态，建议先分析目标堆栈的结构，确定构建顺序，避免积木被压后无法拿起
5.（要求）采取的每一步动作要先检查动作是否合法
6.（为了实现步与步之间不遗忘状态）在【推理】部分中，每执行一步动作，立即写出执行后所有block的状态（用谓词形式），作为下一步推理的依据。



输出格式要求：
    先进行内部推理（逐步检查状态、判断合法性），用【推理】标记。
    推理完成后，在【动作序列】标记后面，每行一个动作，只输出动作，不要注释和解释。

格式示例：
【推理】

  （这里写你的逐步推理过程，用于你自己追踪状态变化）

【动作序列】
    UNSTACK(C,A)
    PUTDOWN(C)
    PICKUP(B)
    STACK(B,C)
    PICKUP(A)
    STACK(A,B)



下面是题目信息：

Blocks: {', '.join(blocks)}
Initial: {init_str}
Goal: {goal_str}
Description: {nl}

"""

    return prompt


def parse_llm_output(response: str) -> List[str]:
    """
    从 LLM 文本输出中解析动作序列。
    优先从【动作序列】标记后提取动作，兼容旧格式。
    """
    # 优先提取【动作序列】标记后的内容
    m = re.search(r'【动作序列】\s*\n(.*)', response, re.DOTALL)
    if m:
        response = m.group(1)

    # 去除 markdown 代码围栏
    response = re.sub(r'```[a-zA-Z]*\n?', '', response)
    response = re.sub(r'```', '', response)

    actions = []
    # 匹配格式：可选的编号 + ACTION(ARG1,ARG2)，允许行尾有额外内容
    pattern = re.compile(
        r'^\s*(?:\d+[\.\)]\s*)?(PICKUP|PUTDOWN|UNSTACK|STACK)\s*\(([^)]+)\)',
        re.IGNORECASE
    )

    for line in response.strip().split('\n'):
        line = line.strip()
        if not line:
            continue
        m = pattern.match(line)
        if m:
            name = m.group(1).upper()
            args = [a.strip().upper() for a in m.group(2).split(',')]
            actions.append(f"{name}({','.join(args)})")

    return actions


def plan_with_llm(task: Dict, llm_client) -> List[str]:
    """
    完整 Q1 流程：build_prompt → 调 LLM → parse_llm_output。
    llm_client 提供 .chat(prompt: str) -> str 方法。
    """
    prompt = build_prompt(task)
    response = llm_client.chat(prompt)
    plan = parse_llm_output(response)
    return plan
