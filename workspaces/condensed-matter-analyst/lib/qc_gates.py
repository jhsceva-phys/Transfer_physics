from __future__ import annotations

"""
Quality Control gates for condensed matter analysis.

Each gate function returns (passed: bool, message: str).
When passed is False, the caller should halt and request user disposition.

Unit system: CGS-emu
"""

import numpy as np


def check_mu_eff_deviation(
    fitted_mu_eff: float,
    theoretical: float = 7.937,
    tolerance: float = 0.05,
) -> tuple[bool, str]:
    """
    Check if fitted μ_eff deviates from theoretical Gd³⁺ value.

    Parameters
    ----------
    fitted_mu_eff : float
        Fitted effective magnetic moment (μB).
    theoretical : float
        Theoretical Gd³⁺ moment (μB). Default 7.937.
    tolerance : float
        Fractional tolerance. Default 0.05 (5%).

    Returns
    -------
    (passed, message) : tuple[bool, str]
    """
    if np.isnan(fitted_mu_eff):
        return False, "μ_eff is NaN — fit failed or insufficient data"

    deviation = abs(fitted_mu_eff - theoretical) / theoretical
    if deviation > tolerance:
        return False, (
            f"μ_eff deviation {deviation*100:.1f}% exceeds ±{tolerance*100:.0f}% — "
            f"fitted={fitted_mu_eff:.3f} μB, theoretical={theoretical:.3f} μB. "
            f"Possible causes: sample impurity, incorrect mass, wrong phase assumption."
        )
    return True, (
        f"μ_eff = {fitted_mu_eff:.3f} μB (deviation {deviation*100:.1f}% from "
        f"theoretical {theoretical:.3f} μB) — within tolerance"
    )


def check_curie_constant_positive(C_fit: float) -> tuple[bool, str]:
    """
    Check if Curie constant is physically reasonable (C > 0).

    Parameters
    ----------
    C_fit : float
        Fitted Curie constant (emu·K/Oe).

    Returns
    -------
    (passed, message) : tuple[bool, str]
    """
    if np.isnan(C_fit):
        return False, "Curie constant C is NaN — CW fit failed"

    if C_fit <= 0:
        return False, (
            f"Curie constant C = {C_fit:.4e} ≤ 0 — physically unreasonable. "
            f"This indicates a systematic error in background subtraction or "
            f"data processing. Analysis terminated."
        )
    return True, f"Curie constant C = {C_fit:.4e} emu·K/Oe — positive, physically reasonable"


def check_fit_quality(
    R_squared: float,
    threshold: float = 0.95,
) -> tuple[bool, str]:
    """
    Check if fit R² meets quality threshold.

    Parameters
    ----------
    R_squared : float
        Coefficient of determination from fit.
    threshold : float
        Minimum acceptable R². Default 0.95.

    Returns
    -------
    (passed, message) : tuple[bool, str]
    """
    if np.isnan(R_squared):
        return False, "R² is NaN — fit quality cannot be assessed"

    if R_squared < threshold:
        return False, (
            f"Fit R² = {R_squared:.4f} < {threshold:.2f} — insufficient quality. "
            f"Results should not be used for quantitative conclusions."
        )
    return True, f"Fit R² = {R_squared:.4f} ≥ {threshold:.2f} — acceptable quality"


def check_data_sufficiency(
    n_data: int,
    n_params: int,
    min_ratio: float = 5,
) -> tuple[bool, str]:
    """
    Check if data points are sufficient for fitting.

    Parameters
    ----------
    n_data : int
        Number of data points used in fit.
    n_params : int
        Number of free parameters in the model.
    min_ratio : float
        Minimum n_data / n_params ratio. Default 5.

    Returns
    -------
    (passed, message) : tuple[bool, str]
    """
    if n_params <= 0:
        return False, f"Invalid n_params = {n_params}"

    ratio = n_data / n_params
    if ratio < min_ratio:
        return False, (
            f"Data sufficiency: N={n_data} / params={n_params} = {ratio:.1f} < {min_ratio:.0f} — "
            f"overfitting risk. Need at least {int(n_params * min_ratio)} points."
        )
    return True, (
        f"Data sufficiency: N={n_data} / params={n_params} = {ratio:.1f} ≥ {min_ratio:.0f} — OK"
    )


def check_background_ratio(
    bg_signal: np.ndarray,
    raw_signal: np.ndarray,
    threshold: float = 0.30,
) -> tuple[bool, str]:
    """
    Check if background ratio exceeds threshold.

    Parameters
    ----------
    bg_signal : array-like
        Background signal values.
    raw_signal : array-like
        Raw signal values.
    threshold : float
        Maximum acceptable mean|bg| / mean|raw| ratio. Default 0.30 (30%).

    Returns
    -------
    (passed, message) : tuple[bool, str]
    """
    bg = np.asarray(bg_signal, dtype=float)
    raw = np.asarray(raw_signal, dtype=float)

    mean_bg = np.mean(np.abs(bg))
    mean_raw = np.mean(np.abs(raw))
    ratio = mean_bg / (mean_raw + 1e-30)

    if ratio > threshold:
        return False, (
            f"Background ratio {ratio*100:.1f}% > {threshold*100:.0f}% — "
            f"high background contamination. Mean|bg|={mean_bg:.4e}, Mean|raw|={mean_raw:.4e}. "
            f"Review background subtraction parameters."
        )
    return True, (
        f"Background ratio {ratio*100:.1f}% ≤ {threshold*100:.0f}% — acceptable"
    )


def check_column_ambiguity(
    columns: list[str],
    expected_columns: list[str],
) -> tuple[bool, str]:
    """
    Check if column names match expected format.

    Parameters
    ----------
    columns : list[str]
        Actual column names from the data file.
    expected_columns : list[str]
        Expected canonical column names.

    Returns
    -------
    (passed, message) : tuple[bool, str]
    """
    missing = [c for c in expected_columns if c not in columns]
    extra = [c for c in columns if c not in expected_columns]

    if missing:
        return False, (
            f"Column ambiguity — missing expected columns: {missing}. "
            f"Available: {columns}. Manual column mapping required."
        )

    if extra:
        return True, (
            f"Column check passed. Extra columns present (ignored): {extra}"
        )

    return True, "Column check passed — all expected columns present"


def check_deletion_rate(
    n_raw: int,
    n_clean: int,
    threshold: float = 0.10,
) -> tuple[bool, str]:
    """
    Check if deletion rate exceeds threshold.

    Parameters
    ----------
    n_raw : int
        Number of raw data points.
    n_clean : int
        Number of cleaned data points.
    threshold : float
        Maximum acceptable deletion fraction. Default 0.10 (10%).

    Returns
    -------
    (passed, message) : tuple[bool, str]
    """
    if n_raw <= 0:
        return False, "n_raw = 0 — no data points"

    deletion_rate = (n_raw - n_clean) / n_raw
    n_removed = n_raw - n_clean

    if deletion_rate > threshold:
        return False, (
            f"Deletion rate {deletion_rate*100:.1f}% > {threshold*100:.0f}% — "
            f"{n_removed} of {n_raw} points removed. "
            f"Review cleaning parameters or consider 'none' method."
        )
    return True, (
        f"Deletion rate {deletion_rate*100:.1f}% ≤ {threshold*100:.0f}% — "
        f"{n_removed} of {n_raw} points removed"
    )
