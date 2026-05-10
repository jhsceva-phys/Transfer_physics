# 001: Skill frontmatter + 工作流规范

## 原则

Skill 是 Claude Code 的可调用能力单元。每个 skill 包含 YAML frontmatter（元信息）和 markdown body（指令）。

## Frontmatter 规范

```yaml
---
name: <kebab-case>        # 唯一标识，用于 /skill-name 调用
description: <one-line>   # 一句话用途，用于 Skill 列表展示
---
```

约束：
- `name` 必须 kebab-case，只能含小写字母、数字、连字符
- `description` 必须 ≤ 1 行，不加句号
- 禁止在 frontmatter 中添加未定义字段

## Body 三段结构

```markdown
## Trigger
何时被触发。用自然语言描述，但必须包含可判定的信号词。
例："/ 用户说"帮我创建"+"skill" → 触发 / 用户说"新建 agent" → 触发"

## Workflow
步骤化指令。每步≤1行，以动词开头。串行用 →，并行用 ∥。
步骤粒度：每步对应一次文件读写或一次用户交互。

## Constraints
硬约束，每条以"必须"或"不"开头。
```

## 反例

### 反例 1：frontmatter 缺字段
```yaml
---
name: my-skill
---
```
缺少 `description` → Skill 列表无法展示用途。

### 反例 2：description 过长
```yaml
description: This skill helps users create new skills by guiding them through the process of defining the skill name, description, trigger conditions, and workflow steps.
```
超过一行，在 Skill 列表中显示截断。

### 反例 3：Trigger 段不可判定
```
## Trigger
当用户需要帮助时触发。
```
"需要帮助"不可判定——几乎所有对话都包含求助意图。

### 反例 4：Workflow 步骤粒度过粗
```
## Workflow
1. 创建完整 skill
```
一步完成所有事 → 出错时无法定位到具体环节。

## 校验清单

- [ ] frontmatter 含 name + description，无多余字段
- [ ] name 符合 kebab-case
- [ ] description ≤ 1 行，无句号
- [ ] Body 含 Trigger / Workflow / Constraints 三段
- [ ] Trigger 包含至少一个可判定的信号词
- [ ] Workflow 每步 ≤ 1 行，以动词开头
- [ ] Constraints 每条以"必须"或"不"开头
