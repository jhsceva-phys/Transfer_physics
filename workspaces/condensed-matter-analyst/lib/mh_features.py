from __future__ import annotations

"""
MH curve feature extraction for AFM/metamagnetic materials.

Extracts: virgin curve, dM/dH, critical field, high-field susceptibility, saturation check.

Unit system: CGS-emu (Field in Oe, Moment in emu)
"""

import numpy as np


def extract_MH_features_afm(H: np.ndarray, M: np.ndarray) -> dict:
    """
    Extract features from MH curve for AFM/metamagnetic materials.

    Based on dM/dH derivative analysis for phase transition and saturation detection.

    Parameters
    ----------
    H : array-like
        Magnetic field array (Oe).
    M : array-like
        Magnetization array (emu).

    Returns
    -------
    dict with keys:
        H_virgin : np.ndarray — virgin curve field values
        M_virgin : np.ndarray — virgin curve moment values
        dMdH_virgin : np.ndarray — derivative of virgin curve
        H_crit : float — critical field (max dM/dH above 5000 Oe), or NaN
        M_max : float — maximum magnetization
        chi_HF : float — high-field susceptibility, or NaN
        M_extrap : float — extrapolated intercept, or NaN
        is_saturated : bool — whether saturation is reached
    """
    H = np.asarray(H, dtype=float)
    M = np.asarray(M, dtype=float)
    valid = np.isfinite(H) & np.isfinite(M)
    H = H[valid]
    M = M[valid]

    # 1. Separate virgin curve (first ascending branch to maximum field)
    max_H_idx = np.argmax(H)
    H_virgin = H[:max_H_idx + 1]
    M_virgin = M[:max_H_idx + 1]

    # 2. Compute dM/dH (for spin-flop or domain wall motion critical field)
    dMdH_virgin = np.gradient(M_virgin, H_virgin)

    # Find critical field: max dM/dH above 5000 Oe
    search_mask = H_virgin > 5000
    if np.any(search_mask):
        H_search = H_virgin[search_mask]
        dMdH_search = dMdH_virgin[search_mask]
        idx_crit = np.argmax(dMdH_search)
        H_crit = H_search[idx_crit]
    else:
        H_crit = np.nan

    # 3. Check saturation (high-field region)
    top_mask = H >= np.percentile(H, 90)
    H_top = H[top_mask]
    M_top = M[top_mask]

    if len(H_top) > 5:
        slope, intercept = np.polyfit(H_top, M_top, 1)
        chi_HF = slope
        M_extrap = intercept
        is_saturated = abs(chi_HF) < 1e-8
    else:
        chi_HF = np.nan
        M_extrap = np.nan
        is_saturated = False

    M_max = np.max(M)

    # 4. M vs 1/H² extrapolation for saturation moment
    # Use only the top 10% of H values (highest fields) for cleaner extrapolation
    H_90pct = np.percentile(H, 90)
    hf_mask = H >= H_90pct
    M_sat_extrap = np.nan
    M_sat_extrap_err = np.nan
    if np.sum(hf_mask) >= 5:
        H_hf = H[hf_mask]
        M_hf = M[hf_mask]
        inv_H2 = 1.0 / H_hf**2
        # Linear fit: M = M_sat - a/H² → M vs 1/H² gives intercept = M_sat
        try:
            coeffs = np.polyfit(inv_H2, M_hf, 1)
            M_sat_candidate = float(coeffs[1])  # y-intercept
            # Sanity check: extrapolation should not exceed 1.5x M_max at highest field
            M_at_Hmax = M_hf[np.argmax(H_hf)]
            if M_sat_candidate > 0 and M_sat_candidate < 1.5 * M_max:
                M_sat_extrap = M_sat_candidate
                M_fit = np.polyval(coeffs, inv_H2)
                residuals = M_hf - M_fit
                M_sat_extrap_err = float(np.std(residuals))
        except Exception:
            pass

    return {
        'H_virgin': H_virgin,
        'M_virgin': M_virgin,
        'dMdH_virgin': dMdH_virgin,
        'H_crit': H_crit,
        'M_max': M_max,
        'chi_HF': chi_HF,
        'M_extrap': M_extrap,
        'is_saturated': is_saturated,
        'M_sat_extrap': M_sat_extrap,
        'M_sat_extrap_err': M_sat_extrap_err,
    }
