from __future__ import annotations

"""
Phase identification module for rare-earth telluride compounds.

Provides no-mass mode analysis: infer sample composition from Curie constant.

Unit system: CGS-emu
"""

import json
import numpy as np
from pathlib import Path


_CONSTANTS_DIR = Path(__file__).parent.parent / 'constants'


def no_mass_phase_hint(
    mt_results: list[dict],
    phases: dict | None = None,
    C_per_Gd_val: float | None = None,
) -> None:
    """
    No-mass mode: Phase identification and sample mass inference from Curie constant.

    Features used for phase identification:
      1. Sign and magnitude of Weiss temperature θ_CW
      2. Tc position (if extractable)
      3. High-field MH slope

    For no-mass mode with known Curie constant per Gd:
      - Infer moles: n_sample = C_fit / (n_Gd × C_per_Gd)
      - Infer mass: m_sample (mg) = n_sample × M_W

    Parameters
    ----------
    mt_results : list[dict]
        List of MT analysis results, each with 'cw' and 'entry' keys.
    phases : dict or None
        Phase database. If None, loads from constants.
    C_per_Gd_val : float or None
        Curie constant per Gd ion. If None, loads from constants.
    """
    if phases is None:
        with open(_CONSTANTS_DIR / 'phase_database.json') as f:
            phases = json.load(f)['phases']

    if C_per_Gd_val is None:
        with open(_CONSTANTS_DIR / 'gd3_plus.json') as f:
            gd3 = json.load(f)
        from .fitting_models import k_B, mu_B, N_A, g_Gd, J_Gd
        C_per_Gd_val = N_A * g_Gd**2 * J_Gd * (J_Gd + 1) / 3 * mu_B**2 / k_B

    print('\n' + '=' * 80)
    print('NO-MASS MODE: Phase Identification & Sample Mass Inference')
    print('=' * 80)
    print('\nThe following analysis does not require sample mass.')
    print('Based on characteristic parameters (θ_CW, Tc, MH profile)\n')

    phase_criteria = {
        'Gd2Te5': {
            'theta_sign': 'Negative (AFM dominant)',
            'Tc': '~10-15 K',
            'MH_character': 'Linear at low-T (AFM characteristic)',
        },
        'GdTe3': {
            'theta_sign': 'Negative (AFM)',
            'Tc': '~11 K (AFM)',
            'MH_character': 'Linear at low-T (AFM)',
        },
        'GdTe2': {
            'theta_sign': 'Positive (FM dominant)',
            'Tc': '~49 K (FM)',
            'MH_character': 'Hysteresis loop (FM)',
        },
    }

    print(f"{'Phase':^12} {'θ_CW sign':^20} {'Tc(K)':^12} {'MH character':^30}")
    print('-' * 80)
    for ph, cr in phase_criteria.items():
        print(f"{ph:^12} {cr['theta_sign']:^20} {cr['Tc']:^12} {cr['MH_character']:^30}")

    print('\n' + '─' * 80)
    print('Extracted features from experiments:')
    print('─' * 80)

    for r in mt_results:
        cw = r['cw']
        fname = r['entry']['name']
        print(f"\n[{fname}]")

        if 'theta' in cw:
            th = cw['theta']
            th_type = 'Positive (FM tendency)' if th > 0 else 'Negative (AFM tendency)'
            print(f"  θ_CW = {th:.2f} K  → {th_type}")

        Tc_info = cw.get('Tc', {})
        Tc = Tc_info.get('Tc_primary', np.nan) if isinstance(Tc_info, dict) else Tc_info
        if not np.isnan(Tc):
            print(f"  Tc ≈ {Tc:.1f} K", end='')
            if 10 <= Tc <= 15:
                print(' → Consistent with Gd2Te5 / GdTe3')
            elif 40 <= Tc <= 60:
                print(' → Consistent with GdTe2')
            else:
                print(' → Needs further confirmation')

        # Mass inference from Curie constant
        if 'C' in cw and not np.isnan(cw['C']):
            C_fit = cw['C']
            print(f"  Curie constant C_fit = {C_fit:.4e} emu·K/Oe")
            for ph, ph_data in phases.items():
                n_Gd = ph_data['n_Gd']
                C_mol_theory = n_Gd * C_per_Gd_val
                n_fu = C_fit / C_mol_theory
                M_W = ph_data['M_mol']
                m_mg = n_fu * M_W
                m_ug = m_mg * 1000
                print(f"    If phase is {ph} (n_Gd={n_Gd}):")
                print(f"      n_sample = {n_fu:.6f} mol")
                print(f"      m_sample = {m_mg:.4f} mg = {m_ug:.1f} μg")
