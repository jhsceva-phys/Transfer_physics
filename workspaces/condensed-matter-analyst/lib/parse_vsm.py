from __future__ import annotations

"""
PPMS-VSM .dat file parser.

Parses Quantum Design PPMS-VSM .dat files into pandas DataFrames.
Handles multiple firmware versions via HEADER_VARIANTS mapping.

Unit system: CGS-emu (Temperature in K, Field in Oe, Moment in emu)
"""

from io import StringIO
from pathlib import Path

import numpy as np
import pandas as pd


# ─── Canonical column names (used internally by all downstream modules) ─────
CANONICAL = {
    'temperature': 'Temperature_K',
    'field':       'Field_Oe',
    'moment':      'Moment_emu',
    'moment_err':  'Moment_err_emu',
    'mass':        'Mass_g',
    'timestamp':   'Timestamp_s',
}

# ─── Header variants: original column name → canonical name ─────────────────
# Key: firmware version identifier
# Value: dict mapping original column names to canonical names
# 'unknown': triggers Step 0 pause for manual column confirmation
HEADER_VARIANTS = {
    'DynaCool_1.4.x': {
        'Temperature (K)':      CANONICAL['temperature'],
        'Magnetic Field (Oe)':  CANONICAL['field'],
        'Moment (emu)':         CANONICAL['moment'],
        'M. Std. Err. (emu)':   CANONICAL['moment_err'],
        'Mass (grams)':         CANONICAL['mass'],
        'Time Stamp (sec)':     CANONICAL['timestamp'],
    },
    'MPMS3': {
        'Temperature (K)':      CANONICAL['temperature'],
        'Magnetic Field (Oe)':  CANONICAL['field'],
        'Long Moment (emu)':    CANONICAL['moment'],
        'Long Moment Std Err':  CANONICAL['moment_err'],
    },
    'unknown': None,  # triggers Step 0 pause, waiting for user column confirmation
}


def detect_firmware_version(header_lines: list[str]) -> str:
    """
    Extract firmware version from file header lines.

    Matches APPNAME line for version string.
    Returns 'unknown' if no match found (triggers Step 0 pause).

    Parameters
    ----------
    header_lines : list[str]
        Lines from the [Header] section of the .dat file.

    Returns
    -------
    str
        Firmware version key for HEADER_VARIANTS lookup.
    """
    for line in header_lines:
        if 'VSM Option Release 1.4' in line:
            return 'DynaCool_1.4.x'
        if 'MPMS3' in line:
            return 'MPMS3'
    return 'unknown'


