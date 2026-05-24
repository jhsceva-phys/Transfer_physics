from __future__ import annotations

"""
Analysis logger module for condensed matter analysis.

Generates structured analysis logs in the format specified by the agent prompt.
"""

from datetime import datetime


def generate_analysis_log(params: dict) -> str:
    """
    Generate analysis log in the standard format.

    Parameters
    ----------
    params : dict with keys:
        timestamp : str — ISO format timestamp
        data_file : str — raw data file path
        meas_type : str — measurement type (VSM-MT, VSM-MH, HC, etc.)
        sample_info : str — sample description
        library_version : str — physical constants library version
        assumptions : str — formatted list of assumptions
        n_raw : int — raw data point count
        n_clean : int — cleaned data point count
        deletion_rate : float — deletion percentage
        flag_counts : str — flag type counts
        audit_file : str — audit CSV path
        conflicts : str — key conflict markers (or "None identified")
        consistency_table : str — self-consistency check results
        conclusions : str — analysis conclusions
        limitations : str — known limitations
        references : str — cited parameters and sources
        open_questions : str — unresolved issues
        suggestions : str — next experiment suggestions

    Returns
    -------
    str
        Formatted analysis log in markdown.
    """
    template = """---
### [{timestamp}] 分析记录 · 模型版本 v1
**数据文件**: {data_file}
**测量类型**: {meas_type}
**样品信息**: {sample_info}
**文献库版本**: {library_version}

---

**本次假设**:
{assumptions}

---

**清洗审计**:
- 原始数据点数: {n_raw}
- 清洗后数据点数: {n_clean}
- 删除率: {deletion_rate}%
- 各标记类型数量: {flag_counts}
- 审计文件: `{audit_file}`

---

**关键冲突标记**:
{conflicts}

---

**自洽性校验结果**:
{consistency_table}

---

**结论**:
{conclusions}

**已知局限**:
{limitations}

---

**引用参数清单**:
{references}

---

**待解决问题**:
{open_questions}

**下一步实验建议**:
{suggestions}
"""
    return template.format(**params)


def build_params_from_results(
    data_file: str,
    meas_type: str,
    sample_info: str,
    n_raw: int,
    n_clean: int,
    flag_counts: dict,
    audit_file: str,
    result: dict,
    assumptions: str = "(see Step 4)",
    library_version: str = "v1.0",
) -> dict:
    """
    Build log parameters dict from analysis results.

    Parameters
    ----------
    data_file : str
        Path to raw data file.
    meas_type : str
        Measurement type.
    sample_info : str
        Sample description.
    n_raw, n_clean : int
        Data point counts.
    flag_counts : dict
        Flag type to count mapping.
    audit_file : str
        Audit CSV path.
    result : dict
        Analysis result dict (from analyze_MT etc.).
    assumptions : str
        Assumptions text.
    library_version : str
        Library version string.

    Returns
    -------
    dict
        Parameters ready for generate_analysis_log().
    """
    deletion_rate = round(100 * (n_raw - n_clean) / max(n_raw, 1), 1)
    flag_str = ", ".join(f"{k}: {v}" for k, v in flag_counts.items())

    # Extract key results
    C = result.get('C', float('nan'))
    theta = result.get('theta', float('nan'))
    Tc_info = result.get('Tc', {})
    Tc = Tc_info.get('Tc_primary', float('nan')) if isinstance(Tc_info, dict) else float('nan')

    conclusions_lines = []
    if not _isnan(C):
        conclusions_lines.append(f"- Curie constant C = {C:.4e} emu·K/Oe")
    if not _isnan(theta):
        conclusions_lines.append(f"- Weiss temperature θ_CW = {theta:.2f} K")
    if not _isnan(Tc):
        conclusions_lines.append(f"- Transition temperature Tc ≈ {Tc:.1f} K")
    conclusions = "\n".join(conclusions_lines) if conclusions_lines else "(no quantitative conclusions)"

    # Consistency table
    consistency_lines = []
    if not _isnan(theta) and not _isnan(Tc):
        if (theta < 0 and Tc < 20) or (theta > 0 and Tc > 30):
            consistency_lines.append(f"| θ_CW sign vs Tc | θ={theta:.1f} K, Tc={Tc:.1f} K | ✓ consistent |")
        else:
            consistency_lines.append(f"| θ_CW sign vs Tc | θ={theta:.1f} K, Tc={Tc:.1f} K | ⚠ check |")
    consistency_table = "\n".join(consistency_lines) if consistency_lines else "(not assessed)"

    references = "- physical_constants.json (CODATA 2018)\n- gd3_plus.json (Hund rules)\n- phase_database.json"

    return {
        'timestamp': datetime.now().strftime('%Y-%m-%dT%H:%M:%S'),
        'data_file': data_file,
        'meas_type': meas_type,
        'sample_info': sample_info,
        'library_version': library_version,
        'assumptions': assumptions,
        'n_raw': n_raw,
        'n_clean': n_clean,
        'deletion_rate': deletion_rate,
        'flag_counts': flag_str,
        'audit_file': audit_file,
        'conflicts': 'None identified',
        'consistency_table': consistency_table,
        'conclusions': conclusions,
        'limitations': '- Background subtraction model-dependent\n- Single-field CW fit (not χ(T) at multiple fields)',
        'references': references,
        'open_questions': '(none)',
        'suggestions': '(none)',
    }


def _isnan(x) -> bool:
    """Check if value is NaN (works for float and numpy)."""
    try:
        import numpy as np
        return bool(np.isnan(x))
    except (TypeError, ValueError):
        return x != x
