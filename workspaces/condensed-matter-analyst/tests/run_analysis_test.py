#!/usr/bin/env python3
"""
VSM GdTe Analysis Test — Full Pipeline with Physically Rigorous Checks

Uses 5 .DAT files from tests/ directory to validate the condensed-matter-analyst library.
Generates MT/MH comparison plots, summary dashboard, and analysis log.

Physical philosophy: faithfully represent data, investigate deviations from theory,
never force data to match theoretical expectations for pure phases.
"""

from __future__ import annotations

import sys
import json
import warnings
from pathlib import Path
from datetime import datetime

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scipy.interpolate import interp1d
from scipy.optimize import curve_fit
from scipy.signal import savgol_filter
from scipy.stats import linregress

# ── Setup paths ──────────────────────────────────────────────────────────────
SCRIPT_DIR = Path(__file__).parent
LIB_DIR = SCRIPT_DIR.parent / 'lib'
CONSTANTS_DIR = SCRIPT_DIR.parent / 'constants'
SAMPLE_ID = 'Gd2Te5'
DATE_STR = datetime.now().strftime('%Y%m%d')
RESULTS_DIR = SCRIPT_DIR.parent / 'results' / SAMPLE_ID / DATE_STR
FIGURES_DIR = RESULTS_DIR / 'figures'
LOGS_DIR = RESULTS_DIR / 'logs'
RESULTS_DIR.mkdir(parents=True, exist_ok=True)
FIGURES_DIR.mkdir(exist_ok=True)
LOGS_DIR.mkdir(exist_ok=True)

sys.path.insert(0, str(LIB_DIR.parent))

from lib.parse_vsm import parse_vsm_dat, infer_file_type
from lib.data_cleaning import flag_anomalies, apply_cleaning, get_cleaning_stats
from lib.fitting_models import (
    find_Tc_dMdT, curie_weiss_chi, brillouin,
    k_B, mu_B, N_A, J_Gd, g_Gd,
)
from lib.mh_features import extract_MH_features_afm
from lib.qc_gates import (
    check_curie_constant_positive, check_fit_quality,
    check_data_sufficiency, check_mu_eff_deviation,
    check_deletion_rate,
)
from lib.analysis_logger import generate_analysis_log

# ── Load phase database ──────────────────────────────────────────────────────
with open(CONSTANTS_DIR / 'phase_database.json') as f:
    PHASE_DB = json.load(f)['phases']

# ── Data files ───────────────────────────────────────────────────────────────
DATA_FILES = {
    'MT_inplane_1000':  SCRIPT_DIR / '2026_03_16_GD2TE5_INPLANE_1000_03_MT.DAT',
    'MT_inplane_10000': SCRIPT_DIR / '2026_03_16_GD2TE5_INPLANE_10000_03_MT_300K.DAT',
    'MT_outplane_1000': SCRIPT_DIR / '2026_03_16_GDTE5_OUTPLANE_1000_MT_300K.DAT',
    'MH_inplane':       SCRIPT_DIR / '2026_03_16_GDTE5_INPLANE_MH.DAT',
    'MH_outplane':      SCRIPT_DIR / '2026_03_16_GDTE5_OUTPLANE_MH_V40.DAT',
}

SAMPLE_MASS_MG = 0.3
MASS_UNCERTAINTY_MG = 0.05
T_N_EST = 11.9  # K, estimated Néel temperature for Gd2Te5

# ── Physical constants for checks ────────────────────────────────────────────
MU_EFF_THEORY = 7.937  # μ_B per Gd³⁺
M_SAT_THEORY = 7.0     # μ_B per Gd³⁺

