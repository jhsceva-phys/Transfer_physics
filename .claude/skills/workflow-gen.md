---
name: workflow-gen
description: 根据自然语言需求自动生成工作流 DAG 定义
---

## Trigger
用户描述了一个涉及多步骤的任务，或说"编排工作流" / "生成流水线" / "generate workflow" / "create pipeline"。

## Workflow

1. 解析需求 → 提取所有动作（动词+名词），识别顺序依赖词（"先"/"然后"/"之后"/"同时"）
2. 分组为步骤 → 每个独立动作映射为一个 agent 或 skill 调用
3. 确定依赖 → 分析步骤间的输入输出关系，构建依赖图
4. 生成 DAG → 输出步骤列表，每个步骤含：id、agent_or_skill、depends_on、input、expected_output
5. 循环检测 → 检查 DAG 无循环依赖，如果有则报告并建议修正
6. 展示 → 以文本 DAG 图展示给用户确认
7. 写入 → 用户确认后，委托 workflow-orchestrator 写入 pipeline_registry.json

## Constraints

- 必须通过 workflow-orchestrator 写入流水线定义
- 不允许生成有循环依赖的 DAG
- 每步必须指定明确的 agent 或 skill 名称
- 不猜测 agent 的能力——必须对照 CLAUDE.md agent 速查表选择
- 依赖关系必须基于数据流（上一步的输出是下一步的输入），不允许凭空添加依赖
