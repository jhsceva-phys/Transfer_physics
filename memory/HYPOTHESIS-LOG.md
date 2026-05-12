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

### HYP-010 · MU-2026-05-11

```
依赖参数: cycle_negative_dim_count
预测：若 2026 H2 任一 hyperscaler (MSFT/AMZN/GOOGL/META) capex guidance 下调 >10%，
      则 MU cycle 判定从"过渡早期"降为"过渡中后期"，建议仓位降至 0-1%
验证窗口：2026-07-01 ~ 2026-12-31
状态：待验证
```

### HYP-011 · MU-2026-05-11

```
依赖参数: normalized_pe_limit, catalyst_count
预测：若 MU Q3 FY2026 财报（预计 6 月）实际毛利率低于 81% guidance >3pp（即 <78%），
      则确认 late momentum 判定，Q3 财报后应立即启动清仓
验证窗口：2026-06-01 ~ 2026-07-15
状态：待验证
```

### HYP-012 · MU-2026-05-11

```
依赖参数: drawdown_ath_pct, momentum_return_10x
预测：若 90 天内 MU 从 ATH $759.50 回撤 >20%（跌破 $608），
      且无 MU 个股特定利好（如大额 HBM4 设计 win 公告），则确认周期均值回归进行中，
      应清仓 MU 并启动 L2/L1 所有高 β 标的仓位审查
验证窗口：2026-05-11 ~ 2026-08-09
状态：待验证
```

### HYP-013 · STX-2026-05-12

```
依赖参数: normalized_pe_limit, catalyst_count
预测：若 HDD 行业平均售价连续两季零增长或转负（从 +46% 涨幅回落至 ≤0%），
      则 STX alpha 从 late momentum 降级为 priced-in beta，建议仓位降至 0-1%
验证窗口：2026-07-01 ~ 2027-01-31
状态：待验证
```

### HYP-014 · STX-2026-05-12

```
依赖参数: capex_ebitda_warning, cycle_negative_dim_count
预测：若 2026 年内任一 major hyperscaler (MSFT/AMZN/GOOGL/META) capex guidance 下调 >10%，
      则 STX cycle 判定从"过渡早期"直接降为"见顶兑现期"，建议清仓
验证窗口：2026-05-12 ~ 2026-12-31
状态：待验证
```

### HYP-015 · STX-2026-05-12

```
依赖参数: drawdown_ath_pct, momentum_return_5x, momentum_return_10x
预测：若 90 天内 STX 从 $784.90 跌破 trailing stop $667（-15%），
      且同期无 HDD 特定利好（如 HAMR 量产提前 / 大额长协公告），
      则确认 late momentum 判定正确，清仓 STX 并启动 L2' 及全存储层仓位审查
验证窗口：2026-05-12 ~ 2026-08-10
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

### HYP-016 · WDC-2026-05-12

```
依赖参数: normalized_pe_limit, catalyst_count
预测：若 HDD 行业平均售价连续两季零增长或转负（从当前高位回落至 ≤0%），
      则 WDC alpha 从 late momentum 降级为 priced-in beta，建议仓位降至 0-1%
验证窗口：2026-07-01 ~ 2027-01-31
状态：待验证
```

### HYP-017 · WDC-2026-05-12

```
依赖参数: capex_ebitda_warning, cycle_negative_dim_count
预测：若 2026 年内任一 major hyperscaler (MSFT/AMZN/GOOGL/META) capex guidance 下调 >10%，
      则 WDC cycle 判定从"过渡早期"直接降为"见顶兑现期"，建议清仓
验证窗口：2026-05-12 ~ 2026-12-31
状态：待验证
```

### HYP-018 · WDC-2026-05-12

```
依赖参数: drawdown_ath_pct, momentum_return_5x, momentum_return_10x
预测：若 90 天内 WDC 从 $516 跌破 trailing stop $438（-15%），
      且同期无 HDD 特定利好（如大额长协公告 / 资本回报计划超预期），
      则确认 late momentum 判定正确，清仓 WDC 并启动 L2' 及全存储层仓位审查
验证窗口：2026-05-12 ~ 2026-08-10
状态：待验证
```

---

### HYP-019 · CEG-2026-05-12

```
依赖参数: drawdown_ath_pct, normalized_pe_limit
预测：若 CEG 进一步回撤至 $250-260（距 ATH -37-40%）且 Forward EV/EBITDA 降至 11x 以下，
      则久期错位 thesis 加仓条件完全触发，底仓从 2-3% 加至 6-8%。
      若回撤过程中基本面恶化（PPA 取消/Crane 重大延迟），则不加仓，维持底仓或减仓。
验证窗口：2026-05-12 ~ 2026-11-12
状态：待验证
```

### HYP-020 · CEG-2026-05-12

```
依赖参数: capex_ebitda_warning, cycle_negative_dim_count
预测：若 2026 年内任一 major hyperscaler (MSFT/AMZN/GOOGL/META) capex guidance 下调 >10%，
      则 L7-L9 长 cycle 标的（CEG/EQIX/DLR/PWR）的久期错位 thesis 进入兑现窗口——
      能源基建跟跌但基本面未变时启动全局加仓。但若下调伴随 PPA 取消或重新谈判，
      则 thesis 失效，CEG cycle 降为"过渡中后期"