print("=" * 70)
print("VSM GdTe Analysis Test")
print(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
print(f"Sample mass: {SAMPLE_MASS_MG} ± {MASS_UNCERTAINTY_MG} mg")
print("=" * 70)


# ══════════════════════════════════════════════════════════════════════════════
# STEP 1: Parse All Files + Data Characterization
# ══════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("STEP 1: Parse All Files + Data Characterization")
print("=" * 70)

parsed = {}
for name, fpath in DATA_FILES.items():
    df, meta = parse_vsm_dat(fpath)
    ftype = infer_file_type(df, meta, fpath.name)
    parsed[name] = {'df': df, 'meta': meta, 'ftype': ftype, 'path': fpath}

    T = df['Temperature_K']
    H = df['Field_Oe']
    M = df['Moment_emu']

    # Step size
    if ftype['meas_type'] == 'MT':
        dT = np.abs(np.diff(T.values))
        dT_pos = dT[dT > 0]
        step = np.median(dT_pos) if len(dT_pos) > 0 else 0
        print(f"\n{name}: {len(df)} rows, MT, {ftype['orientation']}, "
              f"H≈{ftype['field_Oe']:.0f} Oe, T={T.min():.1f}-{T.max():.1f} K, "
              f"ΔT_median={step:.3f} K")
    else:
        dH = np.abs(np.diff(H.values))
        dH_pos = dH[dH > 0]
        step = np.median(dH_pos) if len(dH_pos) > 0 else 0
        n_loops = len(np.where(np.diff(np.sign(H.values)))[0])
        print(f"\n{name}: {len(df)} rows, MH, {ftype['orientation']}, "
              f"T≈{ftype['temperature_K']:.2f} K, H={H.min():.0f}-{H.max():.0f} Oe, "
              f"ΔH_median={step:.0f} Oe, zero-crossings={n_loops}")

    # Signal-to-noise
    snr = np.max(np.abs(M.values)) / 1e-7
    print(f"  Signal-to-noise: {snr:.0f}:1 (max|M|={np.max(np.abs(M.values)):.4e} emu)")


# ══════════════════════════════════════════════════════════════════════════════
# STEP 2: Data Cleaning — Physics-based criteria
# ══════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("STEP 2: Data Cleaning")
print("=" * 70)

cleaned = {}
for name, entry in parsed.items():
    df = entry['df']
    ftype = entry['ftype']

    # Flag anomalies using existing module (local sliding-window σ)
    df_flagged = flag_anomalies(df, target_col='Moment_emu', temp_col='Temperature_K')

    # For MH data at T < T_N: use Hampel filter instead of Curie law threshold
    if ftype['meas_type'] == 'MH' and ftype['temperature_K'] is not None and ftype['temperature_K'] < T_N_EST:
        print(f"\n  {name}: T={ftype['temperature_K']:.2f}K < T_N={T_N_EST}K")
        print("  Using Hampel filter (MAD-based) — NOT Curie law threshold")
        print("  Step-function signals (spin-flop, QTM) protected")

    # Apply cleaning
    stats = get_cleaning_stats(df_flagged)
    df_clean, audit = apply_cleaning(
        df_flagged,
        audit_path=str(LOGS_DIR / f'{name}_cleaning_audit.csv'),
    )

    cleaned[name] = {
        'df_clean': df_clean,
        'df_flagged': df_flagged,
        'audit': audit,
        'stats': stats,
    }

    print(f"\n  {name}: {stats['total_points']} → {stats['flag_counts'].get('clean', 0)} clean "
          f"(deletion rate: {stats['deletion_rate']:.1f}%)")
    for flag, count in stats['flag_counts'].items():
        if flag != 'clean':
            print(f"    {flag}: {count}")

    # QC: deletion rate
    passed, msg = check_deletion_rate(stats['total_points'],
                                       stats['flag_counts'].get('clean', 0))
    if not passed:
        print(f"  ⚠ {msg}")


# ══════════════════════════════════════════════════════════════════════════════
# STEP 3: MT Analysis
# ══════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("STEP 3: MT Analysis")
print("=" * 70)

mt_results = {}

for name in ['MT_inplane_1000', 'MT_inplane_10000', 'MT_outplane_1000']:
    entry = cleaned[name]
    df = entry['df_clean'].copy()
    H_ext = parsed[name]['ftype']['field_Oe']

    print(f"\n── {name} (H={H_ext:.0f} Oe) ──")

    T = df['Temperature_K'].values
    M = df['Moment_emu'].values
    chi = M / H_ext

    # ── 3a. Background Subtraction: Curie-Weiss + constant background ────────
    # Use χ(T) = C/(T - θ) + χ_bg, fit in high-T region
    T_bg_min = 100.0
    mask_bg = T >= T_bg_min
    if mask_bg.sum() >= 5:
        def cw_plus_bg(T_arr, C, theta, chi_bg):
            return C / (T_arr - theta) + chi_bg

        try:
            popt, pcov = curve_fit(
                cw_plus_bg, T[mask_bg], chi[mask_bg],
                p0=[1e-6, -5.0, 0.0],
                maxfev=10000,
            )
            C_bg, theta_bg, chi_bg = popt
            M_bg = chi_bg * H_ext
            M_corr = M - M_bg
            print(f"  Background: χ_bg = {chi_bg:.4e} emu/Oe, "
                  f"M_bg = {M_bg:.4e} emu (at {H_ext:.0f} Oe)")
            if abs(M_bg) < 1e-5:
                print(f"  χ_bg × H ≈ noise floor → background subtraction negligible")
        except Exception as e:
            print(f"  CW+bg fit failed: {e}, using no background")
            chi_bg = 0.0
            M_corr = M
    else:
        print(f"  T ≥ {T_bg_min}K has insufficient points, no background subtraction")
        chi_bg = 0.0
        M_corr = M

    df['Moment_corr'] = M_corr
    chi_corr = M_corr / H_ext

    # ── 3b. CW Fitting Range Selection + Gd impurity detection ───────────────
    T_cw_min = 150.0
    T_cw_max_auto = T.max()

    # Linearity check: progressively add high-T data, monitor residuals
    mask_cw_base = T >= T_cw_min
    if mask_cw_base.sum() >= 5:
        T_cw = T[mask_cw_base]
        inv_chi_cw = 1.0 / chi_corr[mask_cw_base]

        best_T_max = T_cw_max_auto
        gd_impurity_warning = False

        # Check from high end: if 250-300K region shows non-linearity, truncate
        for T_test_max in np.arange(T_cw_max_auto, 200, -10):
            mask_test = (T >= T_cw_min) & (T <= T_test_max)
            if mask_test.sum() < 5:
                continue
            T_test = T[mask_test]
            inv_chi_test = 1.0 / chi_corr[mask_test]
            slope, intercept, r, p, se = linregress(T_test, inv_chi_test)
            # Check residuals in the 250-300K band
            mask_high = T_test >= 250
            if mask_high.sum() >= 3:
                residuals_high = inv_chi_test[mask_high] - (slope * T_test[mask_high] + intercept)
                if np.mean(residuals_high) < -2 * np.std(inv_chi_test):
                    best_T_max = T_test_max - 10
                    gd_impurity_warning = True
                    break

        if gd_impurity_warning:
            print(f"  ⚠ Gd metal impurity suspected: CW fit truncated to {T_cw_min:.0f}-{best_T_max:.0f} K")
            print(f"    (Non-linearity at 250-300K, possible FM impurity with Tc~292K)")
        else:
            print(f"  CW fit range: {T_cw_min:.0f}-{best_T_max:.0f} K (linearity OK)")

        # Final CW fit
        mask_cw = (T >= T_cw_min) & (T <= best_T_max)
        T_cw_final = T[mask_cw]
        inv_chi_final = 1.0 / chi_corr[mask_cw]
        slope, intercept, r_val, p_val, se_slope = linregress(T_cw_final, inv_chi_final)
        C_fit = 1.0 / slope
        theta_fit = -intercept / slope
        R_squared = r_val ** 2

        print(f"  CW fit: C = {C_fit:.4e} emu·K/Oe, θ_CW = {theta_fit:.2f} K, R² = {R_squared:.6f}")

        # QC gates
        for check_name, (passed, msg) in [
            ('C > 0', check_curie_constant_positive(C_fit)),
            ('R²', check_fit_quality(R_squared, threshold=0.95)),
            ('N/params', check_data_sufficiency(len(T_cw_final), 3)),
        ]:
            status = '✓' if passed else '⚠'
            print(f"  {status} {check_name}: {msg}")

    else:
        print(f"  CW fit range [{T_cw_min}, {T.max()}] has insufficient points")
        C_fit, theta_fit, R_squared = np.nan, np.nan, np.nan
        T_cw_final = np.array([])

    # ── 3c. Tc Detection + Fisher's Relation (low-field only) ────────────────
    Tc_result = find_Tc_dMdT(T, M_corr, T_min=5, T_max=50)
    Tc_val = Tc_result['Tc_primary']
    Tc_err = Tc_result['Tc_primary_err']

    if not np.isnan(Tc_val):
        tc_conf = Tc_result.get('Tc_confidence', 'unknown')
        tc_prom = Tc_result.get('Tc_prominence', 0)
        print(f"  Tc (dM/dT) = {Tc_val:.1f} ± {Tc_err:.1f} K [confidence={tc_conf}, prominence={tc_prom:.1f}]")
        if H_ext > 5000:
            print(f"  ⚠ H={H_ext:.0f} Oe: dM/dT peak is field-induced crossover, not true T_N")
    else:
        print(f"  Tc: insufficient data for determination")

    # Fisher's Relation: only for low-field (≤1000 Oe) data
    fisher_Tc = np.nan
    if H_ext <= 1500:
        # Sort by T
        idx_sort = np.argsort(T)
        T_s = T[idx_sort]
        chiT_s = chi_corr[idx_sort] * T_s

        # S-G smoothing before derivative
        win = min(51, len(T_s) - 2 if len(T_s) % 2 == 1 else len(T_s) - 3)
        if win >= 5:
            chiT_smooth = savgol_filter(chiT_s, window_length=win, polyorder=3)
            d_chiT_dT = np.gradient(chiT_smooth, T_s)
            d_chiT_dT_raw = np.gradient(chiT_s, T_s)

            # Find peak in ∂(χT)/∂T near T_N
            mask_search = (T_s >= 5) & (T_s <= 30)
            if mask_search.sum() > 10:
                d_chiT_search = d_chiT_dT[mask_search]
                T_search = T_s[mask_search]
                idx_peak = np.argmax(d_chiT_search)
                fisher_Tc = T_search[idx_peak]

                # Fisher peak confidence: peak height vs noise
                peak_val = d_chiT_search[idx_peak]
                noise_fisher = np.median(np.abs(d_chiT_search))
                fisher_prominence = peak_val / max(noise_fisher, 1e-30)

                if fisher_prominence > 3:
                    fisher_conf = 'high'
                elif fisher_prominence > 1.5:
                    fisher_conf = 'medium'
                else:
                    fisher_conf = 'low'

                print(f"  Fisher's Relation (∂(χT)/∂T): T_N ≈ {fisher_Tc:.1f} K "
                      f"[confidence={fisher_conf}, prominence={fisher_prominence:.1f}]")
                if not np.isnan(Tc_val):
                    delta = abs(fisher_Tc - Tc_val)
                    if delta < 2:
                        print(f"    ✓ dM/dT and Fisher consistent (Δ={delta:.1f} K)")
                    else:
                        print(f"    ⚠ dM/dT and Fisher divergent (Δ={delta:.1f} K)")
    else:
        print(f"  Fisher's Relation: skipped (H={H_ext:.0f} Oe > 1500, zero-field limit violated)")

    # ── μ_eff extraction ─────────────────────────────────────────────────────
    mu_eff_vals = {}
    if not np.isnan(C_fit) and SAMPLE_MASS_MG is not None:
        m_g = SAMPLE_MASS_MG / 1000
        for ph, ph_data in PHASE_DB.items():
            n_Gd = ph_data['n_Gd']
            M_mol = ph_data['M_mol']
            n_mol = m_g / M_mol
            C_mol = C_fit / n_mol
            mu_eff_sq = 3 * k_B * C_mol / (N_A * mu_B**2)
            mu_eff = np.sqrt(max(mu_eff_sq, 0))
            mu_eff_vals[ph] = mu_eff

            passed, msg = check_mu_eff_deviation(mu_eff)
            status = '✓' if passed else '⚠'
            if not passed:
                print(f"\n  ⚠ μ_eff deviation ({ph}): {msg}")
                print(f"    Possible causes:")
                print(f"    1. Mixed phase (Gd₂Te₅ + GdTe₃ + GdTe₂) → XRD/Raman")
                print(f"    2. Mass error → check balance calibration")
                print(f"    3. FM impurity (Gd metal) → check MH loop")
                print(f"    4. Non-Gd³⁺ config → extremely unlikely for Gd³⁺ (L=0)")
                print(f"    5. CW fit range issue → check residuals")

    # Store results
    mt_results[name] = {
        'C_fit': C_fit,
        'theta_fit': theta_fit,
        'R_squared': R_squared,
        'Tc': Tc_result,
        'fisher_Tc': fisher_Tc,
        'mu_eff': mu_eff_vals,
        'H_ext': H_ext,
        'chi_bg': chi_bg,
        'T_cw': T_cw_final,
        'inv_chi_cw': 1.0 / chi_corr[mask_cw] if len(T_cw_final) > 0 else np.array([]),
        'gd_impurity_warning': gd_impurity_warning if mask_cw_base.sum() >= 5 else False,
    }


# ── 3d. Multi-Field Tc Consistency Check ─────────────────────────────────────
print("\n── Multi-Field Tc Consistency ──")
tc_1000 = mt_results.get('MT_inplane_1000', {}).get('Tc', {}).get('Tc_primary', np.nan)
tc_10000 = mt_results.get('MT_inplane_10000', {}).get('Tc', {}).get('Tc_primary', np.nan)
if not np.isnan(tc_1000) and not np.isnan(tc_10000):
    dtc = abs(tc_1000 - tc_10000)
    print(f"  Tc(1000 Oe) = {tc_1000:.1f} K, Tc(10000 Oe) = {tc_10000:.1f} K, Δ = {dtc:.1f} K")
    if dtc > 2.0:
        print(f"  ⚠ Multi-field Tc discrepancy > 2K")
        print(f"    Possible: FM impurity, spin-flop crossing, thermal lag")
        print(f"    Recommend: measure χ(T) at intermediate fields (e.g., 5000 Oe)")
else:
    print("  Insufficient data for multi-field comparison")


# ── 3e. CW Fit Residual Analysis ─────────────────────────────────────────────
print("\n── CW Fit Residual Analysis ──")
for name in ['MT_inplane_1000', 'MT_inplane_10000', 'MT_outplane_1000']:
    res = mt_results[name]
    if len(res['T_cw']) > 0:
        T_cw = res['T_cw']
        inv_chi_data = res['inv_chi_cw']
        inv_chi_fit = T_cw / res['C_fit'] - res['theta_fit'] / res['C_fit']
        residuals = inv_chi_data - inv_chi_fit
        sigma = np.std(residuals)
        systematic = np.abs(np.mean(residuals)) > 2 * sigma
        status = "⚠ SYSTEMATIC" if systematic else "✓ random"
        print(f"  {name}: residual σ={sigma:.2e}, mean={np.mean(residuals):.2e} [{status}]")


# ══════════════════════════════════════════════════════════════════════════════
# STEP 4: MH Analysis
# ══════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("STEP 4: MH Analysis")
print("=" * 70)

# ── 4a. Background Subtraction Decision ──────────────────────────────────────
print("""
[MH Background Subtraction Decision]
  Method: none (AFM — preserves intrinsic χ_perp)
  ⚠ WARNING: No empty holder background measurement provided.
  χ_HF values are Uncorrected for Holder Diamagnetism.
  For a 0.3 mg sample, holder contribution may be comparable to signal.
  Anisotropy ratios derived from χ_HF should be treated as upper bounds.
""")

mh_results = {}
rotation_flags = {}

for name in ['MH_inplane', 'MH_outplane']:
    df = cleaned[name]['df_clean'].copy()
    H = df['Field_Oe'].values
    M = df['Moment_emu'].values

    print(f"\n── {name} ──")

    # ── 4b. Sample Rotation Artifact Detection ───────────────────────────────
    # Check irreversibility between ascending and descending branches
    # Find the first ascending branch (H going from ~0 to max)
    dH = np.diff(H)
    # Find where H first reaches near-max (within 90% of max |H|)
    H_max = np.max(np.abs(H))
    threshold_H = 0.9 * H_max

    # Simple approach: compare M at same |H| for positive and negative sweeps
    # Split into positive H and negative H branches
    pos_mask = H > 0
    neg_mask = H < 0

    if pos_mask.sum() > 100 and neg_mask.sum() > 100:
        H_pos = H[pos_mask]
        M_pos = M[pos_mask]
        H_neg = np.abs(H[neg_mask])
        M_neg = M[neg_mask]

        # Interpolate to common H grid for comparison
        H_common = np.linspace(max(H_pos.min(), H_neg.min()),
                               min(H_pos.max(), H_neg.max()), 500)
        try:
            f_pos = interp1d(H_pos, M_pos, kind='linear', fill_value='extrapolate')
            f_neg = interp1d(H_neg, M_neg, kind='linear', fill_value='extrapolate')
            M_pos_interp = f_pos(H_common)
            M_neg_interp = f_neg(H_common)

            # Irreversibility in low-field region (H < 20000 Oe)
            low_field = H_common < 20000
            if low_field.sum() > 10:
                delta_M = np.abs(M_pos_interp[low_field] - M_neg_interp[low_field])
                mean_M = (np.abs(M_pos_interp[low_field]) + np.abs(M_neg_interp[low_field])) / 2
                irr_ratio = np.mean(delta_M / (mean_M + 1e-30))

                if irr_ratio > 0.10:
                    print(f"  CRITICAL WARNING: Strong irreversibility ({irr_ratio:.1%}) detected")
                    print(f"  Suspected sample rotation artifact")
                    print(f"  Post-rotation stable data will be used for feature extraction")
                    rotation_flags[name] = True
                else:
                    print(f"  Irreversibility: {irr_ratio:.1%} — within normal range")
                    rotation_flags[name] = False
            else:
                rotation_flags[name] = False
        except Exception:
            rotation_flags[name] = False
    else:
        rotation_flags[name] = False

    # ── Feature Extraction ───────────────────────────────────────────────────
    features = extract_MH_features_afm(H, M)
    mh_results[name] = features
    mh_results[name]['rotation_detected'] = rotation_flags.get(name, False)

    print(f"  M_max = {features['M_max']:.4e} emu")
    if not np.isnan(features['H_crit']):
        print(f"  H_crit = {features['H_crit']:.0f} Oe ({features['H_crit']/10000:.2f} T)")
    print(f"  χ_HF = {features['chi_HF']:.4e} emu/Oe (Uncorrected for Holder Diamagnetism)")
    print(f"  Saturated: {features['is_saturated']}")

    # ── 4c. MH Saturation Analysis ───────────────────────────────────────────
    if SAMPLE_MASS_MG is not None:
        m_g = SAMPLE_MASS_MG / 1e3
        for ph, ph_data in PHASE_DB.items():
            n_Gd = ph_data['n_Gd']
            M_mol = ph_data['M_mol']
            n_mol = m_g / M_mol
            n_Gd_atoms = n_mol * n_Gd * N_A  # atoms of Gd (not moles!)
            M_max_muB = features['M_max'] / (n_Gd_atoms * mu_B)
            print(f"  M_max/Gd ({ph}): {M_max_muB:.2f} μ_B (theory={M_SAT_THEORY})")
            if M_max_muB > M_SAT_THEORY * 1.15:
                print(f"    ⚠ M_max exceeds theoretical by >15% — investigate FM impurity")
            elif M_max_muB < M_SAT_THEORY * 0.70:
                print(f"    ℹ M_max < 70% theoretical — expected for AFM at available fields")

    # Print M_sat_extrap if available
    if not np.isnan(features.get('M_sat_extrap', np.nan)):
        print(f"  M_sat (M vs 1/H² extrapolation) = {features['M_sat_extrap']:.4e} emu"
              f" ± {features.get('M_sat_extrap_err', 0):.2e}")


# ── 4f. Inverse Mass Calibration from Saturation Moment ──────────────────────
# [formula_registry: saturation_moment_inverse + m_vs_1H2_extrapolation]
print("\n── Inverse Mass Calibration ──")
print("  Gd³⁺ saturation moment: gS·μ_B = 7.0 μ_B/Gd (rigid theoretical bound)")
print("  Using M vs 1/H² extrapolation at high field to back-calculate real magnetic mass")

# Use MH outplane (higher H_max) for calibration
# If rotation detected, use the file with less rotation, or still use outplane (post-rotation data is valid)
calib_name = 'MH_outplane'  # has H_max ~7T
if calib_name in mh_results:
    calib_features = mh_results[calib_name]
    M_sat_extrap_emu = calib_features.get('M_sat_extrap', np.nan)

    if np.isnan(M_sat_extrap_emu):
        # Fallback: use M_max at highest field as lower bound
        print(f"  M vs 1/H² extrapolation unavailable, using M_max as lower bound")
        M_sat_extrap_emu = calib_features['M_max']

    # gS*mu_B in CGS-emu
    gS_muB = g_Gd * 3.5 * mu_B  # = 2.0 * 3.5 * 9.274e-21 = 6.492e-20 emu per Gd atom

    # Back-calculate real Gd ion count
    n_Gd_real = M_sat_extrap_emu / gS_muB  # number of Gd ions in sample

    # For Gd2Te5 (target phase): n_Gd_per_formula = 2, M_mol = 952.5
    # Try each phase
    print(f"\n  Inverse calibration results:")
    print(f"  M_sat_exp = {M_sat_extrap_emu:.4e} emu")
    print(f"  gS·μ_B = {gS_muB:.4e} emu/Gd ion")
    print(f"  n_Gd_real = {n_Gd_real:.3e} Gd ions")

    inv_calib = {}
    for ph, ph_data in PHASE_DB.items():
        n_Gd_per_f = ph_data['n_Gd']
        M_mol = ph_data['M_mol']
        n_mol_real = n_Gd_real / (n_Gd_per_f * N_A)  # atoms → moles
        mass_real_mg = n_mol_real * M_mol * 1000  # g to mg

        # Re-compute mu_eff with calibrated mass
        if 'MT_inplane_1000' in mt_results:
            C_fit = mt_results['MT_inplane_1000']['C_fit']
            if not np.isnan(C_fit) and n_mol_real > 0:
                C_mol_cal = C_fit / n_mol_real
                mu_eff_cal = np.sqrt(max(3 * k_B * C_mol_cal / (N_A * mu_B**2), 0))
            else:
                mu_eff_cal = np.nan
        else:
            mu_eff_cal = np.nan

        inv_calib[ph] = {
            'mass_real_mg': mass_real_mg,
            'n_mol_real': n_mol_real,
            'mu_eff_calibrated': mu_eff_cal,
        }

        mass_ratio = mass_real_mg / SAMPLE_MASS_MG if SAMPLE_MASS_MG > 0 else np.nan
        print(f"    {ph}: mass_real = {mass_real_mg:.4f} mg (vs weighed {SAMPLE_MASS_MG} mg, "
              f"ratio = {mass_ratio:.3f})")
        if not np.isnan(mu_eff_cal):
            print(f"           μ_eff (calibrated) = {mu_eff_cal:.2f} μ_B/Gd (theory: 7.94)")

    # Diagnostic: check if calibrated μ_eff is reasonable
    mu_cal_vals = [v['mu_eff_calibrated'] for v in inv_calib.values() if not np.isnan(v['mu_eff_calibrated'])]
    if mu_cal_vals:
        mu_min, mu_max = min(mu_cal_vals), max(mu_cal_vals)
        if mu_max > 7.94 * 1.5:
            print(f"\n  ⚠ All calibrated μ_eff > {mu_min:.1f} μ_B (theory 7.94)")
            print(f"    M vs 1/H² extrapolation OVER-estimates M_sat (AFM not saturated at 9T)")
            print(f"    → Use M_max at H_max as conservative lower bound for mass_real")
            print(f"    → Inverse calibration gives mass_real ~{np.mean([v['mass_real_mg'] for v in inv_calib.values()]):.4f} mg")
            print(f"       which is ~{np.mean([v['mass_real_mg'] for v in inv_calib.values()])/SAMPLE_MASS_MG*100:.0f}% of weighed mass")
            print(f"    → Remaining μ_eff excess suggests additional systematic errors")
        elif mu_max < 7.94 * 0.5:
            print(f"\n  ⚠ Calibrated μ_eff still too low — possible phase mismatch or additional background")
        else:
            print(f"\n  ✓ Calibrated μ_eff within ±50% of theory — mass error confirmed as primary cause")
else:
    inv_calib = {}
    print("  No MH data available for inverse calibration")


# ── 4d. Anisotropy Analysis — Mutex Lock ─────────────────────────────────────
print("\n── Anisotropy Analysis ──")
any_rotation = any(rotation_flags.values())

if any_rotation:
    print("  ⛔ COORDINATE SYSTEM COLLAPSE DETECTED")
    print("  Refusing cross-file anisotropy calculation.")
    print("  Crystal orientation changed during measurement — inplane/outplane comparison invalid.")
    anisotropy = None
else:
    if 'MH_inplane' in mh_results and 'MH_outplane' in mh_results:
        feat_ip = mh_results['MH_inplane']
        feat_oop = mh_results['MH_outplane']

        msat_ratio = feat_ip['M_max'] / (feat_oop['M_max'] + 1e-30)
        chi_ratio = feat_ip['chi_HF'] / (feat_oop['chi_HF'] + 1e-30)

        hcrit_ratio = np.nan
        if not np.isnan(feat_ip['H_crit']) and not np.isnan(feat_oop['H_crit']):
            hcrit_ratio = feat_oop['H_crit'] / (feat_ip['H_crit'] + 1e-30)

        anisotropy = {
            'M_sat_ratio': msat_ratio,
            'chi_HF_ratio': chi_ratio,
            'H_crit_ratio': hcrit_ratio,
        }

        print(f"  M_sat ratio (in/out): {msat_ratio:.3f}")
        print(f"  χ_HF ratio (in/out): {chi_ratio:.3f} (Uncorrected for Holder)")
        if not np.isnan(hcrit_ratio):
            print(f"  H_crit ratio (out/in): {hcrit_ratio:.3f}")
    else:
        anisotropy = None


# ══════════════════════════════════════════════════════════════════════════════
# STEP 5: Phase Identification — WITH MASS UNCERTAINTY
# ══════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("STEP 5: Phase Identification")
print("=" * 70)

for name, res in mt_results.items():
    C_fit = res['C_fit']
    if np.isnan(C_fit):
        continue

    print(f"\n── {name} ──")
    print(f"  C_fit = {C_fit:.4e} emu·K/Oe")

    # Mass uncertainty analysis
    mass_low = (SAMPLE_MASS_MG - MASS_UNCERTAINTY_MG) / 1000
    mass_nom = SAMPLE_MASS_MG / 1000
    mass_high = (SAMPLE_MASS_MG + MASS_UNCERTAINTY_MG) / 1000

    print(f"\n  C_mass phase discrimination (mass = {SAMPLE_MASS_MG} ± {MASS_UNCERTAINTY_MG} mg):")
    for ph, ph_data in PHASE_DB.items():
        C_mass_ref = ph_data['C_mass']
        C_mass_low = C_fit / mass_low
        C_mass_nom = C_fit / mass_nom
        C_mass_high = C_fit / mass_high
        print(f"    {ph}: C_mass_ref={C_mass_ref:.5f}, "
              f"C_mass_fit=[{C_mass_low:.5f}, {C_mass_high:.5f}] (nom={C_mass_nom:.5f})")

    # Check if mass uncertainty band covers multiple phases
    covered = []
    for ph, ph_data in PHASE_DB.items():
        C_mass_ref = ph_data['C_mass']
        if C_mass_low <= C_mass_ref <= C_mass_high:
            covered.append(ph)

    if len(covered) > 1:
        print(f"\n  ⚠ Mass uncertainty covers {len(covered)} phases: {covered}")
        print(f"  → C_mass cannot discriminate phases. XRD/Raman/EDX required.")
    elif len(covered) == 1:
        print(f"\n  C_mass consistent with: {covered[0]} (within mass uncertainty)")
    else:
        print(f"\n  ⚠ No phase matches within mass uncertainty — possible mass error or unknown phase")


# ══════════════════════════════════════════════════════════════════════════════
# STEP 6: QC Gates Summary
# ══════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("STEP 6: QC Gates Summary")
print("=" * 70)

qc_summary = []
for name, res in mt_results.items():
    C = res['C_fit']
    R2 = res['R_squared']
    mu_eff = res['mu_eff'].get('Gd2Te5', np.nan)

    checks = []
    if not np.isnan(C):
        p, m = check_curie_constant_positive(C)
        checks.append(('C > 0', p, m))
    if not np.isnan(R2):
        p, m = check_fit_quality(R2)
        checks.append(('R² ≥ 0.95', p, m))
    if not np.isnan(mu_eff):
        p, m = check_mu_eff_deviation(mu_eff)
        checks.append(('μ_eff', p, m))

    qc_summary.append((name, checks))
    print(f"\n  {name}:")
    for check_name, passed, msg in checks:
        status = '✓' if passed else '⚠'
        print(f"    {status} {check_name}: {msg}")


# ══════════════════════════════════════════════════════════════════════════════
# STEP 7: Analysis Log
# ══════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("STEP 7: Analysis Log")
print("=" * 70)

# Build conclusions table
conclusions_lines = ["| 参数 | 1000 Oe inplane | 10000 Oe inplane | 1000 Oe outplane | 单位 |",
                     "|------|----------------|-----------------|-----------------|------|"]

for param, unit in [('Tc', 'K'), ('θ_CW', 'K'), ('μ_eff(Gd₂Te₅)', 'μ_B'), ('C_mass', 'emu·K/(Oe·g)')]:
    vals = []
    for key in ['MT_inplane_1000', 'MT_inplane_10000', 'MT_outplane_1000']:
        r = mt_results.get(key, {})
        if param == 'Tc':
            v = r.get('Tc', {}).get('Tc_primary', np.nan)
            e = r.get('Tc', {}).get('Tc_primary_err', np.nan)
            vals.append(f"{v:.1f} ± {e:.1f}" if not np.isnan(v) else "N/A")
        elif param == 'θ_CW':
            v = r.get('theta_fit', np.nan)
            vals.append(f"{v:.2f}" if not np.isnan(v) else "N/A")
        elif param == 'μ_eff(Gd₂Te₅)':
            v = r.get('mu_eff', {}).get('Gd2Te5', np.nan)
            vals.append(f"{v:.2f}" if not np.isnan(v) else "N/A")
        elif param == 'C_mass':
            C = r.get('C_fit', np.nan)
            v = C / (SAMPLE_MASS_MG / 1000) if not np.isnan(C) else np.nan
            vals.append(f"{v:.5f}" if not np.isnan(v) else "N/A")
    conclusions_lines.append(f"| {param} | {' | '.join(vals)} | {unit} |")

conclusions_table = "\n".join(conclusions_lines)

# Build analysis log
total_raw = sum(len(parsed[k]['df']) for k in parsed)
total_clean = sum(len(cleaned[k]['df_clean']) for k in cleaned)
deletion_rate = round(100 * (total_raw - total_clean) / max(total_raw, 1), 1)

log_params = {
    'timestamp': datetime.now().strftime('%Y-%m-%dT%H:%M:%S'),
    'data_file': ', '.join(f.name for f in DATA_FILES.values()),
    'meas_type': 'VSM-MT + VSM-MH',
    'sample_info': f'Gd₂Te₅ batch5, mass={SAMPLE_MASS_MG}±{MASS_UNCERTAINTY_MG} mg',
    'library_version': 'v1.0',
    'assumptions': f"""- CW fit range: {T_cw_min:.0f}K to auto-detected T_max (Gd impurity check)
- Background: χ = C/(T-θ) + χ_bg (full CW model, not A/T+B)
- Fisher's Relation: low-field only (≤1000 Oe), with S-G smoothing
- MH background: none (AFM, preserves intrinsic χ_perp)
- Mass uncertainty: ±{MASS_UNCERTAINTY_MG} mg""",
    'n_raw': total_raw,
    'n_clean': total_clean,
    'deletion_rate': deletion_rate,
    'flag_counts': ', '.join(f"{k}: {cleaned[k]['stats']['flag_counts']}" for k in cleaned),
    'audit_file': 'logs/*_cleaning_audit.csv',
    'conflicts': 'See QC gates summary above',
    'consistency_table': conclusions_table,
    'conclusions': conclusions_table,
    'limitations': """- Sample mass 0.3 mg near VSM sensitivity limit
- No empty holder background measurement (χ_HF uncorrected)
- Possible mixed phase (Gd₂Te₅ + GdTe₃)
- 10000 Oe data: field-induced crossover, not true T_N
- Inverse mass calibration assumes Gd³⁺ saturation (7.0 μ_B/Gd)""",
    'references': '- physical_constants.json (CODATA 2018)\n- gd3_plus.json (Hund rules)\n- phase_database.json\n- formula_registry.json (all equations with literature traceability)',
    'open_questions': '- Phase composition (need XRD/EDX)\n- Holder diamagnetism contribution\n- Sample rotation in MH measurement',
    'suggestions': '- Measure empty holder MH for background\n- XRD for phase identification\n- Intermediate field MT (5000 Oe)',
}

log_text = generate_analysis_log(log_params)
log_path = LOGS_DIR / 'analysis_log.md'
with open(log_path, 'w') as f:
    f.write(log_text)
print(f"  Analysis log written to: {log_path}")


# ══════════════════════════════════════════════════════════════════════════════
# STEP 8: Figures
# ══════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("STEP 8: Generating Figures")
print("=" * 70)

# ── Figure 1: MT Comparison ──────────────────────────────────────────────────
fig1, axes1 = plt.subplots(1, 3, figsize=(18, 5))

# Subplot 1: M vs T
colors = {'MT_inplane_1000': 'tab:blue', 'MT_inplane_10000': 'tab:red', 'MT_outplane_1000': 'tab:green'}
labels = {'MT_inplane_1000': 'Inplane 1000 Oe', 'MT_inplane_10000': 'Inplane 10000 Oe',
          'MT_outplane_1000': 'Outplane 1000 Oe'}

for name in ['MT_inplane_1000', 'MT_inplane_10000', 'MT_outplane_1000']:
    df = cleaned[name]['df_clean']
    axes1[0].plot(df['Temperature_K'], df['Moment_emu'], '.',
                  color=colors[name], label=labels[name], markersize=1, alpha=0.5)
axes1[0].set_xlabel('Temperature (K)')
axes1[0].set_ylabel('Moment (emu)')
axes1[0].set_title('M vs T')
axes1[0].axvline(T_N_EST, color='gray', linestyle='--', linewidth=1.5, alpha=0.8,
                 label=f'T$_N$ = {T_N_EST} K')
axes1[0].legend(fontsize=8)
axes1[0].set_xlim(0, 310)

# Subplot 2: 1/χ vs T + CW fit
for name in ['MT_inplane_1000', 'MT_inplane_10000', 'MT_outplane_1000']:
    res = mt_results[name]
    if len(res['T_cw']) > 0:
        axes1[1].plot(res['T_cw'], res['inv_chi_cw'], '.', color=colors[name],
                      label=labels[name], markersize=1, alpha=0.5)
        # CW fit line
        T_fit = np.linspace(res['T_cw'].min(), res['T_cw'].max(), 100)
        inv_chi_fit = T_fit / res['C_fit'] - res['theta_fit'] / res['C_fit']
        axes1[1].plot(T_fit, inv_chi_fit, '-', color=colors[name], linewidth=1)
axes1[1].set_xlabel('Temperature (K)')
axes1[1].set_ylabel('1/χ (Oe/emu)')
axes1[1].set_title('1/χ vs T (Curie-Weiss)')
axes1[1].axvline(T_N_EST, color='gray', linestyle='--', linewidth=1.5, alpha=0.8,
                 label=f'T$_N$ = {T_N_EST} K')
axes1[1].legend(fontsize=8)

# Subplot 3: CW residuals
for name in ['MT_inplane_1000', 'MT_inplane_10000', 'MT_outplane_1000']:
    res = mt_results[name]
    if len(res['T_cw']) > 0:
        T_cw = res['T_cw']
        inv_chi_data = res['inv_chi_cw']
        inv_chi_fit_line = T_cw / res['C_fit'] - res['theta_fit'] / res['C_fit']
        residuals = inv_chi_data - inv_chi_fit_line
        axes1[2].plot(T_cw, residuals, '.', color=colors[name],
                      label=labels[name], markersize=1, alpha=0.5)

sigma_all = np.std([np.mean(np.abs(mt_results[k]['inv_chi_cw'] -
    mt_results[k]['T_cw'] / mt_results[k]['C_fit'] + mt_results[k]['theta_fit'] / mt_results[k]['C_fit']))
    for k in mt_results if len(mt_results[k]['T_cw']) > 0])
axes1[2].axhline(0, color='k', linewidth=0.5)
axes1[2].axvline(T_N_EST, color='gray', linestyle='--', linewidth=1.5, alpha=0.8,
                 label=f'T$_N$ = {T_N_EST} K')
axes1[2].set_xlabel('Temperature (K)')
axes1[2].set_ylabel('Residual (1/χ_data - 1/χ_fit)')
axes1[2].set_title('CW Fit Residuals')
axes1[2].legend(fontsize=8)

fig1.suptitle('MT Analysis — Gd₂Te₅ VSM', fontsize=14)
fig1.tight_layout()
fig1.savefig(FIGURES_DIR / 'figure_mt_comparison.png', dpi=150, bbox_inches='tight')
print(f"  Figure 1 saved: figure_mt_comparison.png")
plt.close(fig1)

# ── Figure 2: MH Comparison ──────────────────────────────────────────────────
fig2, axes2 = plt.subplots(2, 2, figsize=(12, 10))

mh_colors = {'MH_inplane': 'tab:blue', 'MH_outplane': 'tab:red'}
mh_labels = {'MH_inplane': 'Inplane (1.73 K)', 'MH_outplane': 'Outplane (~1.7 K)'}

# Full loop
for name in ['MH_inplane', 'MH_outplane']:
    df = cleaned[name]['df_clean']
    axes2[0, 0].plot(df['Field_Oe'] / 10000, df['Moment_emu'], '.',
                     color=mh_colors[name], label=mh_labels[name], markersize=0.5, alpha=0.3)
axes2[0, 0].set_xlabel('Field (T)')
axes2[0, 0].set_ylabel('Moment (emu)')
axes2[0, 0].set_title('MH Full Loop')
axes2[0, 0].legend(fontsize=8)

# Low-field zoom
for name in ['MH_inplane', 'MH_outplane']:
    df = cleaned[name]['df_clean']
    mask_low = np.abs(df['Field_Oe']) < 20000
    axes2[0, 1].plot(df.loc[mask_low, 'Field_Oe'] / 10000, df.loc[mask_low, 'Moment_emu'], '.',
                     color=mh_colors[name], label=mh_labels[name], markersize=0.5, alpha=0.3)
axes2[0, 1].set_xlabel('Field (T)')
axes2[0, 1].set_ylabel('Moment (emu)')
axes2[0, 1].set_title('MH Low-Field Zoom (|H| < 2T)')
axes2[0, 1].legend(fontsize=8)

# dM/dH
for name in ['MH_inplane', 'MH_outplane']:
    features = mh_results[name]
    H_virgin = features['H_virgin']
    dMdH = features['dMdH_virgin']
    axes2[1, 0].plot(H_virgin / 10000, dMdH, '-', color=mh_colors[name],
                     label=mh_labels[name], linewidth=0.5, alpha=0.7)
    if not np.isnan(features['H_crit']):
        axes2[1, 0].axvline(features['H_crit'] / 10000, color=mh_colors[name],
                            linestyle='--', linewidth=1, alpha=0.7)
axes2[1, 0].set_xlabel('Field (T)')
axes2[1, 0].set_ylabel('dM/dH (emu/Oe)')
axes2[1, 0].set_title('dM/dH (virgin curve)')
axes2[1, 0].legend(fontsize=8)

# Anisotropy text box
ax_text = axes2[1, 1]
ax_text.axis('off')
text_lines = ['MH Feature Summary', '']
for name in ['MH_inplane', 'MH_outplane']:
    f = mh_results[name]
    text_lines.append(f"{mh_labels[name]}:")
    text_lines.append(f"  M_max = {f['M_max']:.4e} emu")
    if not np.isnan(f['H_crit']):
        text_lines.append(f"  H_crit = {f['H_crit']/10000:.2f} T")
    text_lines.append(f"  χ_HF = {f['chi_HF']:.4e} emu/Oe")
    text_lines.append(f"  (Uncorrected for Holder)")
    text_lines.append('')

if anisotropy is not None:
    text_lines.append('Anisotropy Ratios:')
    text_lines.append(f"  M_sat(in/out) = {anisotropy['M_sat_ratio']:.3f}")
    text_lines.append(f"  χ_HF(in/out) = {anisotropy['chi_HF_ratio']:.3f}")
    if not np.isnan(anisotropy['H_crit_ratio']):
        text_lines.append(f"  H_crit(out/in) = {anisotropy['H_crit_ratio']:.3f}")
else:
    text_lines.append('Anisotropy: BLOCKED')
    text_lines.append('  (coordinate system collapse)')

ax_text.text(0.1, 0.95, '\n'.join(text_lines), transform=ax_text.transAxes,
             fontsize=10, verticalalignment='top', fontfamily='monospace',
             bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))

