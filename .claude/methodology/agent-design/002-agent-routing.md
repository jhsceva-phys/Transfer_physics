# 002: 任务路由设计原则

## 原则

路由规则必须形成**互斥完备划分**——每个任务恰好匹配一个 agent，无遗漏无重叠。

## 路由设计三步法

### 1. 枚举所有任务类型
列出系统需要处理的所有任务。每个任务用动宾短语描述（"创建 skill"、"修改 agent"）。

### 2. 按职责边界分组
将任务按 agent 职责分组。每个 agent 的职责边界应互不重叠。
如果一个任务可以同时匹配两个 agent → 边界有问题，需要细化触发条件。

### 3. 设置兜底路由
当任务不匹配任何专业 agent 时 → 路由到 meta-agent。
meta-agent 负责：意图澄清 → 分解为子任务 → 分发到正确的 agent。

## 路由规则写法

```markdown
## 任务路由

- 新建/修改/删除 skill → skill-factory
- 新建/修改/删除 agent → agent-factory
- 编排多步骤任务 → workflow-orchestrator
- 不确定 / 多 agent 协作 → meta-agent
```

## 反例

### 反例 1：重叠路由
```
- 创建 skill → skill-factory
- 一切创建类任务 → meta-agent
```
"创建 skill"同时命中两条 → 路由歧义。

### 反例 2：遗漏
```
- 创建 skill → skill-factory
- 创建 agent → agent-factory
```
缺少"修改"、"删除"、"查询"等操作的路由 → 这些任务会漏到 meta-agent，增加不必要的调度开销。

### 反例 3：兜底缺失
没有 meta-agent 兜底 → 未匹配的任务无人处理。

## 校验清单

- [ ] 每条路由规则覆盖的操作动词完整（CRUD）
- [ ] 任意两条规则互斥（不存在同时命中两条的任务）
- [ ] 存在兜底路由
- [ ] 兜底路由指向 meta-agent
