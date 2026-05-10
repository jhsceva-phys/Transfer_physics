# 001: Agent→Skill→Agent 串联模式

## 原则

复杂任务应被分解为 Agent→Skill→Agent 的流水线（pipeline），每一步的输入来自前一步的输出，通过 workspace 传递数据，不直接相互调用。

## 流水线模式

```
用户意图 → meta-agent(路由) → [agent-1 → skill → agent-2 → ...] → 结果聚合
```

### 阶段

1. **意图解析**（meta-agent）：理解用户需求，匹配到流水线模板或拆分为子任务
2. **任务分解**（workflow-orchestrator）：将子任务拆成 agent/skill 步骤，构建 DAG
3. **步骤执行**（各 agent/skill）：各步骤读写自己的 workspace，通过 registry 交换状态
4. **结果聚合**（workflow-orchestrator）：收集各步骤输出，生成最终结果

### 数据传递方式

Agent 之间不直接通信。数据通过以下方式传递：
- **Registry 文件**：上一步 agent 写入 registry（`skill_registry.json` 等），下一步 agent 读取
- **Workspace 文件**：每个 agent 在自己的 workspace 中写中间产物，下游 agent 读取

## DAG 编排规则

1. **无循环依赖**：流水线必须是有向无环图
2. **单步原子性**：每一步要么完成（写入 registry），要么不写
3. **失败隔离**：任一步失败不污染已完成步骤的输出

## 反例

### 反例 1：Agent 直接调用 Agent
```markdown
skill-factory 完成后直接调用 agent-factory 注册新 agent
```
skill-factory 不应知道 agent-factory 的存在 → 应通过 workflow-orchestrator 编排。

### 反例 2：循环依赖
```
Agent A 的输入依赖 Agent B 的输出，Agent B 的输入依赖 Agent A 的输出
```
死锁。必须重新设计，打破循环。

### 反例 3：跳过 orchestrator
```
用户在 meta-agent 中直接指定 agent 执行顺序
```
meta-agent 只做路由，不做编排。多步骤任务应交给 workflow-orchestrator。

## 校验清单

- [ ] 流水线步骤间无循环依赖
- [ ] 数据传递通过 registry 或 workspace 文件
- [ ] 各 agent 不直接引用其他 agent
- [ ] 存在失败处理策略（哪步失败停在哪）