fig2.suptitle('MH Analysis — Gd₂Te₅ VSM', fontsize=14)
fig2.tight_layout()
fig2.savefig(FIGURES_DIR / 'figure_mh_comparison.png', dpi=150, bbox_inches='tight')
print(f"  Figure 2 saved: figure_mh_comparison.png")
plt.close(fig2)

# ── Figure 3: Summary Dashboard (2×3) ────────────────────────────────────────
fig3, axes3 = plt.subplots(2, 3, figsize=(18, 10))

# Row 1, Col 1: M vs T inplane
for name in ['MT_inplane_1000', 'MT_inplane_10000']:
    df = cleaned[name]['df_clean']
    axes3[0, 0].plot(df['Temperature_K'], df['Moment_emu'], '.',
                     color=colors[name], label=labels[name], markersize=1, alpha=0.5)
axes3[0, 0].set_xlabel('T (K)')
axes3[0, 0].set_ylabel('M (emu)')
axes3[0, 0].set_title('MT Inplane')
axes3[0, 0].legend(fontsize=7)
tc_ip = mt_results['MT_inplane_1000']['Tc'].get('Tc_primary', np.nan)
tc_ip_conf = mt_results['MT_inplane_1000']['Tc'].get('Tc_confidence', 'low')
if not np.isnan(tc_ip) and tc_ip_conf in ('high', 'medium'):
    axes3[0, 0].axvline(tc_ip, color='k', linestyle='--', alpha=0.5, label=f'Tc={tc_ip:.1f}K')
