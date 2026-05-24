# Expected Failure Modes — Gd₂Te₅ VSM Analysis

## Purpose

This document records known sample issues and expected anomalies so that:
1. Real physics is not misinterpreted as code bugs
2. Data that deviates from theoretical expectations is investigated, not rejected
3. Future analysts understand what "normal abnormality" looks like for this sample

---

## Known Sample Issues

### 1. Mixed Phase Composition
- **What**: Gd₂Te₅ batch5 may contain GdTe₃ and/or GdTe₂ as secondary phases
- **Why**: Synthesis conditions may not achieve single-phase purity
- **Impact**: μ_eff, C_mass, and M_sat will deviate from single-phase theoretical values
- **Detection**: C_mass discrepancy, μ_eff deviation > 5%, MH saturation not reaching theoretical M_sat
- **Resolution**: XRD/Raman/EDX for independent phase identification

### 2. Mass Uncertainty (0.3 ± 0.05 mg)
- **What**: Sample mass is near microbalance precision limit
- **Why**: Air buoyancy, electrostatics, residual flux/varnish on sample surface
- **Impact**: Relative error ≥ 17% — exceeds the 13% C_mass difference between GdTe₃ and Gd₂Te₅
- **Detection**: C_mass range from mass uncertainty overlaps multiple phase references
- **Resolution**: Re-weigh with higher-precision balance, or use XRD for phase ID independent of mass
- **Rule**: Never give single-phase identification based on C_mass alone when mass uncertainty covers multiple phases

### 3. No Empty Holder Background
- **What**: No measured empty holder MH curve for diamagnetic correction
- **Why**: Measurement not performed before sample loading
- **Impact**: All χ_HF values include uncorrected holder diamagnetism
- **Detection**: χ_HF values flagged with `(Uncorrected for Holder Diamagnetism)`
- **Resolution**: Measure empty holder MH under identical conditions
- **Rule**: Anisotropy ratios from χ_HF are upper bounds, not absolute values

### 4. Sample Physical Rotation in MH
- **What**: Sample physically rotates during MH measurement (irreversibility > 10%)
- **Why**: Torque on sample at intermediate fields before crystal aligns with field
- **Impact**: First-quadrant data (0 to ~3.25T) reflects unstable crystal orientation
- **Detection**: ΔM between ascending and descending branches > 10% at low fields
- **Resolution**: Use post-rotation stable loop data for feature extraction; coordinate system mutex lock blocks cross-file anisotropy calculation
- **Rule**: Do NOT reject entire file — post-rotation data is physically valid

---

## Expected Anomalies (Not Failures)

### 5. μ_eff Deviation from Theoretical (7.94 μ_B/Gd)
- **Expected**: 30–70% deviation observed (fitted 3.6–5.1 μ_B/Gd)
- **Cause candidates** (in order of likelihood):
  1. Mass error (0.3 mg ± 0.05 mg)
  2. Mixed phase (Gd₂Te₅ + GdTe₃)
  3. FM impurity (Gd metal, Tc~292K)
  4. CW fitting range selection
- **Rule**: Report deviation and all possible causes; do not auto-reject or auto-accept

### 6. R² < 0.95 for CW Fits
- **Expected**: All CW fits showed R² < 0.95
- **Cause candidates**:
  1. Mixed phase → multiple θ_CW contributions
  2. FM impurity → non-linearity in 1/χ at high T
  3. Insufficient background subtraction model
  4. CW model itself insufficient for this material
- **Rule**: Flag as "insufficient quality for quantitative conclusions" but do not discard

### 7. Multi-Field Tc Inconsistency (1000 Oe vs 10000 Oe)
- **Expected**: Tc(1000 Oe) ≈ 6K, Tc(10000 Oe) ≈ 12K, ΔTc ≈ 6K > 2K threshold
- **Cause**: 10000 Oe strong field suppresses AFM fluctuations, shifts crossover temperature
- **Rule**: Report both values with explanation; 10000 Oe Tc is a field-induced crossover, not true T_N

### 8. Outplane Tc Outlier (~30K)
- **Expected**: Outplane MT shows Tc ~30K, inconsistent with inplane values
- **Cause candidates**:
  1. Different crystal orientation → different magnetic response
  2. Possible spin-flop transition visible in outplane geometry
  3. Background subtraction artifact
- **Rule**: Report and investigate; do not average with inplane values

### 9. θ_CW Sign Inconsistency
- **Expected**: Inplane θ_CW < 0 (AFM), outplane θ_CW > 0 (FM-like)
- **Cause**: Single-ion anisotropy → different effective exchange in different directions
- **Rule**: Report as anisotropy evidence, not as fit failure

### 10. C_mass Far from Phase References
- **Expected**: C_mass ~0.003 emu·K/(Oe·g) vs phase database refs 0.015–0.019
- **Cause**: Mass error (factor ~5× off) or completely wrong phase assumption
- **Rule**: Report discrepancy; flag as "mass error likely" — do not force phase assignment

---

## What Is NOT a Failure

| Observation | Why It's Not a Failure |
|-------------|----------------------|
| μ_eff ≠ 7.94 μ_B | Sample may be mixed phase or mass error |
| M_sat ≠ 7.0 μ_B/Gd | Same as above; report ratio |
| R² < 0.95 | CW model may be insufficient for this material |
| Tc varies with field | Expected for AFM in strong fields |
| χ_HF anisotropy | Real physics, but uncorrected for holder |
| Cleaning removes 0.1% | Normal data quality |
| Fisher's Relation skipped at 10000 Oe | Correct protocol (zero-field limit) |

---

## Investigation Decision Tree

```
μ_eff deviates > 5%?
├── Check mass → re-weigh or use XRD
├── Check MH for FM impurity → look for hysteresis at 300K
├── Check CW residuals → systematic curve? wrong range?
└── Report all candidates, do not auto-select

R² < 0.95?
├── Check residuals → systematic or random?
├── Try different T range → does R² improve?
├── Check for Gd impurity (250-300K nonlinearity)
└── Report R² with fit range; flag for manual review

Tc inconsistent across fields?
├── Report both values with field strength
├── Explain: strong field shifts crossover
├── Recommend intermediate field measurements
└── Do NOT average values from different fields

MH irreversibility > 10%?
├── Detect rotation via ascending-descending ΔM
├── Use post-rotation stable data
├── Activate coordinate mutex lock
└── Do NOT reject file
```

---

## Version History

| Date | Version | Changes |
|------|---------|---------|
| 2026-05-24 | v1.0 | Initial document based on first analysis run |
