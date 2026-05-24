from __future__ import annotations

"""
Data cleaning module for PPMS-VSM data.

Implements the two-phase cleaning protocol:
  1. flag_anomalies() — mark anomalies without deleting (adds 'flag' column)
  2. apply_cleaning() — execute approved cleaning with audit trail

Unit system: CGS-emu (Temperature in K, Field in Oe, Moment in emu)
"""

import numpy as np
import pandas as pd
from datetime import datetime


def flag_anomalies(
    df: pd.DataFrame,
    target_col: str = 'Moment_emu',
    temp_col: str = 'Temperature_K',
    step_tolerance_K: float = 0.5,
    outlier_sigma: float = 5.0,
    window_multiplier: int = 8,
    min_window: int = 20,
) -> pd.DataFrame:
    """
    Flag anomalous data points without deleting them.

    Uses local sliding-window standard deviation for outlier detection,
    avoiding false positives near phase transitions where the physical
    signal changes rapidly.

    Flag priority (higher priority overwrites lower):
        NaN > transient > T_jump > outlier > clean

    Parameters
    ----------
    df : pd.DataFrame
        Input data. Will not be modified (returns a copy).
    target_col : str
        Column name for the physical quantity to check (default: 'Moment_emu').
    temp_col : str
        Column name for temperature (default: 'Temperature_K').
    step_tolerance_K : float
        Maximum allowed temperature jump between consecutive points (K).
        Points with |ΔT| > step_tolerance_K are flagged as 'T_jump'.
    outlier_sigma : float
        Number of local standard deviations for outlier detection.
        Points with |z-score| > outlier_sigma are flagged as 'outlier'.
    window_multiplier : int
        Sliding window size = median_step * window_multiplier (in points).
    min_window : int
        Minimum window size for continuous scans (prevents too-small windows).

    Returns
    -------
    pd.DataFrame
        Copy of input with added 'flag' column containing:
        'clean', 'NaN', 'transient', 'T_jump', 'outlier', 'user_mask'
    """
    df = df.copy()
    df['flag'] = 'clean'

    if target_col not in df.columns:
        print(f"⚠ Column '{target_col}' not found, returning without flagging.")
        return df

    M = df[target_col]

    # ── Flag NaN / Inf ───────────────────────────────────────────────────────
    df.loc[M.isna() | np.isinf(M), 'flag'] = 'NaN'

    # ── Flag transient (first 2 points of each measurement sequence) ─────────
    # Only flag if not already NaN
    mask_transient = df.index[:2]
    for idx in mask_transient:
        if df.loc[idx, 'flag'] == 'clean':
            df.loc[idx, 'flag'] = 'transient'

    # ── Flag temperature jumps ───────────────────────────────────────────────
    if temp_col in df.columns:
        T = df[temp_col].values
        T_diff = pd.Series(np.abs(np.diff(T, prepend=T[0])), index=df.index)
        mask_tjump = (T_diff > step_tolerance_K) & (df['flag'] == 'clean')
        df.loc[mask_tjump, 'flag'] = 'T_jump'

    # ── Flag outliers using local sliding-window σ ───────────────────────────
    if temp_col in df.columns:
        T = df[temp_col].values
        dT = np.abs(np.diff(T))
        positive_dT = dT[dT > 0]
        if len(positive_dT) > 0:
            median_step_K = np.median(positive_dT)
            # Convert step in K to step in points: ~1 point per median_step_K
            # But we need window in points, so estimate points per K
            points_per_K = max(1.0 / (median_step_K + 1e-9), 1.0)
            window_pts = max(int(points_per_K * window_multiplier * median_step_K), min_window)
        else:
            window_pts = min_window
    else:
        window_pts = min_window

    # Cap window at 1/4 of data length
    window_pts = min(window_pts, max(len(df) // 4, 3))

    if window_pts >= 3 and len(df) >= window_pts:
        # Local rolling statistics (center=True, min_periods=3)
        local_std = M.rolling(window_pts, center=True, min_periods=3).std()
        local_mean = M.rolling(window_pts, center=True, min_periods=3).mean()
        z_score = (M - local_mean) / (local_std + 1e-40)

        mask_outlier = (z_score.abs() > outlier_sigma) & (df['flag'] == 'clean')
        df.loc[mask_outlier, 'flag'] = 'outlier'

    return df


def apply_cleaning(
    df: pd.DataFrame,
    approved_flags: list[str] | None = None,
    audit_path: str | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Execute cleaning by removing rows with specified flags.

    Parameters
    ----------
    df : pd.DataFrame
        Data with 'flag' column (from flag_anomalies()).
    approved_flags : list[str] or None
        Flag values to remove. Default: ['NaN', 'T_jump', 'outlier', 'transient']
    audit_path : str or None
        Path to write cleaning_audit.csv. If None, audit is not written to file.

    Returns
    -------
    df_clean : pd.DataFrame
        Filtered data with 'flag' column removed, original row indices preserved.
    audit_df : pd.DataFrame
        Audit record of all removed rows.
    """
    if approved_flags is None:
        approved_flags = ['NaN', 'T_jump', 'outlier', 'transient']

    # Build audit record for removed rows
    removed_mask = df['flag'].isin(approved_flags)
    audit_rows = df[removed_mask].copy()
    audit_rows['action'] = 'removed'
    audit_rows['reason'] = audit_rows['flag']
    audit_rows['timestamp'] = datetime.now().isoformat()
    audit_rows['operator'] = 'AI'

    # Keep clean rows
    df_clean = df[~removed_mask].copy()
    if 'flag' in df_clean.columns:
        df_clean = df_clean.drop(columns=['flag'])

    # Write audit file if path provided
    if audit_path and len(audit_rows) > 0:
        audit_cols = ['timestamp', 'operator', 'action', 'reason']
        extra_cols = [c for c in audit_rows.columns if c not in audit_cols]
        audit_export = audit_rows[audit_cols + extra_cols]
        audit_export.to_csv(audit_path, index=True, index_label='original_row_index')

    return df_clean, audit_rows


def get_cleaning_stats(df_flagged: pd.DataFrame) -> dict:
    """
    Generate cleaning statistics from flagged DataFrame.

    Parameters
    ----------
    df_flagged : pd.DataFrame
        Data with 'flag' column.

    Returns
    -------
    dict with keys:
        total_points: int
        flag_counts: dict mapping flag type to count
        flag_percentages: dict mapping flag type to percentage
        deletion_rate: float (percentage of non-clean points)
    """
    total = len(df_flagged)
    flag_counts = df_flagged['flag'].value_counts().to_dict()
    flag_percentages = {k: 100 * v / total for k, v in flag_counts.items()}
    n_clean = flag_counts.get('clean', 0)
    deletion_rate = 100 * (total - n_clean) / total if total > 0 else 0

    return {
        'total_points': total,
        'flag_counts': flag_counts,
        'flag_percentages': flag_percentages,
        'deletion_rate': deletion_rate,
    }