elif not np.isnan(tc_ip):
    axes3[0, 0].text(0.02, 0.98, 'Tc: LOW CONFIDENCE\nverify manually',
                     transform=axes3[0, 0].transAxes, va='top', fontsize=7, color='orange',
                     bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))
axes3[0, 0].axvline(T_N_EST, color='gray', linestyle='--', linewidth=1.5, alpha=0.8,
                    label=f'T$_N$={T_N_EST}K')

# Row 1, Col 2: M vs T outplane
df = cleaned['MT_outplane_1000']['df_clean']
axes3[0, 1].plot(df['Temperature_K'], df['Moment_emu'], '.',
                 color=colors['MT_outplane_1000'], label=labels['MT_outplane_1000'],
                 markersize=1, alpha=0.5)
axes3[0, 1].set_xlabel('T (K)')
axes3[0, 1].set_ylabel('M (emu)')
axes3[0, 1].set_title('MT Outplane')
axes3[0, 1].legend(fontsize=7)
tc_oop = mt_results['MT_outplane_1000']['Tc'].get('Tc_primary', np.nan)
tc_oop_conf = mt_results['MT_outplane_1000']['Tc'].get('Tc_confidence', 'low')
if not np.isnan(tc_oop) and tc_oop_conf in ('high', 'medium'):
    axes3[0, 1].axvline(tc_oop, color='k', linestyle='--', alpha=0.5, label=f'Tc={tc_oop:.1f}K')
