from __future__ import annotations

"""
Background subtraction module for PPMS-VSM data.

Provides methods for MT and MH curve background subtraction.

Unit system: CGS-emu (Temperature in K, Field in Oe, Moment in emu)
"""

import numpy as np
import pandas as pd


def get_mass_mg(meta: dict, global_override: float | None = None) -> float | None:
    """
    Return sample mass in mg with priority: global_override > file header > None.

    Parameters
    ----------
    meta : dict
        Metadata from parse_vsm_dat().
    global_override : float or None
        User-specified mass override in mg.

    Returns
    -------
    float or None
        Sample mass in mg, or None if unavailable.
    """
    if global_override is not None:
        return float(global_override)
    if meta.get('sample_mass_mg') is not None:
        return float(meta['sample_mass_mg'])
    return None


def subtract_bg_mt(
    df: pd.DataFrame,
    method: str = 'linear_highT',
    T_bg_min: float = 100,
    bg_df: pd.DataFrame | None = None,
    temp_col: str = 'Temperature_K',
    moment_col: str = 'Moment_emu',
) -> tuple[pd.DataFrame, dict]:
    """
    MT curve background subtraction.

    Methods
    -------
    'linear_highT':
        Fit M = A/T + B in paramagnetic region (T > T_bg_min).
        Subtract constant offset B only (preserve real A/T paramagnetic signal).
        M_corr = M - B

    'file':
        Interpolate background measurement at same temperatures.
        Requires bg_df parameter.

    'none':
        No subtraction.

    Parameters
    ----------
    df : pd.DataFrame
        Data with temperature and moment columns.
    method : str
        Background method: 'linear_highT', 'file', or 'none'.
    T_bg_min : float
        Minimum temperature for high-T fit region (K).
    bg_df : pd.DataFrame or None
        Background measurement data (for 'file' method).
    temp_col : str
        Temperature column name.
    moment_col : str
        Moment column name.

    Returns
    -------
    df_out : pd.DataFrame
        Copy with added 'Moment_bg' and 'Moment_corr' columns.
    info : dict
        Background subtraction parameters and fit results.
    """
    df = df.copy().sort_values(temp_col).reset_index(drop=True)
    T = df[temp_col].values
    M = df[moment_col].values

    if method == 'none':
        df['Moment_bg'] = 0.0
        df['Moment_corr'] = M
        return df, {}

    elif method == 'linear_highT':
        mask = T >= T_bg_min
        if mask.sum() < 3:
            print(f'⚠ T ≥ {T_bg_min} K has insufficient data points, skipping background fit.')
            df['Moment_bg'] = 0.0
            df['Moment_corr'] = M
            return df, {}

        # Fit M = A/T + B (paramagnetic + constant offset)
        inv_T = 1.0 / T[mask]
        coeffs = np.polyfit(inv_T, M[mask], 1)  # [A, B]
        A_fit, B_fit = coeffs
        # Constant background B (T-independent offset from diamagnetism/error)
        df['Moment_bg'] = B_fit
        df['Moment_corr'] = M - B_fit
        info = {
            'method': 'linear_highT',
            'A': A_fit,
            'B': B_fit,
            'T_bg_min': T_bg_min,
            'bg_ratio': abs(B_fit) / (np.mean(np.abs(M)) + 1e-30),
        }
        print(f'  MT background: M = {A_fit:.4e}/T + {B_fit:.4e}  '
              f'(constant offset B = {B_fit:.4e} emu subtracted)')
        return df, info

    elif method == 'file' and bg_df is not None:
        from scipy.interpolate import interp1d
        bg_sorted = bg_df.sort_values(temp_col)
        f_interp = interp1d(
            bg_sorted[temp_col].values,
            bg_sorted[moment_col].values,
            kind='linear', fill_value='extrapolate'
        )
        M_bg = f_interp(T)
        df['Moment_bg'] = M_bg
        df['Moment_corr'] = M - M_bg
        info = {'method': 'file', 'bg_ratio': np.mean(np.abs(M_bg)) / (np.mean(np.abs(M)) + 1e-30)}
        return df, info

    else:
        df['Moment_bg'] = 0.0
        df['Moment_corr'] = M
        return df, {}


def subtract_bg_mh(
    df: pd.DataFrame,
    method: str = 'linear_highH',
    H_bg_min: float = 50000,
    field_col: str = 'Field_Oe',
    moment_col: str = 'Moment_emu',
) -> tuple[pd.DataFrame, dict]:
    """
    MH curve background subtraction.

    Methods
    -------
    'linear_highH':
        Fit M = χ_bg × H + offset in high-field region (|H| > H_bg_min).
        Subtract linear slope: M_corr = M - χ_bg × H

    'none':
        No subtraction.

    WARNING: For AFM materials, high-field linear subtraction removes the
    intrinsic AFM susceptibility. Use 'none' or file-based subtraction instead.

    Parameters
    ----------
    df : pd.DataFrame
        Data with field and moment columns.
    method : str
        Background method: 'linear_highH' or 'none'.
    H_bg_min : float
        Minimum |H| for high-field fit region (Oe).
    field_col : str
        Magnetic field column name.
    moment_col : str
        Moment column name.

    Returns
    -------
    df_out : pd.DataFrame
        Copy with added 'Moment_bg' and 'Moment_corr' columns.
    info : dict
        Background subtraction parameters (includes chi_bg).
    """
    df = df.copy().sort_values(field_col).reset_index(drop=True)
    H = df[field_col].values
    M = df[moment_col].values

    if method == 'none':
        df['Moment_bg'] = 0.0
        df['Moment_corr'] = M
        return df, {}

    elif method == 'linear_highH':
        mask = np.abs(H) >= H_bg_min
        if mask.sum() < 4:
            print(f'⚠ |H| ≥ {H_bg_min} Oe has insufficient data points ({mask.sum()}), '
                  f'skipping background fit. Reduce H_bg_min.')
            df['Moment_bg'] = 0.0
            df['Moment_corr'] = M
            return df, {}

        # M = chi_bg * H + offset at high field (post-saturation)
        coeffs = np.polyfit(H[mask], M[mask], 1)
        chi_bg, offset = coeffs
        M_bg = chi_bg * H + offset
        df['Moment_bg'] = M_bg
        df['Moment_corr'] = M - M_bg
        info = {
            'method': 'linear_highH',
            'chi_bg': chi_bg,
            'offset': offset,
            'H_bg_min': H_bg_min,
            'bg_ratio': np.mean(np.abs(M_bg)) / (np.mean(np.abs(M)) + 1e-30),
        }
        print(f'  MH background slope χ_bg = {chi_bg:.4e} emu/Oe '
              f'(offset={offset:.4e} emu)')
        return df, info

    else:
        df['Moment_bg'] = 0.0
        df['Moment_corr'] = M
        return df, {}
