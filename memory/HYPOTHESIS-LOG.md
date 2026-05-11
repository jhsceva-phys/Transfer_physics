# 假设检验日志

## 参数枚举表（写假设时只能复制下表参数标识，禁止自由命名）

| 参数标识 | skill 中位置 | 含义 | 当前值 (v1.0) |
|---------|-------------|------|-------------|
| `consensus_threshold` | Alpha 检查 1 | Strong Buy 占比 >X% 即非 alpha | 70% |
| `catalyst_count` | Alpha 检查 2 | 非共识催化剂最低数量 | 3 |
| `normalized_pe_limit` | Alpha 检查 3 | normalized PE 上限 | 30 |
| `drawdown_ath_pct` | Alpha 检查 4 | 距 ATH 回撤阈值 | 20% |
| `capex_ebitda_warning` | Cycle 维度 3 | capex/EBITDA 警戒线 | 70% |
| `cycle_negative_dim_count` | Cycle 阶段判定 | 负向维度数→阶段映射 | 1-2=过渡早期, 3=过渡中后期, 4=兑现 |
| `ai_purity_floor` | 框架边界 | AI 暴露纯度底线 | 40% |
| `high_beta_position_limit` | 组合约束 | 高 β 单只仓位上限 | 7% |
| `momentum_return_5x` | Alpha 检查 4 | 涨幅达此线 = 大概率 momentum | 5x |
| `momentum_return_10x` | Alpha 检查 4 | 涨幅达此线 = 几乎必然 late momentum | 10x |

---

## 假设条目

### HYP-001 · GOOGL-2026-05-10

```
依赖参数: capex_ebitda_warning, cycle_negative_dim_count
预测：若 FY2026 H2 任一 hyperscaler (MSFT/AMZN/ORCL) capex guidance 下调 >10%，
      则 GOOGL cycle 判定从"过渡中后期"降级为"见顶兑现期"
验证窗口：2026-07-01 ~ 2026-10-31
状态：待验证
```

### HYP-002 · GOOGL-2026-05-10

```
依赖参数: consensus_threshold
预测：若连续两季企业 AI ROI"显著回报"比例 <30%（当前 29%），
      则整个 AI sector cycle 判定统一降一档
验证窗口：2026-07-01 ~ 2026-12-31
状态：待验证
```

### HYP-003 · GOOGL-2026-05-10

```
依赖参数: drawdown_ath_pct, momentum_return_5x
预测：若 90 天内 GOOGL 从当前价 $399 回撤 >15%（跌破 $340），
      且同期 S&P 500 未出现 >10% 回撤，则 GOOGL 的"核心持仓"属性仍成立，
      回撤后 $280-340 区间为有效 DCA 加仓区间
验证窗口：2026-05-10 ~ 2026-08-08
状态：待验证
```

### HYP-004 · NVDA-2026-05-10

```
依赖参数: cycle_negative_dim_count
预测：若 2026 H2 任一 hyperscaler (MSFT/AMZN/GOOGL/META) 公开下修 capex guidance >10%，
      则 NVDA cycle 判定从"过渡早期"降级为"过渡中后期-兑现期"
验证窗口：2026-07-01 ~ 2026-12-31
状态：待验证
```

### HYP-005 · NVDA-2026-05-10

```
依赖参数: consensus_threshold, normalized_pe_limit
预测：若 NVDA Q1 FY2027 财报（2026-05-20）Non-GAAP 毛利率未恢复至 70%+
      （含 H20 计提前水平），则 NVDA alpha 判定从 late momentum 降级为 priced-in beta
验证窗口：2026-05-20 ~ 2026-06-15
状态：待验证
```

### HYP-006 · NVDA-2026-05-10

```
依赖参数: drawdown_ath_pct, momentum_return_5x
预测：若 90 天内 NVDA 从当前价 $215 回撤 >15%（跌破 $183 trailing stop），
      且同期 AI 板块（SOXX / AI 50 指数）集体回撤 >10%，则情景3"兑现期"
      概率从 25% 上调至 >40%，应启动全局减仓而非仅 NVDA 减仓
验证窗口：2026-05-10 ~ 2026-08-08
状态：待验证
```

### HYP-007 · VRT-2026-05-11

```
依赖参数: cycle_negative_dim_count, momentum_return_10x
预测：若 2026 H2 任一 hyperscaler (MSFT/AMZN/GOOGL/META) capex guidance 下调 >10%，
      则 VRT cycle 判定从"过渡早期"降为"过渡中后期-兑现期"，建议仓位降至 0%
验证窗口：2026-07-01 ~ 2026-12-31
状态：待验证
```

### HYP-008 · VRT-2026-05-11

```
依赖参数: consensus_threshold, normalized_pe_limit
预测：若 VRT Q2 2026 财报（预计 7 月）有机增速从 23% 降至 <15%，
      则 VRT alpha 判定从 priced-in beta 进一步恶化（无法维持当前 premium valuation），
      应启动清仓
验证窗口：2026-07-01 ~ 2026-08-15
状态：待验证
```

### HYP-009 · VRT-2026-05-11

```
依赖参数: drawdown_ath_pct, momentum_return_5x, momentum_return_10x
预测：若 90 天内 VRT 从当前价 $340 回撤 >20%（跌破 $272 trailing stop），
      且无 VRT 个股特定利好（如大额新合同公告），则确认 priced-in beta 判定正确，
      VRT 在 AI 周期中无超额收益。同时触发重新评估 L5 层所有标的的仓位
验证窗口：2026-05-11 ~ 2026-08-09
状态：待验证
```

---

## 反馈回路规则

### 触发条件

复盘后，若某预测类型满足：
1. 证伪率 > 50%
2. 已验证样本 ≥ 3

→ 在日志底部追加 [FEEDBACK-PENDING] 条目，格式：

```
[FEEDBACK-PENDING] {日期}
预测类型: {类型名}
证伪率: {X%} ({证伪数}/{验证数})
建议调整: {参数标识} 从 {旧值} → {新值}
```

### 确认与冷却

用户确认后：
```
[FEEDBACK-APPLIED] {日期}
参数: {参数标识} 从 {旧值} → {新值}
来源: {相关 HYP 编号}
冷却: 至少积累 3 个新样本后方可再次触发本参数检查（预计 {日期}）
```

### STALE 出口

同一参数连续两次 [FEEDBACK-APPLIED] 但证伪率未改善 → 标记为 [FEEDBACK-STALE]。
STALE 状态积累 10 个新样本后强制提示：

```
⚠️ [FEEDBACK-STALE] 参数 "{参数标识}" 已积累 10 个新样本（STALE 后），
   当前证伪率: XX%。请人工评估：
   a) 放弃该假设类型追踪  b) 重写参数逻辑  c) 维持现状，重置为可触发
```

### 过期处理

每次生成统计快照时，扫描全部条目，验证窗口已过期且状态="待验证"的自动改为"已过期（未复盘）"，不计入证伪率但计入覆盖率警告。

---

## 统计快照

_（首次复盘后自动生成，此后每次复盘覆盖更新）_