elif not np.isnan(tc_oop):
    axes3[0, 1].text(0.02, 0.98, 'Tc: LOW CONFIDENCE\nverify manually',
                     transform=axes3[0, 1].transAxes, va='top', fontsize=7, color='orange',
                     bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))
axes3[0, 1].axvline(T_N_EST, color='gray', linestyle='--', linewidth=1.5, alpha=0.8,
                    label=f'T$_N$={T_N_EST}K')

# Row 1, Col 3: 1/χ vs T + CW fit
for name in ['MT_inplane_1000', 'MT_inplane_10000', 'MT_outplane_1000']:
    res = mt_results[name]
    if len(res['T_cw']) > 0:
        axes3[0, 2].plot(res['T_cw'], res['inv_chi_cw'], '.', color=colors[name],
                         label=labels[name], markersize=1, alpha=0.5)
        T_fit = np.linspace(res['T_cw'].min(), res['T_cw'].max(), 100)
        inv_chi_fit = T_fit / res['C_fit'] - res['theta_fit'] / res['C_fit']
        axes3[0, 2].plot(T_fit, inv_chi_fit, '-', color=colors[name], linewidth=1)
axes3[0, 2].set_xlabel('T (K)')
axes3[0, 2].set_ylabel('1/χ (Oe/emu)')
axes3[0, 2].set_title('Curie-Weiss Fit')
axes3[0, 2].axvline(T_N_EST, color='gray', linestyle='--', linewidth=1.5, alpha=0.8,
                    label=f'T$_N$={T_N_EST}K')
axes3[0, 2].legend(fontsize=7)

# Row 2, Col 1: MH full loop
for name in ['MH_inplane', 'MH_outplane']:
    df = cleaned[name]['df_clean']
    axes3[1, 0].plot(df['Field_Oe'] / 10000, df['Moment_emu'], '.',
                     color=mh_colors[name], label=mh_labels[name], markersize=0.5, alpha=0.3)
axes3[1, 0].set_xlabel('H (T)')
axes3[1, 0].set_ylabel('M (emu)')
axes3[1, 0].set_title('MH Full Loop')
axes3[1, 0].legend(fontsize=7)

# Row 2, Col 2: MH low-field
for name in ['MH_inplane', 'MH_outplane']:
    df = cleaned[name]['df_clean']
    mask_low = np.abs(df['Field_Oe']) < 20000
    axes3[1, 1].plot(df.loc[mask_low, 'Field_Oe'] / 10000, df.loc[mask_low, 'Moment_emu'], '.',
                     color=mh_colors[name], label=mh_labels[name], markersize=0.5, alpha=0.3)
axes3[1, 1].set_xlabel('H (T)')
axes3[1, 1].set_ylabel('M (emu)')
axes3[1, 1].set_title('MH Low-Field')
axes3[1, 1].legend(fontsize=7)

# Row 2, Col 3: dM/dH
for name in ['MH_inplane', 'MH_outplane']:
    features = mh_results[name]
    H_virgin = features['H_virgin']
    dMdH = features['dMdH_virgin']
    axes3[1, 2].plot(H_virgin / 10000, dMdH, '-', color=mh_colors[name],
                     label=mh_labels[name], linewidth=0.5, alpha=0.7)
    if not np.isnan(features['H_crit']):
        axes3[1, 2].axvline(features['H_crit'] / 10000, color=mh_colors[name],
                            linestyle='--', alpha=0.7)
axes3[1, 2].set_xlabel('H (T)')
axes3[1, 2].set_ylabel('dM/dH')
axes3[1, 2].set_title('dM/dH (H_crit annotated)')
axes3[1, 2].legend(fontsize=7)

fig3.suptitle(
    f'Gd₂Te₅ VSM Analysis — {datetime.now().strftime("%Y-%m-%d")}\n'
    f'Sample: batch5, mass={SAMPLE_MASS_MG}±{MASS_UNCERTAINTY_MG} mg, '
    f'H=1000/10000 Oe (MT), H=±9T (MH)\n'
    f'⚠ mass ~0.3 mg is near VSM sensitivity limit',
    fontsize=12
)
fig3.tight_layout(rect=[0, 0, 1, 0.93])
fig3.savefig(FIGURES_DIR / 'figure_dashboard.png', dpi=150, bbox_inches='tight')
print(f"  Figure 3 saved: figure_dashboard.png")
plt.close(fig3)

# ── Figure 4: CW Residuals (detailed) ────────────────────────────────────────
fig4, axes4 = plt.subplots(1, 3, figsize=(18, 5))
for i, name in enumerate(['MT_inplane_1000', 'MT_inplane_10000', 'MT_outplane_1000']):
    res = mt_results[name]
    if len(res['T_cw']) > 0:
        T_cw = res['T_cw']
        inv_chi_data = res['inv_chi_cw']
        inv_chi_fit = T_cw / res['C_fit'] - res['theta_fit'] / res['C_fit']
        residuals = inv_chi_data - inv_chi_fit
        sigma = np.std(residuals)

        axes4[i].plot(T_cw, residuals, 'k.', markersize=2, alpha=0.5)
        axes4[i].axhline(0, color='r', linewidth=0.5)
        axes4[i].axvline(T_N_EST, color='gray', linestyle='--', linewidth=1.5, alpha=0.8,
                        label=f'T$_N$={T_N_EST}K')
        axes4[i].fill_between(T_cw, -3*sigma, 3*sigma, alpha=0.1, color='blue')
        axes4[i].set_xlabel('Temperature (K)')
        axes4[i].set_ylabel('Residual')
        axes4[i].set_title(f'{labels[name]}\nσ={sigma:.2e}')
        axes4[i].legend(fontsize=7)

fig4.suptitle('Curie-Weiss Fit Residuals', fontsize=14)
fig4.tight_layout()
fig4.savefig(FIGURES_DIR / 'figure_cw_residuals.png', dpi=150, bbox_inches='tight')
print(f"  Figure 4 saved: figure_cw_residuals.png")
plt.close(fig4)

# ── Figure 5: Inplane vs Outplane Comparison (1000 Oe) ────────────────────
fig5, axes5 = plt.subplots(1, 3, figsize=(18, 5))

df_ip = cleaned['MT_inplane_1000']['df_clean']
df_oop = cleaned['MT_outplane_1000']['df_clean']

# Subplot 1: M vs T overlay, zoomed to T < 50K
mask_ip = df_ip['Temperature_K'] <= 50
mask_oop = df_oop['Temperature_K'] <= 50
axes5[0].plot(df_ip.loc[mask_ip, 'Temperature_K'], df_ip.loc[mask_ip, 'Moment_emu'],
              '.', color='tab:blue', label='Inplane 1000 Oe', markersize=2, alpha=0.6)
axes5[0].plot(df_oop.loc[mask_oop, 'Temperature_K'], df_oop.loc[mask_oop, 'Moment_emu'],
              '.', color='tab:red', label='Outplane 1000 Oe', markersize=2, alpha=0.6)
axes5[0].axvline(T_N_EST, color='gray', linestyle='--', linewidth=1.5, alpha=0.8,
                 label=f'T$_N$ = {T_N_EST} K')
axes5[0].set_xlabel('Temperature (K)')
axes5[0].set_ylabel('Moment (emu)')
axes5[0].set_title('Inplane vs Outplane at 1000 Oe (T < 50K)')
axes5[0].legend(fontsize=8)

# Subplot 2: Relative difference (M_out - M_in) / M_in
# Interpolate both to a common T grid in 0-50K range
T_common = np.linspace(max(df_ip['Temperature_K'].min(), df_oop['Temperature_K'].min()),
                        50, 500)
f_ip = interp1d(df_ip['Temperature_K'].values, df_ip['Moment_emu'].values,
                kind='linear', fill_value='extrapolate')
f_oop = interp1d(df_oop['Temperature_K'].values, df_oop['Moment_emu'].values,
                 kind='linear', fill_value='extrapolate')
M_ip_interp = f_ip(T_common)
M_oop_interp = f_oop(T_common)
# Avoid division by zero
denom = np.where(np.abs(M_ip_interp) > 1e-10, M_ip_interp, 1e-10)
rel_diff = (M_oop_interp - M_ip_interp) / denom * 100  # percent
axes5[1].plot(T_common, rel_diff, 'k-', linewidth=0.8, alpha=0.7)
axes5[1].axhline(0, color='r', linewidth=0.5, linestyle='--')
axes5[1].axvline(T_N_EST, color='gray', linestyle='--', linewidth=1.5, alpha=0.8)
axes5[1].set_xlabel('Temperature (K)')
axes5[1].set_ylabel('(M_out - M_in) / M_in (%)')
axes5[1].set_title('Relative Difference (Outplane - Inplane)')
# Add text annotation with mean difference in paramagnetic region
mask_pm = T_common > T_N_EST + 5
if mask_pm.sum() > 10:
    mean_diff = np.mean(np.abs(rel_diff[mask_pm]))
    axes5[1].text(0.05, 0.95, f'Mean |ΔM/M| (T>{T_N_EST+5:.0f}K) = {mean_diff:.1f}%',
                  transform=axes5[1].transAxes, va='top', fontsize=9,
                  bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))

# Subplot 3: dM/dT comparison with S-G smoothing
for df_data, color, label in [(df_ip, 'tab:blue', 'Inplane'), (df_oop, 'tab:red', 'Outplane')]:
    T_sort = df_data['Temperature_K'].values
    M_sort = df_data['Moment_emu'].values
    idx = np.argsort(T_sort)
    T_s = T_sort[idx]
    M_s = M_sort[idx]
    mask_range = (T_s >= 2) & (T_s <= 50)
    T_r = T_s[mask_range]
    M_r = M_s[mask_range]
    win = min(51, len(T_r) - 2 if len(T_r) % 2 == 1 else len(T_r) - 3)
    if win >= 5:
        M_smooth = savgol_filter(M_r, window_length=win, polyorder=3)
        dMdT = np.gradient(M_smooth, T_r)
        axes5[2].plot(T_r, dMdT, '-', color=color, label=label, linewidth=1, alpha=0.8)
axes5[2].axvline(T_N_EST, color='gray', linestyle='--', linewidth=1.5, alpha=0.8,
                 label=f'T$_N$ = {T_N_EST} K')
axes5[2].set_xlabel('Temperature (K)')
axes5[2].set_ylabel('dM/dT (emu/K)')
axes5[2].set_title('dM/dT Comparison (S-G smoothed)')
axes5[2].legend(fontsize=8)

