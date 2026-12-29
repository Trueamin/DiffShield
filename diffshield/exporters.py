"""Exporters for DiffShield: MATLAB (.m), LaTeX (.tex), Trajectory CSV, Markdown & SARIF 2.1.0."""

from __future__ import annotations

import csv
import io
import json
from typing import Any, Dict, List


def export_trajectory_csv(rep: Dict[str, Any]) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["time_ms", "phase", "i_bias_pu", "i_diff_pu", "threshold_pu", "h2_pct", "h5_pct", "trip", "reason"])
    for p in rep.get("trajectory", []):
        w.writerow([p["t_ms"], p["phase"], p["i_bias_pu"], p["i_diff_pu"], p["threshold_pu"], p["h2_pct"], p["h5_pct"], p["trip"], p["reason"]])
    return buf.getvalue().encode("utf-8")


def export_markdown_report(rep: Dict[str, Any], matrix: List[Dict[str, Any]]) -> str:
    cfg = rep["config"]
    tx = rep["transformer"]
    lines = [
        f"# DiffShield Differential Protection Report — {tx['name']}",
        "",
        f"> Crafted by **Trueamin** | Active Scenario: `{rep['scenario_key']}` | Verdict: **`{rep['headline']}`**",
        "",
        "## 1. Relay 87T Settings",
        "",
        f"- **Pickup / Slopes:** `Is1={cfg['i_pickup_pu']} pu`, `k1={cfg['k1_slope']*100:.0f}%`, `k2={cfg['k2_slope']*100:.0f}%` (knee `{cfg['knee_bias_pu']} pu`), `87H={cfg['i_unrest_pu']} pu`",
        f"- **Harmonic Restraint:** `H2 >= {cfg['h2_block_pct']}%`, `H5 >= {cfg['h5_block_pct']}%`, Cross-Block=`{cfg['cross_block']}`",
        f"- **Vector Group Setting:** `{cfg['setting_vector_group']}` (Transformer true: `{tx['true_vector_group']}`)",
        "",
        "## 2. 7-Scenario Protection Matrix",
        "",
        "| Scenario | I_bias (pu) | I_diff (pu) | H2 % | H5 % | 87T | 87Q | 64REF | ANSI 24 | Verdict |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for m in matrix:
        lines.append(
            f"| `{m['key']}` | `{m['i_bias_pu']:.2f}` | `{m['i_diff_pu']:.2f}` | `{m['h2_pct']:.1f}` | `{m['h5_pct']:.1f}` | "
            f"{'YES' if m['trip_87t'] else 'NO'} | {'YES' if m['trip_87q'] else 'NO'} | {'YES' if m['trip_64ref'] else 'NO'} | `{m['ansi_24']}` | **`{m['headline']}`** |"
        )
    return "\n".join(lines) + "\n"


def export_matlab_script(rep: Dict[str, Any]) -> str:
    cfg = rep["config"]
    pts_b = ", ".join(f"{p['i_bias_pu']:.3f}" for p in rep["trajectory"])
    pts_d = ", ".join(f"{p['i_diff_pu']:.3f}" for p in rep["trajectory"])
    return f"""%% DiffShield v1.0.0 — MATLAB Dual-Slope ANSI 87T Verification Script
% Crafted by Trueamin | Transformer: {rep['transformer']['name']}
clear; clc; close all;

Ip = {cfg['i_pickup_pu']}; k1 = {cfg['k1_slope']}; k2 = {cfg['k2_slope']};
knee = {cfg['knee_bias_pu']}; I_unrest = {cfg['i_unrest_pu']};

Ib = linspace(0, 9, 250);
I_thr = max(Ip, k1 .* Ib);
idx2 = Ib > knee;
I_thr(idx2) = max(Ip, k1 * knee) + k2 .* (Ib(idx2) - knee);
I_thr = min(I_unrest, I_thr);

traj_b = [{pts_b}];
traj_d = [{pts_d}];

figure('Name', 'DiffShield Dual-Slope 87T', 'Color', 'w');
plot(Ib, I_thr, 'k-', 'LineWidth', 2.2, 'DisplayName', 'Dual-Slope 87T Characteristic'); hold on; grid on;
plot(traj_b, traj_d, 'r-o', 'LineWidth', 1.6, 'MarkerSize', 4, 'DisplayName', 'Scenario: {rep["scenario_key"]}');
xlabel('Restraint / Bias Current I_b (pu)'); ylabel('Differential Current I_d (pu)');
title('DiffShield ANSI 87T Dual-Slope Plane ({rep["headline"]})');
legend('Location', 'northwest'); xlim([0 9]); ylim([0 8.5]);
"""


def export_latex_table(matrix: List[Dict[str, Any]]) -> str:
    esc_tex = lambda s: s.replace("_", "\\_")
    rows = "\n".join(
        f"  {esc_tex(m['key'])} & {m['i_bias_pu']:.2f} & {m['i_diff_pu']:.2f} & {m['h2_pct']:.1f} & {m['h5_pct']:.1f} & {esc_tex(m['headline'])} \\\\"
        for m in matrix
    )
    return f"""% DiffShield v1.0.0 — IEEEtran LaTeX Summary Table (Trueamin)
\\begin{{table}}[htbp]
\\centering
\\caption{{125\\,MVA 230/63\\,kV (Dyn11) Differential Protection Verification Matrix}}
\\label{{tab:diffshield_matrix}}
\\begin{{tabular}}{{lccccc}}
\\hline
\\textbf{{Scenario}} & $I_b$ (pu) & $I_d$ (pu) & $H_2$ (\\%) & $H_5$ (\\%) & \\textbf{{Verdict}} \\\\
\\hline
{rows}
\\hline
\\end{{tabular}}
\\end{{table}}
"""


def export_sarif(matrix: List[Dict[str, Any]]) -> bytes:
    results = []
    for m in matrix:
        if m["key"] == "ct_ratio_tap_mismatch" and m["trip_87t"]:
            results.append({
                "ruleId": "87T-COMMISSIONING-MISMATCH",
                "level": "error",
                "message": {"text": f"Wrong vector-group setting causes false 87T trip on healthy load (I_diff={m['i_diff_pu']} pu)."},
            })
        elif m["trip_87q"] and not m["trip_87t"]:
            results.append({
                "ruleId": "87Q-TURN-TO-TURN",
                "level": "warning",
                "message": {"text": f"Scenario {m['key']}: subtle winding fault caught by 87Q negative-sequence differential."},
            })
    sarif = {
        "version": "2.1.0",
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "runs": [{"tool": {"driver": {"name": "DiffShield", "informationUri": "https://github.com/Trueamin", "version": "1.0.0"}}, "results": results}],
    }
    return json.dumps(sarif, indent=2).encode("utf-8")