def parse_vsm_dat(filepath: str | Path) -> tuple[pd.DataFrame, dict]:
    """
    Parse Quantum Design PPMS-VSM .dat file.

    Compatible with two formats:
      A) [Header] / [Data] sections (standard export)
      B) Direct column-name header (some instrument export variants)

    Returns
    -------
    df   : pandas.DataFrame with all columns, numeric columns converted to float.
           Column names are mapped to canonical names when firmware is recognized.
    meta : dict with metadata extracted from [Header]:
           - filename: str
           - sample_mass_mg: float or None
           - sample_material: str
           - sample_mw: float or None
           - file_time: str
           - firmware_version: str
           - column_mapping: dict (original → canonical) or None
    """
    filepath = Path(filepath)
    meta = {
        'filename': filepath.name,
        'sample_mass_mg': None,
        'sample_material': '',
        'sample_mw': None,
        'file_time': '',
        'firmware_version': 'unknown',
        'column_mapping': None,
    }

    with open(filepath, 'r', errors='replace') as fh:
        raw_lines = fh.readlines()

    # ── Extract metadata from [Header] section ───────────────────────────────
    in_header = False
    data_start_idx = 0
    header_lines = []

    for i, line in enumerate(raw_lines):
        stripped = line.strip()
        if stripped == '[Header]':
            in_header = True
            continue
        if stripped == '[Data]':
            data_start_idx = i + 1
            in_header = False
            break

        if in_header:
            header_lines.append(stripped)
            # INFO,value,key format
            if stripped.startswith('INFO,'):
                parts = stripped.split(',', 2)
                if len(parts) == 3:
                    _, val, key = parts
                    val = val.strip()
                    if key == 'SAMPLE_MASS' and val:
                        try:
                            meta['sample_mass_mg'] = float(val)
                        except ValueError:
                            pass
                    elif key == 'SAMPLE_MATERIAL' and val:
                        meta['sample_material'] = val
                    elif key == 'SAMPLE_MOLECULAR_WEIGHT' and val:
                        try:
                            meta['sample_mw'] = float(val)
                        except ValueError:
                            pass
            elif stripped.startswith('FILEOPENTIME,'):
                meta['file_time'] = stripped.split(',', 2)[-1].strip()

    # ── Detect firmware version ──────────────────────────────────────────────
    firmware = detect_firmware_version(header_lines)
    meta['firmware_version'] = firmware
    col_mapping = HEADER_VARIANTS.get(firmware)
    meta['column_mapping'] = col_mapping

    # ── Format B: no [Header], first line is column names ────────────────────
    if data_start_idx == 0:
        data_start_idx = 0

    # ── Read data section ────────────────────────────────────────────────────
    data_text = ''.join(raw_lines[data_start_idx:])
    df = pd.read_csv(StringIO(data_text), on_bad_lines='skip')

    # ── Force numeric conversion (ignore non-numeric comment rows) ──────────
    # Use original column names for numeric conversion
    NUMERIC_COLS_ORIG = ['Temperature (K)', 'Magnetic Field (Oe)', 'Moment (emu)',
                         'M. Std. Err. (emu)', 'M. Quad. Signal (emu)']
    for col in NUMERIC_COLS_ORIG:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')

    # ── Drop rows with NaN in required columns ──────────────────────────────
    required_orig = ['Temperature (K)', 'Magnetic Field (Oe)', 'Moment (emu)']
    required_present = [c for c in required_orig if c in df.columns]
    if required_present:
        df = df.dropna(subset=required_present).reset_index(drop=True)

    # ── Auto-detect column format if no header found ───────────────────────
    if col_mapping is None:
        if 'Temperature (K)' in df.columns and 'Magnetic Field (Oe)' in df.columns:
            col_mapping = HEADER_VARIANTS['DynaCool_1.4.x']
            meta['firmware_version'] = 'DynaCool_1.4.x (auto-detected)'
            meta['column_mapping'] = col_mapping

    # ── Rename columns to canonical names if mapping available ───────────────
    if col_mapping is not None:
        # Only rename columns that exist in the DataFrame
        rename_dict = {orig: canon for orig, canon in col_mapping.items() if orig in df.columns}
        df = df.rename(columns=rename_dict)

    return df, meta


def infer_file_type(df: pd.DataFrame, meta: dict, filename: str = '') -> dict:
    """
    Infer measurement type (MT/MH) and orientation from data and filename.

    Parameters
    ----------
    df : pandas.DataFrame
        Parsed data with canonical column names.
    meta : dict
        Metadata from parse_vsm_dat().
    filename : str
        Original filename for keyword extraction.

    Returns
    -------
    dict with keys:
        meas_type   : 'MT' or 'MH'
        orientation : 'INPLANE' or 'OUTPLANE' or 'UNKNOWN'
        field_Oe    : float (for MT) or None
        temperature_K : float (for MH) or None
    """
    # Use canonical column names
    T = df[CANONICAL['temperature']]
    H = df[CANONICAL['field']]
    info = {}

    T_range = T.max() - T.min()
    H_range = H.max() - H.min()

    info['meas_type'] = 'MT' if T_range > 2 * H_range / 1e4 else 'MH'

    # Use filename keywords for orientation
    fn_up = filename.upper()
    if 'INPLANE' in fn_up or 'IN_PLANE' in fn_up or 'IP' in fn_up:
        info['orientation'] = 'INPLANE'
    elif 'OUTPLANE' in fn_up or 'OUT_PLANE' in fn_up or 'OOP' in fn_up:
        info['orientation'] = 'OUTPLANE'
    else:
        info['orientation'] = 'UNKNOWN'

    if info['meas_type'] == 'MT':
        info['field_Oe'] = float(np.median(H))
        info['temperature_K'] = None
    else:
        info['field_Oe'] = None
        info['temperature_K'] = float(np.median(T))

    return info
