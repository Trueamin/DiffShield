"""Core DiffShield analysis engine combining DFT, vector compensation, dual-slope 87T, 87Q, 64REF, 24 & 87B."""

from __future__ import annotations

import math
import time
from typing import Any, Dict, List, Optional

from .busbar import simulate_busbar_87b
from .dsp import abc_to_seq, dead_angle_dwell_pct, dft_harmonic, harmonic_spectrum
from .relay87 import Relay87Config, compute_diff_bias, evaluate_protection_elements, sample_dual_slope_curve
from .scenarios import SCENARIO_CATALOG, generate_scenario_waveforms
from .transformer import DEFAULT_TX, VECTOR_GROUPS, compensate_phase_and_zero_seq, compensation_matrix_display


def _evaluate_window(wf: Dict[str, Any], start_idx: int, cfg: Relay87Config) -> Dict[str, Any]:
    fs = wf["fs_hz"]
    f0 = wf["freq_hz"]

    # Fundamental phasors for HV and LV
    hv_raw = tuple(dft_harmonic(wf["hv"][p], start_idx, fs, f0, 1) for p in ("a", "b", "c"))
    lv_raw = tuple(dft_harmonic(wf["lv"][p], start_idx, fs, f0, 1) for p in ("a", "b", "c"))

    # Apply configured vector-group compensation matrix (if wrong setting is chosen, huge false I_diff appears!)
    hv_comp = compensate_phase_and_zero_seq(*hv_raw, setting_group=cfg.setting_vector_group, side="HV")
    lv_comp = compensate_phase_and_zero_seq(*lv_raw, setting_group=cfg.setting_vector_group, side="LV")

    # Compute differential harmonic spectra from HV+LV compensated time-domain sum for each phase
    phase_metrics: List[Dict[str, Any]] = []
    for idx, ph_lbl in enumerate(("A", "B", "C")):
        idiff, ibias = compute_diff_bias(hv_comp[idx], lv_comp[idx])
        # Construct instantaneous differential waveform approximation for harmonic check
        spc = int(round(fs / f0))
        end = min(len(wf["hv"]["a"]), start_idx + spc)
        # Recombine HV and LV (using Dyn11 LV delta difference for authentic harmonic ratios)
        if cfg.setting_vector_group == "Dyn11":
            p_prev = ("c", "a", "b")[idx]
            p_cur = ("a", "b", "c")[idx]
            diff_wave = [
                wf["hv"][p_cur][k] + (wf["lv"][p_cur][k] - wf["lv"][p_prev][k]) / math.sqrt(3.0)
                for k in range(start_idx, end)
            ]
        else:
            p_cur = ("a", "b", "c")[idx]
            diff_wave = [wf["hv"][p_cur][k] + wf["lv"][p_cur][k] for k in range(start_idx, end)]
        hs = harmonic_spectrum(diff_wave, 0, fs, f0, max_order=7)
        dead = dead_angle_dwell_pct(diff_wave, 0, fs, f0)
        phase_metrics.append({
            "phase": ph_lbl,
            "i_diff": idiff,
            "i_bias": ibias,
            "h2_pct": hs["h2_pct"],
            "h3_pct": hs["h3_pct"],
            "h5_pct": hs["h5_pct"],
            "thd_pct": hs["thd_pct"],
            "dead_pct": dead,
            "spectrum": hs,
        })

    # Negative-sequence differential 87Q (I2_HV_comp + I2_LV_comp)
    _, _, i2_hv = abc_to_seq(*hv_comp)
    _, _, i2_lv = abc_to_seq(*lv_comp)
    i87q_diff = abs(i2_hv + i2_lv)
    i87q_bias = 0.5 * (abs(i2_hv) + abs(i2_lv))

    # Restricted Earth Fault 64REF on LV grounded star winding: |3*I0_LV - I_neutral|
    # Note: for external load/through-fault 3*I0_LV cancels I_neutral; for internal earth fault they add!
    i0_lv = (lv_raw[0] + lv_raw[1] + lv_raw[2]) / 3.0
    in_ph = dft_harmonic(wf["i_neutral"], start_idx, fs, f0, 1)
    i64_diff = abs(3.0 * i0_lv - in_ph)
    i64_bias = 0.5 * (abs(3.0 * i0_lv) + abs(in_ph)) + 0.15 * max(p["i_bias"] for p in phase_metrics)

    res = evaluate_protection_elements(phase_metrics, i87q_diff, i87q_bias, i64_diff, wf["meta"]["vf_pu"], cfg, i_64ref_bias=i64_bias)
    res["hv_raw_mag"] = [round(abs(x), 3) for x in hv_raw]
    res["lv_raw_mag"] = [round(abs(x), 3) for x in lv_raw]
    res["hv_comp_deg"] = [round(math.degrees(math.atan2(x.imag, x.real)), 1) for x in hv_comp]
    res["lv_comp_deg"] = [round(math.degrees(math.atan2(x.imag, x.real)), 1) for x in lv_comp]
    res["dominant_spectrum"] = max(phase_metrics, key=lambda x: x["i_diff"])["spectrum"]
    return res