验证窗口：2026-05-12 ~ 2026-12-31
状态：待验证
```

### HYP-021 · CEG-2026-05-12

```
依赖参数: consensus_threshold, momentum_return_5x
预测：若 90 天内 CEG 从当前 $299.69 反弹至 $360+（+20%）而 EV/EBITDA 未相应改善
      （即纯粹估值扩张而非 EBITDA 增长驱动），则确认"已重估但未到击球区"判定正确，
      应在 $360+ 减仓至 1-2%。反弹是减仓机会而非追高信号。
验证窗口：2026-05-12 ~ 2026-08-10
状态：待验证
```

---

### HYP-022 · AMZN-2026-05-12

```
依赖参数: consensus_threshold, catalyst_count
预测：若 Trainium 芯片在 2026 H2 公开 benchmarks 中证明推理 TCO 优于同行 GPU 方案 >30%，
      且 AWS 营业利润率在 Q2-Q3 2026 连续两季环比改善 >100bp，
      则 AMZN alpha 判定从 priced-in beta 上调为 alpha退化中/真alpha，
      可将核心持仓上限从 10% 放宽至 12%
验证窗口：2026-07-01 ~ 2026-12-31
状态：待验证
```

### HYP-023 · AMZN-2026-05-12

```
依赖参数: capex_ebitda_warning, cycle_negative_dim_count
预测：若 2026 年内任一 major hyperscaler (MSFT/META/GOOGL) 公开下修 capex guidance >10%，
      则 AMZN cycle 维度 5（产业行为）从混合转为负向，cycle 判定从"过渡早期"降为"过渡中后期"，
      核心持仓停止 DCA 加仓，转为观察持有
验证窗口：2026-05-12 ~ 2026-12-31
状态：待验证
```

### HYP-024 · AMZN-2026-05-12

```
依赖参数: normalized_pe_limit, drawdown_ath_pct
预测：若 90 天内 AMZN 从 $270 回撤 >15%（跌破 $230）而同期 AI 板块（SOXX）未出现 >10% 回撤，
      则确认 AMZN 当前 priced-in beta 判定中的共识溢价正在消退，
      $210-220 DCA 加仓区间仍有效，可执行 3-5% 加仓
验证窗口：2026-05-12 ~ 2026-08-10
状态：待验证
```

---

### HYP-025 · TSM-2026-05-12

```
依赖参数: normalized_pe_limit, catalyst_count
预测：若 N2 良率在 Q2-Q3 2026 达到 >80%（与 N3 同期相当或更好），
      则 TSM 加速期延续至 2027，$340-360 区间为有效 DCA 加仓点。
      若 N2 良率 <60% 且延迟 >6 个月，则加速期判定转过渡早期。
验证窗口：2026-07-01 ~ 2026-10-31
状态：待验证
```

### HYP-026 · TSM-2026-05-12

```
依赖参数: capex_ebitda_warning, cycle_negative_dim_count
预测：若 2026 年内任一 major hyperscaler (MSFT/AMZN/GOOGL/META) 公开下修 capex guidance >10%，
      则 TSM cycle 判定从"加速期（晚期）"降为"过渡早期"，停止 DCA 加仓，转为观察持有。
      若下调伴随 AI 需求预期普遍下修，进一步降为"过渡中后期"
验证窗口：2026-05-12 ~ 2026-12-31
状态：待验证
```

### HYP-027 · TSM-2026-05-12

```
依赖参数: drawdown_ath_pct, ai_purity_floor
预测：若台海发生军事冲突或封锁导致 TSM 供应中断，
      则 TSM 核心持仓属性不成立——进入风险管管理模式，适用框架情况 4（极端事件/地缘冲突），
      TSM 仓位降至 0-2%，以组合层面对冲替代单只持仓。
      若台海局势持续稳定 + TSM 全球产能分散取得实质进展（亚利桑那 N3 量产达到经济规模），
      则地缘风险溢价逐步压缩，估值折价收窄
验证窗口：2026-05-12 ~ 2027-05-12
状态：待验证
```

---

### HYP-028 · AVGO-2026-05-12

```
依赖参数: catalyst_count, consensus_threshold
预测：若 Q2 FY2026 财报（2026-06-03）AI 半导体营收低于 $10.5B（miss guidance $10.7B >2%），
      则 AVGO alpha 判定从 late momentum 降级为 priced-in beta，
      建议仓位降至 0-1%
验证窗口：2026-06-03 ~ 2026-07-15
状态：待验证
```

### HYP-029 · AVGO-2026-05-12

```
依赖参数: capex_ebitda_warning, cycle_negative_dim_count
预测：若 2026 年内任一 major hyperscaler (MSFT/AMZN/GOOGL/META) 公开下修 capex guidance >10%，
      则 AVGO cycle 判定从"过渡早期"降为"过渡中后期"，仓位降至 0-1%。
      若下调伴随定制 ASIC 订单取消或延迟，则进一步降为"见顶兑现期"，建议清仓
验证窗口：2026-05-12 ~ 2026-12-31
状态：待验证
```

### HYP-030 · AVGO-2026-05-12

```
依赖参数: drawdown_ath_pct, momentum_return_5x
预测：若 90 天内 AVGO 从 ATH $437.68 跌破 trailing stop $372（-15%），
      且无 AVGO 个股特定利好（如新 hyperscaler XPU design win / 大额订单公告），
      则确认 late momentum 判定正确，清仓 AVGO 并启动 L1/L4 所有标的仓位审查。
      若跌破 stop 时同步出现 hyperscaler capex 下修 → 全局减仓信号
验证窗口：2026-05-12 ~ 2026-08-10
状态：待验证
```

---

## 统计快照

_（首次复盘后自动生成，此后每次复盘覆盖更新）_