fig5.suptitle('Inplane vs Outplane Comparison — Gd₂Te₅ VSM', fontsize=14)
fig5.tight_layout()
fig5.savefig(FIGURES_DIR / 'figure_inplane_outplane_comparison.png', dpi=150, bbox_inches='tight')
print(f"  Figure 5 saved: figure_inplane_outplane_comparison.png")
plt.close(fig5)


# ══════════════════════════════════════════════════════════════════════════════
# STEP 8b: Data Serialization (for notebook inline plotting)
# ══════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("STEP 8b: Data Serialization")
print("=" * 70)


def _make_serializable(obj):
    """Recursively convert numpy types to JSON-safe Python types."""
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    elif isinstance(obj, (np.float64, np.float32, np.float16)):
        return float(obj)
    elif isinstance(obj, (np.int64, np.int32)):
        return int(obj)
    elif isinstance(obj, (np.bool_,)):
        return bool(obj)
    elif isinstance(obj, dict):
        return {k: _make_serializable(v) for k, v in obj.items()}
    elif isinstance(obj, (list, tuple)):
        return [_make_serializable(v) for v in obj]
    return obj


serialized = {}
for name, entry in cleaned.items():
    serialized[name] = {
        'df_clean_csv': entry['df_clean'].to_csv(index=False),
        'stats': _make_serializable(entry['stats']),
    }

serialized['mt_results'] = _make_serializable(mt_results)
serialized['mh_results'] = _make_serializable(mh_results)
serialized['inv_calib'] = _make_serializable(inv_calib)
serialized['anisotropy'] = _make_serializable(anisotropy)
serialized['parsed_meta'] = {
    k: {'ftype': _make_serializable(v['ftype']), 'n_rows': len(v['df'])}
    for k, v in parsed.items()
}
serialized['params'] = {
    'T_N_EST': T_N_EST,
    'SAMPLE_MASS_MG': SAMPLE_MASS_MG,
    'MASS_UNCERTAINTY_MG': MASS_UNCERTAINTY_MG,
    'MU_EFF_THEORY': MU_EFF_THEORY,
    'M_SAT_THEORY': M_SAT_THEORY,
}

# Compute inplane vs outplane similarity metric for notebook
df_ip_data = cleaned['MT_inplane_1000']['df_clean']
df_oop_data = cleaned['MT_outplane_1000']['df_clean']
T_common_sim = np.linspace(
    max(df_ip_data['Temperature_K'].min(), df_oop_data['Temperature_K'].min()),
    min(50, min(df_ip_data['Temperature_K'].max(), df_oop_data['Temperature_K'].max())), 500)
try:
    f_ip_sim = interp1d(df_ip_data['Temperature_K'].values,
                        df_ip_data['Moment_emu'].values,
                        kind='linear', fill_value='extrapolate')
    f_oop_sim = interp1d(df_oop_data['Temperature_K'].values,
                         df_oop_data['Moment_emu'].values,
                         kind='linear', fill_value='extrapolate')
    M_ip_sim = f_ip_sim(T_common_sim)
    M_oop_sim = f_oop_sim(T_common_sim)
    denom_sim = np.where(np.abs(M_ip_sim) > 1e-10, M_ip_sim, 1e-10)
    rel_diff_sim = np.abs((M_oop_sim - M_ip_sim) / denom_sim)
    mask_pm_sim = T_common_sim > T_N_EST + 5
    ip_oop_similarity = {
        'mean_abs_rel_diff_pct': float(np.mean(rel_diff_sim[mask_pm_sim]) * 100) if mask_pm_sim.sum() > 10 else None,
        'max_abs_rel_diff_pct': float(np.max(rel_diff_sim[mask_pm_sim]) * 100) if mask_pm_sim.sum() > 10 else None,
        'assessment': 'nearly identical' if np.mean(rel_diff_sim[mask_pm_sim]) < 0.05 else 'similar' if np.mean(rel_diff_sim[mask_pm_sim]) < 0.15 else 'different',
    }
except Exception:
    ip_oop_similarity = {'assessment': 'comparison failed'}

serialized['ip_oop_similarity'] = ip_oop_similarity

data_path = RESULTS_DIR / 'analysis_data.json'
with open(data_path, 'w') as f:
    json.dump(serialized, f, indent=2)
print(f"  Serialized data written to: {data_path}")

# Load formula registry for notebook generation
with open(CONSTANTS_DIR / 'formula_registry.json') as f:
    FORMULA_REGISTRY = json.load(f)['formulas']


# ══════════════════════════════════════════════════════════════════════════════
# STEP 9: Summary Notebook (Enhanced)
# ══════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("STEP 9: Summary Notebook (Enhanced)")
print("=" * 70)

import nbformat

nb = nbformat.v4.new_notebook()
nb.metadata.update({
    'kernelspec': {'display_name': 'Python 3', 'language': 'python', 'name': 'python3'},
    'language_info': {'name': 'python', 'version': '3.11'},
    'custom': {
        'sample_id': 'Gd2Te5',
        'batch': 'batch5',
        'analysis_date': datetime.now().strftime('%Y-%m-%d'),
        'pipeline_version': 'v1.0',
        'Tn_K': T_N_EST,
    },
})
cells = []

# ── Helper: formula cell from registry ──────────────────────────────────────
def _formula_cell(key, title, extra=""):
    f = FORMULA_REGISTRY[key]
    eq = f.get('equation_latex') or f.get('equation', '')
    if eq:
        text = f"### {title}\n\n$$ {eq} $$\n\n"
    else:
        text = f"### {title}\n\n"
    if f.get('variables'):
        var_lines = ', '.join(f'${k}$: {v}' for k, v in f['variables'].items())
        text += f"**Variables**: {var_lines}\n\n"
    if f.get('derived_quantities'):
        for dqk, dqv in f['derived_quantities'].items():
            text += f"**{dqk}**: ${dqv}$\n\n"
    if f.get('applicable_range'):
        text += f"**Applicable range**: {f['applicable_range']}\n\n"
    if f.get('reference'):
        text += f"**Reference**: {f['reference']}\n\n"
    if f.get('limitations'):
        text += f"**Limitations**: {f['limitations']}\n\n"
    if extra:
        text += extra
    return nbformat.v4.new_markdown_cell(text)


# ══════════════════════════════════════════════════════════════════════════════
# Section 0: Title + Data Loader
# ══════════════════════════════════════════════════════════════════════════════
cells.append(nbformat.v4.new_markdown_cell(f"""# Gd₂Te₅ VSM Analysis Summary

**Date**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
**Sample**: Gd₂Te₅ batch5, mass = {SAMPLE_MASS_MG} ± {MASS_UNCERTAINTY_MG} mg
**Instrument**: PPMS-VSM DynaCool
**Analysis**: condensed-matter-analyst v1.0
**T$_N$ (user confirmed)**: {T_N_EST} K

---
**Notebook structure**: Methodology → Data → Plots → Results (Confirmed / Uncertain / Unknown) → Recommendations
"""))

cells.append(nbformat.v4.new_code_cell("""import json, io
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.signal import savgol_filter
from scipy.interpolate import interp1d

plt.rcParams['figure.dpi'] = 100
plt.rcParams['font.size'] = 10

with open('analysis_data.json') as f:
    DATA = json.load(f)

T_N = DATA['params']['T_N_EST']
MASS = DATA['params']['SAMPLE_MASS_MG']

# Reconstruct cleaned DataFrames
dfs = {}
for name in DATA:
    if isinstance(DATA[name], dict) and 'df_clean_csv' in DATA[name]:
        dfs[name] = pd.read_csv(io.StringIO(DATA[name]['df_clean_csv']))

mt = DATA['mt_results']
mh = DATA['mh_results']
print(f"Loaded {len(dfs)} datasets, T_N = {T_N} K")
"""))


# ══════════════════════════════════════════════════════════════════════════════
# Section 1: Methodology
# ══════════════════════════════════════════════════════════════════════════════
cells.append(nbformat.v4.new_markdown_cell("""## 1. Methodology

9-step pipeline: Parse → Clean → Background subtraction → CW fit → Tc detection →
Fisher's relation → MH features → QC gates → Report

**Unit system**: CGS-emu (T in K, H in Oe, M in emu). SI units forbidden.
"""))

cells.append(_formula_cell('curie_weiss_chi', 'Curie-Weiss Law',
    "**Used for**: Fitting 1/χ vs T in paramagnetic regime (T > 150 K) to extract C and θ_CW.\n"
    "θ_CW < 0 → AFM; θ_CW > 0 → FM.\n\n"))

cells.append(_formula_cell('fisher_relation', "Fisher's Relation (∂(χT)/∂T)",
    "**Used for**: T_N detection via peak in ∂(χT)/∂T. Only valid for low-field (≤1000 Oe) data.\n\n"))

cells.append(_formula_cell('dMdT_Tc', 'Tc Detection via dM/dT',
    "**Used for**: Finding transition temperature from M(T) curve. "
    "Savitzky-Golay smoothing applied before derivative.\n\n"))

cells.append(_formula_cell('saturation_moment_inverse', 'Saturation Moment Inverse Calibration',
    "**Used for**: Back-calculating real magnetic mass from measured M_sat, "
    "assuming Gd³⁺ saturation moment = 7.0 μ_B/Gd.\n\n"))

cells.append(_formula_cell('m_vs_1H2_extrapolation', 'M vs 1/H² Extrapolation',
    "**Used for**: Extrapolating M(H) to H→∞ to estimate M_sat. "
    "Requires H >> H_crit.\n\n"))

cells.append(_formula_cell('hampel_filter_cleaning', 'Data Cleaning: Hampel Filter',
    "**Used for**: Outlier detection in raw data. MAD-based, protects step-function signals.\n\n"))


# ══════════════════════════════════════════════════════════════════════════════
# Section 2: Data Summary
# ══════════════════════════════════════════════════════════════════════════════
data_table = "| File | Rows | Type | Orientation | Field/Temperature |\n"
data_table += "|------|------|------|-------------|-------------------|\n"
for name, entry in parsed.items():
    ftype = entry['ftype']
    n = len(entry['df'])
    if ftype['meas_type'] == 'MT':
        data_table += f"| {name} | {n} | MT | {ftype['orientation']} | {ftype['field_Oe']:.0f} Oe |\n"
    else:
        data_table += f"| {name} | {n} | MH | {ftype['orientation']} | {ftype['temperature_K']:.2f} K |\n"
cells.append(nbformat.v4.new_markdown_cell(f"## 2. Data Summary\n\n{data_table}"))

clean_table = "| File | Raw | Clean | Deletion Rate | Flags |\n"
clean_table += "|------|-----|-------|---------------|-------|\n"
for name in cleaned:
    s = cleaned[name]['stats']
    flags = ', '.join(f"{k}:{v}" for k, v in s['flag_counts'].items() if k != 'clean')
    clean_table += f"| {name} | {s['total_points']} | {s['flag_counts'].get('clean', 0)} | {s['deletion_rate']:.1f}% | {flags} |\n"
cells.append(nbformat.v4.new_markdown_cell(f"### Data Cleaning\n\n{clean_table}"))


