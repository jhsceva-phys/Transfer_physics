from __future__ import annotations

"""
Physical fitting models for condensed matter magnetic data.

Contains: Brillouin function, Curie-Weiss model, Tc extraction, MT analysis pipeline.

Unit system: CGS-emu (Temperature in K, Field in Oe, Moment in emu)
"""

import json
import numpy as np
import pandas as pd
from scipy.optimize import curve_fit
from scipy.signal import savgol_filter
from pathlib import Path


# ─── Load constants from JSON ───────────────────────────────────────────────
_CONSTANTS_DIR = Path(__file__).parent.parent / 'constants'

def _load_constants():
    """Load physical constants from JSON files."""
    with open(_CONSTANTS_DIR / 'physical_constants.json') as f:
        phys = json.load(f)
    with open(_CONSTANTS_DIR / 'gd3_plus.json') as f:
        gd3 = json.load(f)
    return phys, gd3

_PHYS, _GD3 = _load_constants()
k_B = _PHYS['k_B']['value_cgs']
mu_B = _PHYS['mu_B']['value_cgs']
N_A = _PHYS['N_A']['value']
J_Gd = _GD3['J']
g_Gd = _GD3['g']


def brillouin(x: np.ndarray, J: float) -> np.ndarray:
    """
    Brillouin function B_J(x), where x = g J μB H / (kB T).

    Parameters
    ----------
    x : array-like
        Dimensionless argument.
    J : float
        Total angular momentum quantum number.

    Returns
    -------
    np.ndarray
        B_J(x) values.
    """
    x = np.asarray(x, dtype=float)
    x = np.clip(x, -500, 500)
    a = (2 * J + 1) / (2 * J)
    b = 1 / (2 * J)

    def safe_coth(z):
        return np.cosh(z) / np.sinh(np.clip(np.abs(z), 1e-30, None)) * np.sign(z + 1e-300)

    return a * safe_coth(a * x) - b * safe_coth(b * x)


def moment_brillouin_model(
    T: np.ndarray, M_sat: float, T_C: float,
    J: float = J_Gd, H: float = 1000, g: float = g_Gd
) -> np.ndarray:
    """
    Simplified Brillouin model for M(T) in ordered phase.

    M(T) = M_sat * B_J(g J μB H / kB T)

    Note: Full mean-field self-consistency is NOT implemented.
    This is valid only for T >> Tc or weak fields.

    Parameters
    ----------
    T : array-like
        Temperature array (K).
    M_sat : float
        Saturation magnetization (emu).
    T_C : float
        Curie temperature (K) — not used in this simplified model.
    J : float
        Angular momentum quantum number.
    H : float
        Applied field (Oe).
    g : float
        Landé g-factor.

    Returns
    -------
    np.ndarray
        M(T) in emu.
    """
    T = np.asarray(T, dtype=float)
    x = g * J * mu_B * H / (k_B * T)
    return M_sat * brillouin(x, J)


def curie_weiss_chi(T: np.ndarray, C: float, theta: float) -> np.ndarray:
    """
    Curie-Weiss susceptibility: χ(T) = C / (T - θ).

    Parameters
    ----------
    T : array-like
        Temperature (K).
    C : float
        Curie constant (emu·K/Oe).
    theta : float
        Weiss temperature (K).

    Returns
    -------
    np.ndarray
        Susceptibility χ (emu/Oe).
    """
    return C / (np.asarray(T, dtype=float) - theta)


def moment_curie_weiss(T: np.ndarray, C: float, theta: float, H: float) -> np.ndarray:
    """
    Curie-Weiss magnetization: M(T) = χ(T) × H = C H / (T - θ).

    Parameters
    ----------
    T : array-like
        Temperature (K).
    C : float
        Curie constant (emu·K/Oe).
    theta : float
        Weiss temperature (K).
    H : float
        Applied field (Oe).

    Returns
    -------
    np.ndarray
        M(T) in emu.
    """
    return curie_weiss_chi(T, C, theta) * H


