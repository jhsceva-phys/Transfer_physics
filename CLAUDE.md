# CLAUDE.md

## 项目

benben — 独立 Claude Agent 工作流生态沙箱。一个元 agent 调度三个工厂 agent，完整模拟 Claude Code 的 agent/skill/workflow 创建与管理闭环。

## 边界约束（硬）

- **只读取 `benben/` 目录内文件**，不跨目录读取任何外部内容
- **waterbaby_cc 零接触**：不读、不引用、不依赖 waterbaby_cc 任何文件
- 所有新创建的 agent/skill/workflow 落在 `benben/` 内

## 工作空间分区（Tier 1 — 每次会话必知）

- `.claude/` — 主 agent 配置（agent 定义、skill 库、方法论、memory）
- `workspaces/` — 子 agent 专属，一 agent 一目录，物理隔离

## Agent 速查

| Agent | 文件 | 方向 |
|-------|------|------|
| meta-agent | .claude/agents/meta-agent.md | 路由：意图解析 → 能力匹配 → 子 agent 调度 |
| skill-factory | .claude/agents/skill-factory.md | 创建：Skill 设计→生成→校验→注册 五步流水线 |
| agent-factory | .claude/agents/agent-factory.md | 创建：Agent 设计→生成→校验→注册→回写 六步流水线 |
| workflow-orchestrator | .claude/agents/workflow-orchestrator.md | 编排：任务分解→DAG 编排→执行→聚合 |

## 任务路由（Tier 2 — 任务相关时才读）

- 新建/修改/删除/调试 skill → skill-factory
- 新建/修改/删除 agent → agent-factory
- 编排多步骤工作流（跨 agent 或跨 skill）→ workflow-orchestrator
- 意图不明 / 涉及多 agent 协作 / 生态级管理 → meta-agent
- 查询方法论 / 设计原则 → 先查 .claude/methodology/INDEX.md

## 排错入口（Tier 3 — 遇到具体问题时再查）

- Skill 创建失败 → .claude/methodology/skill-design/001-skill-structure.md 的反例段
- Agent 路由冲突 → .claude/methodology/agent-design/002-agent-routing.md
- 工作流死锁 / 循环依赖 → .claude/methodology/workflow-design/001-pipeline-pattern.md

## 核心约束

- Karpathy 四原则：Think Before Coding / Simplicity First / Surgical Changes / Goal-Driven Execution
- Agent 工作空间物理隔离
- 方法论入库标准：可跨 agent 复用 + 含清晰反例才入库
- 新 agent/skill 必须通过对应 factory 校验后才写入

## 推理预算定向投放

| 级别 | 任务类型 | 推理深度 | 例子 |
|------|---------|---------|------|
| L1 | 机械操作 | 短 | 改 skill frontmatter 字段、注册表更新 |
| L2 | 局部决策 | 中 | 设计一个 skill 的工作流、确定 agent 触发条件 |
| L3 | 架构决策 | 长 | 新增 agent、调整路由规则、方法论修订 |
| L4 | 元层面 | 最长 | agent-factory 自修改、生态级重构 |