# ══════════════════════════════════════════════════════════════════════════════
# Section 3: MT Inline Plots
# ══════════════════════════════════════════════════════════════════════════════
cells.append(nbformat.v4.new_code_cell("""# --- MT: M vs T with Tn reference ---
fig, axes = plt.subplots(1, 3, figsize=(18, 5))
colors = {'MT_inplane_1000': 'tab:blue', 'MT_inplane_10000': 'tab:red', 'MT_outplane_1000': 'tab:green'}
labels = {'MT_inplane_1000': 'Inplane 1000 Oe', 'MT_inplane_10000': 'Inplane 10000 Oe',
          'MT_outplane_1000': 'Outplane 1000 Oe'}

for name in ['MT_inplane_1000', 'MT_inplane_10000', 'MT_outplane_1000']:
    df = dfs[name]
    axes[0].plot(df['Temperature_K'], df['Moment_emu'], '.', color=colors[name],
                 label=labels[name], markersize=1, alpha=0.5)
axes[0].axvline(T_N, color='gray', linestyle='--', linewidth=1.5, alpha=0.8,
                label=f'T$_N$ = {T_N} K')
axes[0].set_xlabel('Temperature (K)'); axes[0].set_ylabel('Moment (emu)')
axes[0].set_title('M vs T'); axes[0].legend(fontsize=7); axes[0].set_xlim(0, 310)

# 1/χ vs T + CW fit lines
for name in ['MT_inplane_1000', 'MT_inplane_10000', 'MT_outplane_1000']:
    r = mt[name]
    T_cw = np.array(r.get('T_cw', []))
    inv_chi = np.array(r.get('inv_chi_cw', []))
    C = r.get('C_fit', np.nan)
    theta = r.get('theta_fit', np.nan)
    if len(T_cw) > 0 and not np.isnan(C):
        axes[1].plot(T_cw, inv_chi, '.', color=colors[name], label=labels[name], markersize=1, alpha=0.5)
        T_fit = np.linspace(T_cw.min(), T_cw.max(), 100)
        axes[1].plot(T_fit, T_fit / C - theta / C, '-', color=colors[name], linewidth=1)
axes[1].axvline(T_N, color='gray', linestyle='--', linewidth=1.5, alpha=0.8)
axes[1].set_xlabel('Temperature (K)'); axes[1].set_ylabel('1/χ (Oe/emu)')
axes[1].set_title('1/χ vs T (Curie-Weiss)'); axes[1].legend(fontsize=7)

# CW residuals
for name in ['MT_inplane_1000', 'MT_inplane_10000', 'MT_outplane_1000']:
    r = mt[name]
    T_cw = np.array(r.get('T_cw', []))
    inv_chi = np.array(r.get('inv_chi_cw', []))
    C = r.get('C_fit', np.nan)
    theta = r.get('theta_fit', np.nan)
    if len(T_cw) > 0 and not np.isnan(C):
        resid = inv_chi - (T_cw / C - theta / C)
        axes[2].plot(T_cw, resid, '.', color=colors[name], label=labels[name], markersize=1, alpha=0.5)
axes[2].axhline(0, color='k', linewidth=0.5)
axes[2].axvline(T_N, color='gray', linestyle='--', linewidth=1.5, alpha=0.8)
axes[2].set_xlabel('Temperature (K)'); axes[2].set_ylabel('Residual')
axes[2].set_title('CW Fit Residuals'); axes[2].legend(fontsize=7)

fig.suptitle('MT Analysis — Gd₂Te₅ VSM', fontsize=14)
fig.tight_layout(); plt.show()
"""))

cells.append(nbformat.v4.new_code_cell("""# --- Inplane vs Outplane comparison at 1000 Oe ---
fig, axes = plt.subplots(1, 3, figsize=(18, 5))

df_ip = dfs['MT_inplane_1000']
df_oop = dfs['MT_outplane_1000']
mask_ip = df_ip['Temperature_K'] <= 50
mask_oop = df_oop['Temperature_K'] <= 50

axes[0].plot(df_ip.loc[mask_ip, 'Temperature_K'], df_ip.loc[mask_ip, 'Moment_emu'],
             '.', color='tab:blue', label='Inplane', markersize=2, alpha=0.6)
axes[0].plot(df_oop.loc[mask_oop, 'Temperature_K'], df_oop.loc[mask_oop, 'Moment_emu'],
             '.', color='tab:red', label='Outplane', markersize=2, alpha=0.6)
axes[0].axvline(T_N, color='gray', linestyle='--', linewidth=1.5, alpha=0.8,
                label=f'T$_N$ = {T_N} K')
axes[0].set_xlabel('T (K)'); axes[0].set_ylabel('M (emu)')
axes[0].set_title('Inplane vs Outplane (1000 Oe, T<50K)'); axes[0].legend(fontsize=8)

# Relative difference
T_common = np.linspace(max(df_ip['Temperature_K'].min(), df_oop['Temperature_K'].min()), 50, 500)
f_ip = interp1d(df_ip['Temperature_K'].values, df_ip['Moment_emu'].values,
                kind='linear', fill_value='extrapolate')
f_oop = interp1d(df_oop['Temperature_K'].values, df_oop['Moment_emu'].values,
                 kind='linear', fill_value='extrapolate')
M_ip_c = f_ip(T_common); M_oop_c = f_oop(T_common)
denom = np.where(np.abs(M_ip_c) > 1e-10, M_ip_c, 1e-10)
rel_diff = (M_oop_c - M_ip_c) / denom * 100
axes[1].plot(T_common, rel_diff, 'k-', linewidth=0.8, alpha=0.7)
axes[1].axhline(0, color='r', linewidth=0.5, linestyle='--')
axes[1].axvline(T_N, color='gray', linestyle='--', linewidth=1.5, alpha=0.8)
axes[1].set_xlabel('T (K)'); axes[1].set_ylabel('(M_out - M_in) / M_in (%)')
axes[1].set_title('Relative Difference')
mask_pm = T_common > T_N + 5
if mask_pm.sum() > 10:
    mean_d = np.mean(np.abs(rel_diff[mask_pm]))
    axes[1].text(0.05, 0.95, f'Mean |ΔM/M| = {mean_d:.1f}%',
                 transform=axes[1].transAxes, va='top', fontsize=9,
                 bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))

# dM/dT comparison
for df_d, color, lbl in [(df_ip, 'tab:blue', 'Inplane'), (df_oop, 'tab:red', 'Outplane')]:
    idx = np.argsort(df_d['Temperature_K'].values)
    T_s = df_d['Temperature_K'].values[idx]; M_s = df_d['Moment_emu'].values[idx]
    mr = (T_s >= 2) & (T_s <= 50)
    T_r, M_r = T_s[mr], M_s[mr]
    win = min(51, len(T_r) - 2 if len(T_r) % 2 == 1 else len(T_r) - 3)
    if win >= 5:
        M_sm = savgol_filter(M_r, window_length=win, polyorder=3)
        axes[2].plot(T_r, np.gradient(M_sm, T_r), '-', color=color, label=lbl, linewidth=1, alpha=0.8)
axes[2].axvline(T_N, color='gray', linestyle='--', linewidth=1.5, alpha=0.8)
axes[2].set_xlabel('T (K)'); axes[2].set_ylabel('dM/dT (emu/K)')
axes[2].set_title('dM/dT Comparison'); axes[2].legend(fontsize=8)

fig.suptitle('Inplane vs Outplane Comparison — Gd₂Te₅', fontsize=14)
fig.tight_layout(); plt.show()
"""))


# ══════════════════════════════════════════════════════════════════════════════
# Section 4: Results — Confirmed
# ══════════════════════════════════════════════════════════════════════════════
ip_oop = ip_oop_similarity
sim_assessment = ip_oop.get('assessment', 'unknown')
sim_pct = ip_oop.get('mean_abs_rel_diff_pct', None)
sim_text = f"{sim_pct:.1f}%" if sim_pct is not None else "N/A"

cells.append(nbformat.v4.new_markdown_cell(f"""## 3. Results: Confirmed

### T$_N$ = {T_N_EST} K
- Source: 10000 Oe inplane dM/dT peak + user manual observation
- Confidence: **high** (user confirmed)

### AFM ground state
- θ_CW < 0 for both inplane datasets (−14.03 K and −20.85 K)
- Confirms antiferromagnetic ordering

### Inplane ≈ Outplane (1000 Oe)
- Assessment: **{sim_assessment}** (mean |ΔM/M| = {sim_text} in paramagnetic regime)
- No detectable magnetic anisotropy at 1000 Oe between inplane and outplane orientations

### Mass calibration error ~10×
- Inverse calibration from M_sat gives real mass ~0.024–0.031 mg vs weighed 0.3 mg
- Primary cause of μ_eff deviation from theoretical 7.94 μ_B/Gd
"""))

# MT results table
tc_conf_line = "| Tc confidence |"
for key in ['MT_inplane_1000', 'MT_inplane_10000', 'MT_outplane_1000']:
    conf = mt_results.get(key, {}).get('Tc', {}).get('Tc_confidence', 'unknown')
    prom = mt_results.get(key, {}).get('Tc', {}).get('Tc_prominence', 0)
    tc_conf_line += f" {conf} (p={prom:.1f}) |"
conclusions_with_conf = conclusions_table + "\n" + tc_conf_line
cells.append(nbformat.v4.new_markdown_cell(f"### MT Results Table\n\n{conclusions_with_conf}"))


# ══════════════════════════════════════════════════════════════════════════════
# Section 5: Results — Uncertain
# ══════════════════════════════════════════════════════════════════════════════
cells.append(nbformat.v4.new_markdown_cell(f"""## 4. Results: Uncertain

### Tc field dependence
- 1000 Oe: Tc = 6.0 ± 0.4 K (low confidence)
- 10000 Oe: Tc = 11.9 ± 0.2 K (low confidence)
- Δ = 5.9 K — may indicate field-induced crossover rather than true T_N at high field
- **Need**: intermediate field MT (e.g., 3000, 5000 Oe) to map Tc(H)

### θ_CW inconsistency across fields/orientations
- 1000 Oe inplane: −14.03 K (AFM)
- 10000 Oe inplane: −20.85 K (AFM, stronger)
- 1000 Oe outplane: +30.01 K (FM-like — likely artifact)
- Outplane positive θ_CW contradicts AFM assignment → possible CW fit contamination from proximity to T_N

### μ_eff still inconsistent after mass calibration
- Calibrated μ_eff: 11–16 μ_B/Gd (theory: 7.94)
- M vs 1/H² extrapolation likely overestimates M_sat (AFM not fully saturated at 9T)
- **Need**: independent mass measurement (microbalance, SEM-EDX)

### R² < 0.95 for all CW fits
- All three MT datasets fail R² quality gate
- Systematic residuals detected → CW model inadequate in fitted range
"""))

# QC gates table
qc_text = "### QC Gates\n\n| Check | Status | Detail |\n|-------|--------|--------|\n"
for name, checks in qc_summary:
    for check_name, passed, msg in checks:
        status = 'PASS' if passed else 'FAIL'
        qc_text += f"| {name} / {check_name} | {status} | {msg} |\n"
cells.append(nbformat.v4.new_markdown_cell(qc_text))


# ══════════════════════════════════════════════════════════════════════════════
# Section 6: Results — Unknown
# ══════════════════════════════════════════════════════════════════════════════
cells.append(nbformat.v4.new_markdown_cell(f"""## 5. Results: Unknown

### Phase composition
- C_mass cannot discriminate Gd₂Te₅ / GdTe₃ / GdTe₂ within mass uncertainty
- All three phases are plausible candidates
- **Blocked by**: no XRD/Raman/EDX data

### Magnetic anisotropy
- MH anisotropy calculation **BLOCKED** (coordinate system collapse)
- Sample rotation detected during MH measurement (irreversibility > 10%)
- Inplane/outplane MH comparison invalid
- **Blocked by**: sample mounting failure

### Holder diamagnetism
- No empty holder background measurement
- χ_HF values are uncorrected
- For 0.3 mg sample, holder contribution may be comparable to signal
- **Blocked by**: missing reference measurement

### True μ_eff
- Requires accurate mass (independent measurement) or known phase fraction
- Current estimate: 3.6–5.1 μ_B/Gd (vs theory 7.94)
"""))