def analyze_scenario(key: str = "external_through_ct_sat", cfg: Optional[Relay87Config] = None) -> Dict[str, Any]:
    """Run complete dynamic cycle-by-cycle differential analysis on a transformer scenario."""
    t0 = time.perf_counter()
    if cfg is None:
        cfg = Relay87Config()
    # For commissioning mismatch scenario, default to wrong Ynyn0 setting if caller used unmodified Dyn11
    eff_cfg = cfg
    wf = generate_scenario_waveforms(key)
    spc = int(round(wf["fs_hz"] / wf["freq_hz"]))
    step = spc // 4  # Quarter-cycle sliding locus (5 ms resolution -> ~36 points!)

    trajectory: List[Dict[str, Any]] = []
    first_trip_ms: Optional[float] = None
    peak_eval = None
    peak_score = -1.0

    for idx in range(0, len(wf["t_ms"]) - spc, step):
        ev = _evaluate_window(wf, idx, eff_cfg)
        t_center_ms = round(wf["t_ms"][idx + spc // 2], 1)
        dom = max(ev["phases"], key=lambda p: p["i_diff_pu"])
        trajectory.append({
            "t_ms": t_center_ms,
            "i_bias_pu": dom["i_bias_pu"],
            "i_diff_pu": dom["i_diff_pu"],
            "threshold_pu": dom["threshold_pu"],
            "h2_pct": dom["h2_pct"],
            "h5_pct": dom["h5_pct"],
            "trip": ev["overall_trip"],
            "reason": dom["reason"],
            "phase": dom["phase"],
        })
        if ev["overall_trip"] and first_trip_ms is None and t_center_ms >= 35.0:
            first_trip_ms = t_center_ms
        # Track worst post-onset operating point
        if t_center_ms >= 50.0 and dom["i_diff_pu"] > peak_score:
            peak_score = dom["i_diff_pu"]
            peak_eval = ev

    if peak_eval is None:
        peak_eval = _evaluate_window(wf, len(wf["t_ms"]) // 2, eff_cfg)

    # Also test cyber-tamper impact on this scenario (e.g., disabling Slope 2 or lowering H2 block!)
    no_s2_cfg = Relay87Config(**{**eff_cfg.to_dict(), "use_slope2": False})
    no_h_cfg = Relay87Config(**{**eff_cfg.to_dict(), "use_harmonic_restraint": False})
    no_s2_res = _evaluate_window(wf, int(len(wf["t_ms"]) * 0.35), no_s2_cfg)
    no_h_res = _evaluate_window(wf, int(len(wf["t_ms"]) * 0.35), no_h_cfg)

    # Downsample waveforms for crisp UI rendering
    ds = 4
    waveforms = {
        "t_ms": wf["t_ms"][::ds],
        "hv_a": wf["hv"]["a"][::ds], "hv_b": wf["hv"]["b"][::ds], "hv_c": wf["hv"]["c"][::ds],
        "lv_a": wf["lv"]["a"][::ds], "lv_b": wf["lv"]["b"][::ds], "lv_c": wf["lv"]["c"][::ds],
        "i_neutral": wf["i_neutral"][::ds],
    }

    # Build final headline verdict
    if peak_eval["any_87h_trip"]:
        headline = "TRIP_87H_UNRESTRAINED"
    elif peak_eval["any_87t_trip"]:
        headline = "TRIP_87T"
    elif peak_eval["ansi_64ref"]["trip"] and not peak_eval["any_87t_trip"]:
        headline = "TRIP_64REF"
    elif peak_eval["ansi_87q"]["trip"] and not peak_eval["any_87t_trip"]:
        headline = "TRIP_87Q"
    elif peak_eval["h2_blocking_active"]:
        headline = "BLOCKED_H2_INRUSH"
    elif peak_eval["h5_blocking_active"]:
        headline = "BLOCKED_H5_OVERFLUX"
    elif peak_eval["ansi_24"]["state"] != "NORMAL":
        headline = f"ANSI_24_{peak_eval['ansi_24']['state']}"
    else:
        headline = "STABLE_RESTRAINED"

    # Compute false-differential caused by OLTC/vector mismatch reference check
    mismatch_wrong_vg = _evaluate_window(
        generate_scenario_waveforms("ct_ratio_tap_mismatch"),
        int(len(wf["t_ms"]) * 0.5),
        Relay87Config(setting_vector_group="Ynyn0"),
    )
    mismatch_fixed_vg = _evaluate_window(
        generate_scenario_waveforms("ct_ratio_tap_mismatch"),
        int(len(wf["t_ms"]) * 0.5),
        Relay87Config(setting_vector_group="Dyn11"),
    )

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    return {
        "schema": "diffshield.v1",
        "scenario_key": key,
        "title": wf["meta"]["title"],
        "description": wf["meta"]["desc"],
        "oltc_tap": wf["meta"]["oltc_tap"],
        "elapsed_ms": elapsed_ms,
        "transformer": {
            "name": DEFAULT_TX.name,
            "mva": DEFAULT_TX.mva_rating,
            "v_hv_kv": DEFAULT_TX.v_hv_kv,
            "v_lv_kv": DEFAULT_TX.v_lv_kv,
            "i_rated_hv_a": round(DEFAULT_TX.i_rated_hv_a, 1),
            "i_rated_lv_a": round(DEFAULT_TX.i_rated_lv_a, 1),
            "true_vector_group": DEFAULT_TX.vector_group,
            "ct_hv": f"{int(DEFAULT_TX.ct_hv_ratio)}:5",
            "ct_lv": f"{int(DEFAULT_TX.ct_lv_ratio)}:5",
            "matrix_display": compensation_matrix_display(eff_cfg.setting_vector_group),
            "vector_groups": VECTOR_GROUPS,
        },
        "config": eff_cfg.to_dict(),
        "curve": sample_dual_slope_curve(eff_cfg),
        "headline": headline,
        "first_trip_ms": first_trip_ms,
        "peak": peak_eval,
        "trajectory": trajectory,
        "ablation": {
            "without_slope2_trips": no_s2_res["any_87t_trip"],
            "without_harmonics_trips": no_h_res["any_87t_trip"],
        },
        "vector_mismatch_demo": {
            "wrong_ynyn0_idiff_pu": max(p["i_diff_pu"] for p in mismatch_wrong_vg["phases"]),
            "wrong_ynyn0_trip": mismatch_wrong_vg["any_87t_trip"],
            "correct_dyn11_idiff_pu": max(p["i_diff_pu"] for p in mismatch_fixed_vg["phases"]),
            "correct_dyn11_trip": mismatch_fixed_vg["any_87t_trip"],
        },
        "busbar_87b": simulate_busbar_87b("external_f3_sat"),
        "waveforms": waveforms,
    }


def run_all_scenarios_matrix(cfg: Optional[Relay87Config] = None) -> List[Dict[str, Any]]:
    rows = []
    for key in SCENARIO_CATALOG:
        c = Relay87Config(setting_vector_group="Ynyn0") if (key == "ct_ratio_tap_mismatch" and cfg is None) else (cfg or Relay87Config())
        res = analyze_scenario(key, c)
        dom = max(res["peak"]["phases"], key=lambda p: p["i_diff_pu"])
        rows.append({
            "key": key,
            "title": res["title"],
            "headline": res["headline"],
            "i_diff_pu": dom["i_diff_pu"],
            "i_bias_pu": dom["i_bias_pu"],
            "h2_pct": dom["h2_pct"],
            "h5_pct": dom["h5_pct"],
            "trip_87t": res["peak"]["any_87t_trip"],
            "trip_87q": res["peak"]["ansi_87q"]["trip"],
            "trip_64ref": res["peak"]["ansi_64ref"]["trip"],
            "ansi_24": res["peak"]["ansi_24"]["state"],
            "first_trip_ms": res["first_trip_ms"],
        })
    return rows
