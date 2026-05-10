---
name: skill-bootstrap
description: 引导用户创建第一个 Claude Code skill
---

## Trigger
用户说"创建第一个 skill" / "新建 skill" / "帮我做一个 skill" / "create skill"，且 skill_registry.json 为空或用户声明是新手。

## Workflow

1. 确认需求 → 问用户三个问题：skill 要解决什么问题？何时触发？输出什么？
2. 生成 name → 根据用户回答推导 kebab-case 名称，展示给用户确认
3. 生成 description → 用一句话概括 skill 用途（≤1行）
4. 起草 Trigger 段 → 列出 2-3 个可判定的触发信号词
5. 起草 Workflow 段 → 分解为 3-5 个动词开头的步骤
6. 起草 Constraints 段 → 列出 2-3 条"必须"或"不"开头的约束
7. 组装 → 展示完整的 skill 文件预览
8. 写入 → 用户确认后，委托 skill-factory 写入 `.claude/skills/` 并注册

## Constraints

- 必须通过 skill-factory 写入和注册，不允许跳过校验直接写文件
- 每一步必须等待用户确认后再继续
- name 必须符合 kebab-case 规范
- 不创建没有 clear trigger 的 skill