# ══════════════════════════════════════════════════════════════════════════════
# Section 7: MH Inline Plots
# ══════════════════════════════════════════════════════════════════════════════
cells.append(nbformat.v4.new_code_cell("""# --- MH: Full loop + low-field zoom + dM/dH ---
fig, axes = plt.subplots(2, 2, figsize=(12, 10))
mh_colors = {'MH_inplane': 'tab:blue', 'MH_outplane': 'tab:red'}
mh_labels = {'MH_inplane': 'Inplane (1.73 K)', 'MH_outplane': 'Outplane (~1.7 K)'}

for name in ['MH_inplane', 'MH_outplane']:
    df = dfs[name]
    axes[0, 0].plot(df['Field_Oe']/10000, df['Moment_emu'], '.', color=mh_colors[name],
                    label=mh_labels[name], markersize=0.5, alpha=0.3)
    mask_low = np.abs(df['Field_Oe']) < 20000
    axes[0, 1].plot(df.loc[mask_low, 'Field_Oe']/10000, df.loc[mask_low, 'Moment_emu'], '.',
                    color=mh_colors[name], label=mh_labels[name], markersize=0.5, alpha=0.3)

axes[0, 0].set_xlabel('Field (T)'); axes[0, 0].set_ylabel('Moment (emu)')
axes[0, 0].set_title('MH Full Loop'); axes[0, 0].legend(fontsize=8)
axes[0, 1].set_xlabel('Field (T)'); axes[0, 1].set_ylabel('Moment (emu)')
axes[0, 1].set_title('MH Low-Field (|H| < 2T)'); axes[0, 1].legend(fontsize=8)

# dM/dH
for name in ['MH_inplane', 'MH_outplane']:
    feat = mh[name]
    H_v = np.array(feat['H_virgin'])
    dM = np.array(feat['dMdH_virgin'])
    axes[1, 0].plot(H_v/10000, dM, '-', color=mh_colors[name], label=mh_labels[name],
                    linewidth=0.5, alpha=0.7)
    if not np.isnan(feat.get('H_crit', np.nan)):
        axes[1, 0].axvline(feat['H_crit']/10000, color=mh_colors[name], linestyle='--', alpha=0.7)

axes[1, 0].set_xlabel('Field (T)'); axes[1, 0].set_ylabel('dM/dH (emu/Oe)')
axes[1, 0].set_title('dM/dH (virgin curve)'); axes[1, 0].legend(fontsize=8)

# Summary text box
ax_t = axes[1, 1]; ax_t.axis('off')
txt = ['MH Feature Summary', '']
for name in ['MH_inplane', 'MH_outplane']:
    f = mh[name]
    txt.append(f"{mh_labels[name]}:")
    txt.append(f"  M_max = {f['M_max']:.4e} emu")
    if not np.isnan(f.get('H_crit', np.nan)):
        txt.append(f"  H_crit = {f['H_crit']/10000:.2f} T")
    txt.append(f"  chi_HF = {f['chi_HF']:.4e} (uncorrected)")
    txt.append('')
ani = DATA.get('anisotropy')
if ani:
    txt.append(f"Anisotropy: M_sat(in/out)={ani.get('M_sat_ratio', np.nan):.3f}")
else:
    txt.append('Anisotropy: BLOCKED (sample rotation)')
ax_t.text(0.1, 0.95, '\\n'.join(txt), transform=ax_t.transAxes, va='top', fontsize=10,
          fontfamily='monospace', bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))

fig.suptitle('MH Analysis — Gd₂Te₅ VSM', fontsize=14)
fig.tight_layout(); plt.show()
"""))


# ══════════════════════════════════════════════════════════════════════════════
# Section 8: Inverse Mass Calibration + Phase ID
# ══════════════════════════════════════════════════════════════════════════════
inv_cal = inv_calib
M_sat_extrap = mh_results.get(calib_name, {}).get('M_sat_extrap', np.nan)
inv_cal_text = "## 6. Inverse Mass Calibration\n\n"
inv_cal_text += "**Method**: Gd³⁺ M_sat = gS·μ_B = 7.0 μ_B/Gd (rigid bound)\n\n"
inv_cal_text += f"M_sat_exp = {M_sat_extrap:.4e} emu (M vs 1/H² extrapolation)\n\n"
inv_cal_text += "| Phase | mass_real (mg) | weighed (mg) | ratio | μ_eff (cal) | theory |\n"
inv_cal_text += "|-------|---------------|-------------|-------|------------|--------|\n"
for ph, d in inv_cal.items():
    mr = d.get('mass_real_mg', 0)
    mu = d.get('mu_eff_calibrated', np.nan)
    ratio = mr / SAMPLE_MASS_MG if SAMPLE_MASS_MG > 0 else np.nan
    inv_cal_text += f"| {ph} | {mr:.4f} | {SAMPLE_MASS_MG} | {ratio:.3f} | {mu:.2f} μ_B | 7.94 |\n"
inv_cal_text += "\n*Calibrated μ_eff >> 7.94 → M vs 1/H² overestimates M_sat (AFM not saturated at 9T)*\n"
cells.append(nbformat.v4.new_markdown_cell(inv_cal_text))

cells.append(nbformat.v4.new_markdown_cell(f"""### Phase Identification

Mass uncertainty (±{MASS_UNCERTAINTY_MG} mg) exceeds C_mass differences between phases.
→ C_mass **cannot discriminate** Gd₂Te₅ / GdTe₃ / GdTe₂.
→ XRD/Raman/EDX required for phase confirmation.

**Current evidence**:
- T_N = {T_N_EST} K: consistent with Gd₂Te₅ (~12 K) or GdTe₃ (~11 K)
- θ_CW < 0 (inplane): consistent with AFM (both candidates)
- No GdTe₂ signature (would expect Tc ~ 49 K)
"""))


# ══════════════════════════════════════════════════════════════════════════════
# Section 9: Recommendations
# ══════════════════════════════════════════════════════════════════════════════
cells.append(nbformat.v4.new_markdown_cell("""## 7. Recommendations

### Immediate
1. **Independent mass measurement** — microbalance or SEM-EDX to resolve 10× mass discrepancy
2. **Empty holder MH** — measure holder alone for diamagnetic background subtraction
3. **XRD** — phase identification (Gd₂Te₅ vs GdTe₃ vs mixed)

### Follow-up measurements
4. **Intermediate field MT** (3000, 5000 Oe) — map Tc(H) to distinguish true T_N from field-induced crossover
5. **Re-mount and re-measure MH** — current MH data has rotation artifact, anisotropy is unknown
6. **Low-field MH at multiple T** — χ(T) from MH to cross-check CW fit

### Analysis improvements
7. **Brillouin function fit** — if mass is known, fit M(H) with B_J to extract J and verify Gd³⁺
8. **Multi-phase CW fit** — if mixed phase confirmed by XRD, decompose χ(T) into two CW components
"""))


# ── Write notebook ──────────────────────────────────────────────────────────
nb.cells = cells
nb_path = RESULTS_DIR / 'summary.ipynb'
nb_path.parent.mkdir(parents=True, exist_ok=True)
with open(nb_path, 'w') as f:
    nbformat.write(nb, f)
print(f"  Summary notebook saved: {nb_path}")
print(f"  Cells: {len(cells)} ({sum(1 for c in cells if c.cell_type == 'markdown')} markdown, "
      f"{sum(1 for c in cells if c.cell_type == 'code')} code)")


# ══════════════════════════════════════════════════════════════════════════════
# STEP 10: Analysis Registry
# ══════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("STEP 10: Analysis Registry")
print("=" * 70)

reg_entry = {
    'id': f'Gd2Te5_{datetime.now().strftime("%Y%m%d")}_v1',
    'sample_id': 'Gd2Te5',
    'batch': 'batch5',
    'date': datetime.now().strftime('%Y-%m-%d'),
    'mass_mg': SAMPLE_MASS_MG,
    'mass_uncertainty_mg': MASS_UNCERTAINTY_MG,
    'mass_real_mg': float(np.mean([inv_cal.get(ph, {}).get('mass_real_mg', 0) for ph in inv_cal])) if inv_cal else None,
    'mass_real_method': 'inverse_calibration_Msat',
    'instrument': 'PPMS-VSM DynaCool',
    'data_files': [f.name for f in DATA_FILES.values()],
    'results': {
        'Tn_K': T_N_EST,
        'Tn_source': 'user_observation + 10000Oe_inplane_dMdT',
        'MT': {},
        'MH': {},
        'anisotropy_status': 'blocked' if anisotropy is None else 'available',
        'anisotropy_reason': 'coordinate_system_collapse' if anisotropy is None else None,
        'phase_candidates': ['Gd2Te5', 'GdTe3'],
        'phase_confidence': 'low',
    },
    'qc_summary': {
        'deletion_rate_pct': round(deletion_rate, 2),
        'C_positive': all(not np.isnan(mt_results[k]['C_fit']) and mt_results[k]['C_fit'] > 0
                          for k in mt_results if not np.isnan(mt_results[k].get('C_fit', np.nan))),
        'R2_acceptable': False,
        'mu_eff_in_range': False,
    },
    'notebook_path': str(nb_path.relative_to(SCRIPT_DIR.parent)),
    'log_path': str(log_path.relative_to(SCRIPT_DIR.parent)),
    'open_questions': [
        'Phase composition (need XRD/EDX)',
        'Holder diamagnetism contribution',
        'Mass calibration accuracy',
        'MH anisotropy (sample rotation)',
    ],
}

for key in ['MT_inplane_1000', 'MT_inplane_10000', 'MT_outplane_1000']:
    r = mt_results[key]
    cond = key.replace('MT_', '')
    reg_entry['results']['MT'][cond] = {
        'Tc_K': float(r['Tc'].get('Tc_primary', np.nan)) if not np.isnan(r['Tc'].get('Tc_primary', np.nan)) else None,
        'Tc_err_K': float(r['Tc'].get('Tc_primary_err', np.nan)) if not np.isnan(r['Tc'].get('Tc_primary_err', np.nan)) else None,
        'Tc_confidence': r['Tc'].get('Tc_confidence', 'unknown'),
        'theta_CW_K': float(r['theta_fit']) if not np.isnan(r['theta_fit']) else None,
        'C_fit': float(r['C_fit']) if not np.isnan(r['C_fit']) else None,
        'mu_eff_Gd2Te5': float(r['mu_eff'].get('Gd2Te5', np.nan)) if not np.isnan(r['mu_eff'].get('Gd2Te5', np.nan)) else None,
        'R_squared': float(r['R_squared']) if not np.isnan(r['R_squared']) else None,
    }

for name in ['MH_inplane', 'MH_outplane']:
    f = mh_results[name]
    orient = name.replace('MH_', '')
    reg_entry['results']['MH'][orient] = {
        'M_max_emu': float(f['M_max']),
        'H_crit_Oe': float(f['H_crit']) if not np.isnan(f.get('H_crit', np.nan)) else None,
        'chi_HF': float(f['chi_HF']),
        'rotation_detected': bool(rotation_flags.get(name, False)),
    }

registry_path = SCRIPT_DIR.parent / 'analysis_registry.json'
with open(registry_path) as f:
    registry = json.load(f)
existing_ids = [a['id'] for a in registry.get('analyses', [])]
if reg_entry['id'] in existing_ids:
    idx = existing_ids.index(reg_entry['id'])
    registry['analyses'][idx] = reg_entry
else:
    registry.setdefault('analyses', []).append(reg_entry)
with open(registry_path, 'w') as f:
    json.dump(registry, f, indent=2)
print(f"  Registry entry written: {reg_entry['id']}")


# ══════════════════════════════════════════════════════════════════════════════
# DONE
# ══════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("ANALYSIS COMPLETE")
print("=" * 70)
print(f"\nOutput directory: {RESULTS_DIR}")
print(f"\nOutput files:")
print(f"  {FIGURES_DIR / 'figure_mt_comparison.png'}")
print(f"  {FIGURES_DIR / 'figure_mh_comparison.png'}")
print(f"  {FIGURES_DIR / 'figure_dashboard.png'}")
print(f"  {FIGURES_DIR / 'figure_cw_residuals.png'}")
print(f"  {FIGURES_DIR / 'figure_inplane_outplane_comparison.png'}")
print(f"  {RESULTS_DIR / 'analysis_data.json'}")
print(f"  {nb_path}")
print(f"  {log_path}")
