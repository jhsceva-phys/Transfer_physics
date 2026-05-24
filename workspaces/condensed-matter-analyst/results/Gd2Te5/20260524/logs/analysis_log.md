---
### [2026-05-24T23:31:37] 分析记录 · 模型版本 v1
**数据文件**: 2026_03_16_GD2TE5_INPLANE_1000_03_MT.DAT, 2026_03_16_GD2TE5_INPLANE_10000_03_MT_300K.DAT, 2026_03_16_GDTE5_OUTPLANE_1000_MT_300K.DAT, 2026_03_16_GDTE5_INPLANE_MH.DAT, 2026_03_16_GDTE5_OUTPLANE_MH_V40.DAT
**测量类型**: VSM-MT + VSM-MH
**样品信息**: Gd₂Te₅ batch5, mass=0.3±0.05 mg
**文献库版本**: v1.0

---

**本次假设**:
- CW fit range: 150K to auto-detected T_max (Gd impurity check)
- Background: χ = C/(T-θ) + χ_bg (full CW model, not A/T+B)
- Fisher's Relation: low-field only (≤1000 Oe), with S-G smoothing
- MH background: none (AFM, preserves intrinsic χ_perp)
- Mass uncertainty: ±0.05 mg

---

**清洗审计**:
- 原始数据点数: 33947
- 清洗后数据点数: 33905
- 删除率: 0.1%
- 各标记类型数量: MT_inplane_1000: {'clean': 4636, 'T_jump': 10, 'transient': 2}, MT_inplane_10000: {'clean': 6038, 'T_jump': 12, 'transient': 2}, MT_outplane_1000: {'clean': 7248, 'T_jump': 10, 'transient': 2}, MH_inplane: {'clean': 2681, 'transient': 2}, MH_outplane: {'clean': 13302, 'transient': 2}
- 审计文件: `logs/*_cleaning_audit.csv`

---

**关键冲突标记**:
See QC gates summary above

---

**自洽性校验结果**:
| 参数 | 1000 Oe inplane | 10000 Oe inplane | 1000 Oe outplane | 单位 |
|------|----------------|-----------------|-----------------|------|
| Tc | 6.0 ± 0.4 | 11.9 ± 0.2 | 30.0 ± 0.0 | K |
| θ_CW | -14.03 | -20.85 | 30.01 | K |
| μ_eff(Gd₂Te₅) | 4.84 | 5.14 | 3.58 | μ_B |
| C_mass | 0.00308 | 0.00346 | 0.00168 | emu·K/(Oe·g) |

---

**结论**:
| 参数 | 1000 Oe inplane | 10000 Oe inplane | 1000 Oe outplane | 单位 |
|------|----------------|-----------------|-----------------|------|
| Tc | 6.0 ± 0.4 | 11.9 ± 0.2 | 30.0 ± 0.0 | K |
| θ_CW | -14.03 | -20.85 | 30.01 | K |
| μ_eff(Gd₂Te₅) | 4.84 | 5.14 | 3.58 | μ_B |
| C_mass | 0.00308 | 0.00346 | 0.00168 | emu·K/(Oe·g) |

**已知局限**:
- Sample mass 0.3 mg near VSM sensitivity limit
- No empty holder background measurement (χ_HF uncorrected)
- Possible mixed phase (Gd₂Te₅ + GdTe₃)
- 10000 Oe data: field-induced crossover, not true T_N
- Inverse mass calibration assumes Gd³⁺ saturation (7.0 μ_B/Gd)

---

**引用参数清单**:
- physical_constants.json (CODATA 2018)
- gd3_plus.json (Hund rules)
- phase_database.json
- formula_registry.json (all equations with literature traceability)

---

**待解决问题**:
- Phase composition (need XRD/EDX)
- Holder diamagnetism contribution
- Sample rotation in MH measurement

**下一步实验建议**:
- Measure empty holder MH for background
- XRD for phase identification
- Intermediate field MT (5000 Oe)
