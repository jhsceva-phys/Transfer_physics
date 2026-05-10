---
name: agent-bootstrap
description: 引导用户创建第一个 Claude Code agent
---

## Trigger
用户说"创建第一个 agent" / "新建 agent" / "帮我做一个 agent" / "create agent"，且 agent_registry.json 为空或用户声明是新手。

## Workflow

1. 确认需求 → 问用户：agent 要负责什么领域？什么任务应该路由给它？它需要什么数据？
2. 路由分析 → 对照已有 agent 的触发条件，确认新 agent 不与已有 agent 重叠
3. 生成身份 → 一句话声明 agent 的职责边界
4. 设计触发条件 → 列出 2-4 条可判定（能答是/否）的触发规则
5. 设计工作流 → 分解为 3-6 个动词开头的步骤，标注串行(→)与并行(∥)
6. 设定硬约束 → 列出 3-5 条以"不"或"必须"开头的约束，确保每条可验证
7. 设定输出规范 → 指定文件路径或格式要求
8. 组装五段 → 展示完整 agent 定义预览
9. 写入 → 用户确认后，委托 agent-factory 写入、注册、回写 CLAUDE.md

## Constraints

- 必须通过 agent-factory 写入和注册，不允许跳过校验
- 每一步必须等待用户确认后再继续
- 新 agent 的触发条件必须与已有 agent 互斥
- 不创建五段不全的 agent
- 不跳过路由冲突检查