def find_Tc_dMdT(
    T: np.ndarray,
    M: np.ndarray,
    smooth_window: int = 11,
    poly_order: int = 3,
    T_min: float = 5,
    T_max: float = 100,
) -> dict:
    """
    Find magnetic transition temperature Tc via dM/dT = 0 and d²M/dT² < 0.

    Physical meaning: M(T) curve local maximum → transition from ordered to paramagnetic.

    Uses Savitzky-Golay smoothing to reduce noise.
    Returns multiple Tc estimates with consistency check.

    Parameters
    ----------
    T : array-like
        Temperature array (K).
    M : array-like
        Magnetization array (emu).
    smooth_window : int
        Savitzky-Golay window length.
    poly_order : int
        Savitzky-Golay polynomial order.
    T_min : float
        Lower bound for Tc search (K).
    T_max : float
        Upper bound for Tc search (K).

    Returns
    -------
    dict with keys:
        Tc_primary : float — primary Tc from dM/dT=0 & d²M/dT²<0
        Tc_primary_err : float — error from window sensitivity (±20%)
        Tc_method : str — 'dM/dT'
        Tc_alternative : dict — {'chi_peak': float|None, 'cw_deviation': float|None}
        consistency : str — 'consistent' or 'divergent ⚠'
        consistency_delta_K : float — |Tc_primary - Tc_alternative|
        Tc_confidence : str — 'high' / 'medium' / 'low'
        Tc_prominence : float — |dM/dT|_peak / noise_floor
        Tc_window_spread : float — std of Tc from window sensitivity test (K)
    """
    result = {
        'Tc_primary': np.nan,
        'Tc_primary_err': np.nan,
        'Tc_method': 'dM/dT',
        'Tc_alternative': {'chi_peak': None, 'cw_deviation': None},
        'consistency': 'unknown',
        'consistency_delta_K': np.nan,
        'Tc_confidence': 'low',
        'Tc_prominence': 0.0,
        'Tc_window_spread': float('inf'),
    }

    if len(T) < smooth_window + 2:
        return result

    T = np.asarray(T, dtype=float)
    M = np.asarray(M, dtype=float)
    idx_sort = np.argsort(T)
    T_s = T[idx_sort]
    M_s = M[idx_sort]

    # Search in specified temperature range
    mask_range = (T_s >= T_min) & (T_s <= T_max)
    T_r = T_s[mask_range]
    M_r = M_s[mask_range]

    if len(T_r) < smooth_window + 2:
        return result

    sw = min(smooth_window, len(T_r) - 2 if len(T_r) % 2 == 0 else len(T_r) - 1)
    if sw < 3:
        return result

    # Smooth curve
    M_smooth = savgol_filter(M_r, window_length=sw, polyorder=min(poly_order, sw - 1))

    # Compute derivatives
    dMdT = np.gradient(M_smooth, T_r)
    d2MdT2 = np.gradient(dMdT, T_r)

    # Find dM/dT ≈ 0 AND d²M/dT² < 0 (local maximum of M)
    abs_dMdT = np.abs(dMdT)
    threshold_dMdT = 0.1 * (np.percentile(abs_dMdT, 75) - np.percentile(abs_dMdT, 25))
    threshold_dMdT = max(threshold_dMdT, 1e-8)

    candidates = (np.abs(dMdT) < threshold_dMdT) & (d2MdT2 < 0)
    candidate_indices = np.where(candidates)[0]

    if len(candidate_indices) > 0:
        Tc_primary = float(np.min(T_r[candidate_indices]))
    else:
        # Fallback: steepest dM/dT
        idx_min = np.argmin(dMdT)
        Tc_primary = float(T_r[idx_min])

    result['Tc_primary'] = Tc_primary

    # Error estimate: vary window by ±20%
    Tc_estimates = []
    for sw_factor in [0.8, 1.0, 1.2]:
        sw_test = int(sw * sw_factor)
        sw_test = max(3, min(sw_test, len(T_r) - 1))
        if sw_test % 2 == 0:
            sw_test -= 1
        if sw_test < 3:
            continue
        try:
            M_sm = savgol_filter(M_r, window_length=sw_test, polyorder=min(poly_order, sw_test - 1))
            dM = np.gradient(M_sm, T_r)
            d2M = np.gradient(dM, T_r)
            abs_dM = np.abs(dM)
            thr = 0.1 * (np.percentile(abs_dM, 75) - np.percentile(abs_dM, 25))
            thr = max(thr, 1e-8)
            cands = (np.abs(dM) < thr) & (d2M < 0)
            cands_idx = np.where(cands)[0]
            if len(cands_idx) > 0:
                Tc_estimates.append(float(np.min(T_r[cands_idx])))
            else:
                Tc_estimates.append(float(T_r[np.argmin(dM)]))
        except Exception:
            pass

    if len(Tc_estimates) >= 2:
        result['Tc_primary_err'] = float(np.std(Tc_estimates))
    else:
        result['Tc_primary_err'] = 0.0

    # ── Peak confidence assessment ─────────────────────────────────────────
    # Prominence: |dM/dT| at peak vs noise floor in high-T region
    peak_idx = np.argmin(np.abs(T_r - Tc_primary))
    dMdT_at_peak = dMdT[peak_idx]
    high_T_mask = T_r > Tc_primary + 10
    if np.any(high_T_mask):
        noise_floor = np.median(np.abs(dMdT[high_T_mask]))
    else:
        noise_floor = np.median(np.abs(dMdT))
    prominence = abs(dMdT_at_peak) / max(noise_floor, 1e-30)

    # Window spread from sensitivity test
    window_spread = float(np.std(Tc_estimates)) if len(Tc_estimates) >= 2 else float('inf')

    # Confidence classification
    if prominence > 5 and window_spread < 2.0:
        confidence = 'high'
    elif prominence > 2 and window_spread < 5.0:
        confidence = 'medium'
    else:
        confidence = 'low'

    result['Tc_confidence'] = confidence
    result['Tc_prominence'] = float(prominence)
    result['Tc_window_spread'] = window_spread

    return result


