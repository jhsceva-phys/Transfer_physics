"""
End-to-end tests for condensed-matter-analyst library modules.

Validates: module imports, parse_vsm, data_cleaning, fitting pipeline.
"""

import sys
from pathlib import Path

# Add lib to path
LIB_DIR = Path(__file__).parent.parent / 'lib'
sys.path.insert(0, str(LIB_DIR))

PHYSICS_TEST_DIR = Path(__file__).parent.parent.parent.parent / 'physics_test'


def test_imports():
    """All library modules should import without error."""
    import parse_vsm
    import data_cleaning
    import background_subtraction
    import fitting_models
    import mh_features
    import phase_identification
    import qc_gates
    import analysis_logger
    print("PASS: all modules imported successfully")


def test_parse_vsm():
    """parse_vsm_dat should load a .DAT file and return (df, meta)."""
    from parse_vsm import parse_vsm_dat, detect_firmware_version, HEADER_VARIANTS

    dat_files = list(PHYSICS_TEST_DIR.glob('*.DAT'))
    assert len(dat_files) > 0, "No .DAT files found in physics_test/"

    for dat_file in dat_files:
        df, meta = parse_vsm_dat(str(dat_file))
        assert len(df) > 0, f"{dat_file.name}: empty DataFrame"
        assert 'Temperature_K' in df.columns or 'Temperature (K)' in df.columns, \
            f"{dat_file.name}: missing temperature column"
        print(f"  PASS: {dat_file.name} — {len(df)} rows, firmware={meta.get('firmware_version', 'N/A')}")


def _canonicalize_columns(df):
    """Rename instrument columns to canonical names if needed."""
    rename_map = {
        'Temperature (K)': 'Temperature_K',
        'Magnetic Field (Oe)': 'Field_Oe',
        'Moment (emu)': 'Moment_emu',
    }
    return df.rename(columns={k: v for k, v in rename_map.items() if k in df.columns})


def test_flag_anomalies():
    """flag_anomalies should add 'flag' column with valid values."""
    from parse_vsm import parse_vsm_dat
    from data_cleaning import flag_anomalies, get_cleaning_stats

    # Use the larger MH file for flagging test (more data points)
    dat_files = sorted(PHYSICS_TEST_DIR.glob('*MH*.DAT'), key=lambda f: f.stat().st_size, reverse=True)
    dat_file = dat_files[0]
    df, _ = parse_vsm_dat(str(dat_file))
    df = _canonicalize_columns(df)

    df_flagged = flag_anomalies(df)
    assert 'flag' in df_flagged.columns, "Missing 'flag' column"

    valid_flags = {'clean', 'NaN', 'transient', 'T_jump', 'outlier'}
    actual_flags = set(df_flagged['flag'].unique())
    assert actual_flags.issubset(valid_flags), f"Invalid flags: {actual_flags - valid_flags}"

    stats = get_cleaning_stats(df_flagged)
    assert stats['deletion_rate'] < 15, f"Deletion rate {stats['deletion_rate']:.1f}% too high"
    print(f"  PASS: {dat_file.name} — {stats['total_points']} points, "
          f"deletion_rate={stats['deletion_rate']:.1f}%")


def test_apply_cleaning():
    """apply_cleaning should filter flagged rows and produce audit."""
    from parse_vsm import parse_vsm_dat
    from data_cleaning import flag_anomalies, apply_cleaning

    dat_file = list(PHYSICS_TEST_DIR.glob('*MT*.DAT'))[0]
    df, _ = parse_vsm_dat(str(dat_file))
    df = _canonicalize_columns(df)

    df_flagged = flag_anomalies(df)
    df_clean, audit = apply_cleaning(df_flagged)

    assert len(df_clean) <= len(df), "Cleaned df should have fewer rows"
    assert len(df_clean) + len(audit) == len(df), "Rows should be conserved"
    print(f"  PASS: apply_cleaning — {len(df)} -> {len(df_clean)} rows, {len(audit)} removed")


def test_background_subtraction():
    """subtract_bg_mt should return corrected data."""
    from parse_vsm import parse_vsm_dat
    from background_subtraction import subtract_bg_mt

    dat_file = list(PHYSICS_TEST_DIR.glob('*MT*.DAT'))[0]
    df, _ = parse_vsm_dat(str(dat_file))
    df = _canonicalize_columns(df)

    df_corr, info = subtract_bg_mt(df, method='linear_highT', T_bg_min=100)
    assert 'Moment_corr' in df_corr.columns, "Missing 'Moment_corr' column"
    assert len(df_corr) == len(df), "Row count should not change"
    print(f"  PASS: subtract_bg_mt — method={info.get('method', 'N/A')}")


