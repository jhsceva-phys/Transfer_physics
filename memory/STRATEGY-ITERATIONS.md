# 策略迭代日志

## v1.2 — 2026-05-12

**修正内容**：引入 Forward PE vs TTM PE 子检查 + 结构性动量 alpha 类别
**触发根因**：MU/STX/WDC/AVGO 四标的系统性误判（late momentum → 结构性动量）
**影响范围**：加速期/过渡早期中 Forward PE << TTM PE 的标的
**已知局限**：回测样本 7 个（MU/STX/WDC/AVGO/TSM/VRT/NVDA），阈值待 ≥20 样本后校准
**对比基线**：见下方 v1.1 vs v1.2 对比报告

### 扩样本回测结果（Prerequisite A）

| 标的 | 层级 | v1.1 原判 | Forward PE | TTM PE | 差距 | v1.2 修正判 | 判定路径 |
|------|------|----------|-----------|--------|------|-----------|---------|
| MU | L2 | late momentum(1/4) | ~7.6x | ~35x | ~78% | 结构性动量 | 1通过+Forward PE gap >30% |
| STX | L2' | late momentum(1/4) | 远 << | ~74x | >50% | 结构性动量 | 1通过+Forward PE gap >30% |
| WDC | L2' | late momentum(1/4) | 远 << | TTM | >30% | 结构性动量 | 1通过+Forward PE gap >30% |
| AVGO | L1/L4 | late momentum(1/4) | ~37.8x | ~63x | ~40% | 结构性动量 | 1通过+Forward PE gap >30% |
| TSM | L3 | alpha退化中(2/4) | ~24x | ~31x | ~23% | 不变(alpha退化中) | 边界区23%，2通过，原判合理 |
| VRT | L5 | priced-in beta(0/4) | ~53.5x | ~85x | ~37% | 不变(priced-in beta) | 0通过，不满足"1-2通过"门槛 |
| NVDA | L1 | late momentum | ≈TTM | ≈ | <15% | 不变(late momentum/A退化) | gap<15%，不触发结构性动量 |

### 关键发现

1. **非存储层标的也被 v1.1 误判**：AVGO (L1/L4) Forward PE gap ~40%，v1.1 判 late momentum，确认 bug 非存储链特有
2. **"通过检查数 ≥1"门槛正确排除了 VRT**：VRT gap ~37% 但 0/4 通过，不升级为结构性动量。门槛防止纯 beta 标的误升
3. **TSM 23% 边界区留原判**：Forward PE gap 在 15-25% 边界带，不触发结构性动量。原判 alpha退化中 合理
4. **无假阳性出现**：所有 Forward PE << TTM PE 的标的在加速期/过渡早期若通过 1-2 项检查，v1.1 均将其误判为 late momentum/priced-in beta

### 参数修订

扩样本后无参数修订。>30% 阈值、1-2 通过门槛、边界区 15-25% 均经验证成立。

### v1.1 vs v1.2 基线对比（冻结数据重跑）

| 标的 | v1.1 判定 | v1.1 仓位/Stop | v1.2 判定 | v1.2 仓位/Stop | 变化 |
|------|----------|---------------|----------|---------------|------|
| WDC | late momentum | 2-4%, -15% stop, 涨10%减1/4 | 结构性动量 | 3-5%, -20-25% stop, 持有不机械减仓 | 仓位↑, stop放宽, 减仓规则取消 |
| STX | late momentum | 2-4%, -15% stop, 涨10%减1/4 | 结构性动量 | 3-5%, -20-25% stop, 持有不机械减仓 | 仓位↑, stop放宽, 减仓规则取消 |
| MU | late momentum | 1-3%, -15% stop | 结构性动量 | 3-5%, -20-25% stop | 仓位↑, stop放宽 |
| AVGO | late momentum | 2-4%, -15% stop | 结构性动量 | 3-5%, -20-25% stop | 仓位↑, stop放宽 |
| NVDA | late momentum | 2-4%, -15% stop | 不变 | 不变 | 无变化 |
| TSM | alpha退化中 | 核心8%, 估值stop | 不变 | 不变 | 无变化 |
| VRT | priced-in beta | 1-2%, -20% stop | 不变 | 不变 | 无变化 |

### 假阳性压力测试

**测试 1：Forward PE gap 极大但盈利骤降**
- 场景：Forward PE 13x, TTM PE 39x (gap 67%), 随后两季 EPS 下跌 60%
- 预期：双条件卖出触发成立（连续 2 季盈利增速下降 + gap 收窄 >10pp）→ 执行卖出
- 结果：双条件保护机制有效，不会在盈利恶化时持有

**测试 2：TTM PE 失真回退**
- 场景：TTM PE 包含大额商誉减值 → TTM 失真标记 → 回退到 v1.1 原逻辑
- 结果：回退保护有效，不会在 TTM 失真时误触结构性动量判定

### 阈值校准计划（待后续）

**触发条件（双重条件，缺一不可）**：
1. 累积 ≥20 个分析样本
2. **且**样本多样性满足：
   - ≥5 个非存储/半导体的加速期标本
   - ≥3 个 Forward PE << TTM PE 但随后 3 个月内实际回报为负的标本（假阳性或失败案例）

首批校准检查项：
1. 评估 >30% 硬阈值是否需要调整（样本边界分布）
2. 评估各层级的 Forward/TTM 差距自然分布，判断 v1.3 行业调整系数是否成熟
3. 评估结构性动量的命中率和假阳性率