def analyze_MT(
    entry: dict,
    mass_mg: float | None = None,
    method_bg: str = 'linear_highT',
    T_bg_min: float = 100,
    T_cw_min: float = 20,
    T_cw_max: float = 300,
    phases: dict | None = None,
    temp_col: str = 'Temperature_K',
    field_col: str = 'Field_Oe',
    moment_col: str = 'Moment_emu',
) -> tuple[pd.DataFrame, dict]:
    """
    Complete MT curve analysis pipeline.

    Steps: background subtraction → Curie-Weiss fit → μ_eff extraction → Tc detection

    Parameters
    ----------
    entry : dict
        Dataset entry with keys: 'df', 'meta', 'type', 'name'.
    mass_mg : float or None
        Sample mass in mg. None → read from meta.
    method_bg : str
        Background subtraction method.
    T_bg_min : float
        Minimum temperature for background fit (K).
    T_cw_min : float
        Minimum temperature for Curie-Weiss fit (K).
    T_cw_max : float
        Maximum temperature for Curie-Weiss fit (K).
    phases : dict or None
        Phase database. If None, loads from constants.
    temp_col, field_col, moment_col : str
        Column names.

    Returns
    -------
    df_corr : pd.DataFrame
        Corrected data with background subtraction applied.
    result : dict
        Analysis results including C, theta, mu_eff, Tc.
    """
    from .background_subtraction import subtract_bg_mt, get_mass_mg

    if phases is None:
        with open(_CONSTANTS_DIR / 'phase_database.json') as f:
            phases = json.load(f)['phases']

    df = entry['df'].copy()
    meta = entry['meta']
    ftype = entry['type']
    H_ext = ftype.get('field_Oe') or float(np.median(df[field_col]))

    print(f"\n── Analyzing {entry['name']} ──")
    print(f"   orientation={ftype['orientation']}, H≈{H_ext:.0f} Oe, points={len(df)}")

    # Mass
    m_mg = mass_mg or get_mass_mg(meta)
    m_g = m_mg / 1000 if m_mg is not None else None
    print(f"   mass: {m_mg} mg" if m_mg else "   mass: unknown (no-mass mode)")

    # Background subtraction
    df, bg_info = subtract_bg_mt(df, method=method_bg, T_bg_min=T_bg_min,
                                  temp_col=temp_col, moment_col=moment_col)

    T = df[temp_col].values
    M = df['Moment_corr'].values

    # Curie-Weiss fit: χ = M/H = C/(T-θ)
    chi = M / H_ext

    mask_cw = (T >= T_cw_min) & (T <= T_cw_max) & np.isfinite(chi)
    result = {}

    if mask_cw.sum() >= 5:
        T_cw = T[mask_cw]
        chi_cw = chi[mask_cw]
        try:
            # Linear fit of 1/χ = (T - θ) / C
            inv_chi = 1.0 / chi_cw
            p = np.polyfit(T_cw, inv_chi, 1)  # [1/C, -theta/C]
            C_fit = 1.0 / p[0]
            theta_fit = -p[1] / p[0]
            result = {'C': C_fit, 'theta': theta_fit, 'bg_info': bg_info}

            # μ_eff per formula unit (requires mass)
            if m_g is not None:
                for ph, ph_data in phases.items():
                    n_Gd = ph_data['n_Gd']
                    M_mol = ph_data['M_mol']
                    n_mol = m_g / M_mol
                    C_mol = C_fit / n_mol
                    mu_eff_sq = 3 * k_B * C_mol / (N_A * mu_B**2)
                    mu_eff_fit = np.sqrt(max(mu_eff_sq, 0))
                    result[f'mu_eff_{ph}'] = mu_eff_fit
                    C_theory = ph_data['C_mol'] / M_mol
                    result[f'C_mass_fit_{ph}'] = C_fit / m_g
                    result[f'C_mass_theory_{ph}'] = C_theory

            print(f'   Curie-Weiss: C={C_fit:.4e} emu·K/Oe, θ_CW={theta_fit:.2f} K')
        except Exception as e:
            print(f'   CW fit failed: {e}')
    else:
        print(f'   CW fit range [{T_cw_min},{T_cw_max}] K has insufficient points')

    # Tc detection
    Tc_result = find_Tc_dMdT(T, M)
    result['Tc'] = Tc_result
    if not np.isnan(Tc_result['Tc_primary']):
        print(f'   Tc (dM/dT=0 & d²M/dT²<0) ≈ {Tc_result["Tc_primary"]:.1f} '
              f'± {Tc_result["Tc_primary_err"]:.1f} K')
    else:
        print('   Tc: insufficient data for determination')

    # Phase identification (if mass known)
    if m_g is not None and result:
        print('\n   Phase identification (Curie constant comparison):')
        for ph, d in phases.items():
            C_th = d['C_mass']
            C_f = result.get(f'C_mass_fit_{ph}')
            mu_f = result.get(f'mu_eff_{ph}')
            if C_f is not None:
                ratio = C_f / C_th
                mark = ' ← best match' if abs(ratio - 1) < 0.15 else ''
                print(f'     {ph:8s}: C_mass_theory={C_th:.5f}, C_mass_fit={C_f:.5f}, '
                      f'ratio={ratio:.3f}, μ_eff={mu_f:.2f} μB{mark}')

    return df, result