def test_find_Tc():
    """find_Tc_dMdT should return dict with expected keys."""
    from parse_vsm import parse_vsm_dat
    from background_subtraction import subtract_bg_mt
    from fitting_models import find_Tc_dMdT

    dat_file = list(PHYSICS_TEST_DIR.glob('*MT*.DAT'))[0]
    df, _ = parse_vsm_dat(str(dat_file))
    df = _canonicalize_columns(df)

    df_corr, _ = subtract_bg_mt(df, method='linear_highT', T_bg_min=100)
    T = df_corr['Temperature_K'].values
    M = df_corr['Moment_corr'].values

    result = find_Tc_dMdT(T, M)
    assert 'Tc_primary' in result, "Missing Tc_primary"
    assert 'Tc_primary_err' in result, "Missing Tc_primary_err"
    assert 'Tc_method' in result, "Missing Tc_method"
    assert 'consistency' in result, "Missing consistency"
    print(f"  PASS: find_Tc_dMdT — Tc={result['Tc_primary']:.1f} K")


def test_extract_MH_features():
    """extract_MH_features_afm should return dict with expected keys."""
    from parse_vsm import parse_vsm_dat
    from mh_features import extract_MH_features_afm

    # Use the larger MH file
    dat_files = sorted(PHYSICS_TEST_DIR.glob('*MH*.DAT'), key=lambda f: f.stat().st_size, reverse=True)
    dat_file = dat_files[0]
    df, _ = parse_vsm_dat(str(dat_file))
    df = _canonicalize_columns(df)

    H = df['Field_Oe'].values
    M = df['Moment_emu'].values

    features = extract_MH_features_afm(H, M)
    expected_keys = {'H_virgin', 'M_virgin', 'dMdH_virgin', 'H_crit',
                     'M_max', 'chi_HF', 'M_extrap', 'is_saturated'}
    assert expected_keys.issubset(features.keys()), \
        f"Missing keys: {expected_keys - features.keys()}"
    print(f"  PASS: extract_MH_features_afm — M_max={features['M_max']:.4e}")


def test_qc_gates():
    """QC gate functions should return (bool, str)."""
    from qc_gates import (
        check_mu_eff_deviation,
        check_curie_constant_positive,
        check_fit_quality,
        check_data_sufficiency,
        check_deletion_rate,
    )

    # Pass cases
    ok, _ = check_mu_eff_deviation(7.94)
    assert ok is True
    ok, _ = check_curie_constant_positive(1.0)
    assert ok is True
    ok, _ = check_fit_quality(0.98)
    assert ok is True
    ok, _ = check_data_sufficiency(100, 2)
    assert ok is True
    ok, _ = check_deletion_rate(1000, 950)
    assert ok is True

    # Fail cases
    ok, _ = check_mu_eff_deviation(6.0)
    assert ok is False
    ok, _ = check_curie_constant_positive(-1.0)
    assert ok is False
    ok, _ = check_fit_quality(0.80)
    assert ok is False
    ok, _ = check_data_sufficiency(5, 2)
    assert ok is False
    ok, _ = check_deletion_rate(1000, 800)
    assert ok is False

    print("  PASS: qc_gates — all pass/fail cases correct")


def test_analysis_logger():
    """generate_analysis_log should produce a valid markdown string."""
    from analysis_logger import generate_analysis_log, build_params_from_results

    params = build_params_from_results(
        data_file="test.DAT",
        meas_type="VSM-MT",
        sample_info="Gd2Te5 test",
        n_raw=1000,
        n_clean=950,
        flag_counts={'clean': 950, 'outlier': 30, 'T_jump': 20},
        audit_file="test_audit.csv",
        result={'C': 1.0, 'theta': -5.0, 'Tc': {'Tc_primary': 12.0}},
    )

    log = generate_analysis_log(params)
    assert '分析记录' in log, "Missing header"
    assert '清洗审计' in log, "Missing audit section"
    assert '结论' in log, "Missing conclusions"
    assert 'test.DAT' in log, "Missing data file name"
    print("  PASS: analysis_logger — valid log generated")


def run_all():
    """Run all tests."""
    print("=" * 60)
    print("condensed-matter-analyst E2E Tests")
    print("=" * 60)

    tests = [
        test_imports,
        test_parse_vsm,
        test_flag_anomalies,
        test_apply_cleaning,
        test_background_subtraction,
        test_find_Tc,
        test_extract_MH_features,
        test_qc_gates,
        test_analysis_logger,
    ]

    passed = 0
    failed = 0
    for test_fn in tests:
        name = test_fn.__name__
        try:
            print(f"\n[TEST] {name}")
            test_fn()
            passed += 1
        except Exception as e:
            print(f"  FAIL: {name} — {e}")
            failed += 1

    print(f"\n{'=' * 60}")
    print(f"Results: {passed} passed, {failed} failed out of {len(tests)}")
    print('=' * 60)
    return failed == 0


if __name__ == '__main__':
    success = run_all()
    sys.exit(0 if success else 1)
