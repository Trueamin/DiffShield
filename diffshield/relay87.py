"""Dual-slope percentage differential (ANSI 87T), 87Q negative-sequence, 64REF & ANSI 24 V/f logic."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, List, Tuple


@dataclass
class Relay87Config:
    i_pickup_pu: float = 0.25        # Minimum differential pickup (Is1 / I_rated)
    k1_slope: float = 0.30           # Slope 1 (typically 0.20–0.35 for OLTC/CT error)
    k2_slope: float = 0.75           # Slope 2 (typically 0.60–0.85 for heavy through-fault CT sat)
    knee_bias_pu: float = 2.00       # Bias transition knee from Slope 1 to Slope 2
    i_unrest_pu: float = 8.00        # High-set unrestrained differential 87H
    h2_block_pct: float = 15.0       # 2nd-harmonic inrush blocking threshold (%)
    h5_block_pct: float = 35.0       # 5th-harmonic overexcitation blocking threshold (%)
    cross_block: bool = True         # Cross-block all 3 phases if any phase sees H2/H5 block
    use_slope2: bool = True          # Toggle Slope 2 to demonstrate external CT-sat misoperation!
    use_harmonic_restraint: bool = True
    i_87q_pickup_pu: float = 0.08    # Negative-sequence differential pickup (sensitive turn-to-turn!)
    i_64ref_pickup_pu: float = 0.10  # Restricted Earth Fault differential pickup
    vf_alarm_pu: float = 1.10        # ANSI 24 Volts-per-Hertz alarm threshold
    vf_trip_pu: float = 1.18         # ANSI 24 Volts-per-Hertz trip threshold
    setting_vector_group: str = "Dyn11"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "i_pickup_pu": self.i_pickup_pu,
            "k1_slope": self.k1_slope,
            "k2_slope": self.k2_slope,
            "knee_bias_pu": self.knee_bias_pu,
            "i_unrest_pu": self.i_unrest_pu,
            "h2_block_pct": self.h2_block_pct,
            "h5_block_pct": self.h5_block_pct,
            "cross_block": self.cross_block,
            "use_slope2": self.use_slope2,
            "use_harmonic_restraint": self.use_harmonic_restraint,
            "i_87q_pickup_pu": self.i_87q_pickup_pu,
            "i_64ref_pickup_pu": self.i_64ref_pickup_pu,
            "vf_alarm_pu": self.vf_alarm_pu,
            "vf_trip_pu": self.vf_trip_pu,
            "setting_vector_group": self.setting_vector_group,
        }


def threshold_at_bias(i_bias: float, cfg: Relay87Config) -> float:
    """Piecewise dual-slope ANSI 87T trip threshold I_diff_thresh(I_bias) in p.u."""
    ib = max(0.0, float(i_bias))
    flat_end = cfg.i_pickup_pu / max(0.05, cfg.k1_slope)
    if ib <= flat_end:
        t = cfg.i_pickup_pu
    elif (not cfg.use_slope2) or ib <= cfg.knee_bias_pu:
        t = cfg.k1_slope * ib
    else:
        base_at_knee = max(cfg.i_pickup_pu, cfg.k1_slope * cfg.knee_bias_pu)
        t = base_at_knee + cfg.k2_slope * (ib - cfg.knee_bias_pu)
    return min(cfg.i_unrest_pu, t)


def sample_dual_slope_curve(cfg: Relay87Config, max_bias: float = 9.0, points: int = 72) -> List[Dict[str, float]]:
    out = []
    for k in range(points + 1):
        ib = (max_bias * k) / points
        out.append({"i_bias": round(ib, 3), "i_thresh": round(threshold_at_bias(ib, cfg), 3)})
    return out


def compute_diff_bias(i_hv_comp: complex, i_lv_comp: complex) -> Tuple[float, float]:
    """Compute operate (I_diff) and restraint (I_bias) assuming both currents enter protected zone."""
    i_diff = abs(i_hv_comp + i_lv_comp)
    i_bias = 0.5 * (abs(i_hv_comp) + abs(i_lv_comp))
    return i_diff, i_bias


def evaluate_protection_elements(
    phase_metrics: List[Dict[str, Any]],  # [{phase, i_diff, i_bias, h2_pct, h5_pct, dead_pct}]
    i_87q_diff: float,
    i_87q_bias: float,
    i_64ref_diff: float,
    vf_pu: float,
    cfg: Relay87Config,
    i_64ref_bias: float = 0.0,
) -> Dict[str, Any]:
    """Evaluate 87T (dual-slope + H2/H5 restraint + cross-block), 87H, 87Q, 64REF & ANSI 24."""
    any_h2_block = any(pm["i_diff"] >= cfg.i_pickup_pu and pm["h2_pct"] >= cfg.h2_block_pct for pm in phase_metrics)
    any_h5_block = any(pm["i_diff"] >= cfg.i_pickup_pu and pm["h5_pct"] >= cfg.h5_block_pct for pm in phase_metrics)

    phase_verdicts: List[Dict[str, Any]] = []
    any_87t_trip = False
    any_87h_trip = False
    any_raw_above = False

    for pm in phase_metrics:
        idiff = pm["i_diff"]
        ibias = pm["i_bias"]
        thr = threshold_at_bias(ibias, cfg)
        unrest = idiff >= cfg.i_unrest_pu
        raw_above = (idiff >= thr) or unrest
        any_raw_above = any_raw_above or raw_above

        h2_blk = cfg.use_harmonic_restraint and ((any_h2_block if cfg.cross_block else (pm["h2_pct"] >= cfg.h2_block_pct)) and idiff >= cfg.i_pickup_pu)
        h5_blk = cfg.use_harmonic_restraint and ((any_h5_block if cfg.cross_block else (pm["h5_pct"] >= cfg.h5_block_pct)) and idiff >= cfg.i_pickup_pu)

        # High-set unrestrained 87H bypasses harmonic blocking
        if unrest:
            trip = True
            reason = "87H_UNRESTRAINED"
            any_87h_trip = True
        elif raw_above and h2_blk:
            trip = False
            reason = "BLOCKED_H2_INRUSH"
        elif raw_above and h5_blk:
            trip = False
            reason = "BLOCKED_H5_OVERFLUX"
        elif raw_above:
            trip = True
            reason = "87T_TRIP"
        else:
            trip = False
            reason = "RESTRAINED_SLOPE"

        any_87t_trip = any_87t_trip or trip
        phase_verdicts.append({
            "phase": pm["phase"],
            "i_diff_pu": round(idiff, 3),
            "i_bias_pu": round(ibias, 3),
            "threshold_pu": round(thr, 3),
            "margin_pct": round(((idiff - thr) / max(0.05, thr)) * 100.0, 1),
            "h2_pct": pm["h2_pct"],
            "h5_pct": pm["h5_pct"],
            "dead_angle_pct": pm["dead_pct"],
            "raw_above_curve": raw_above,
            "h2_blocked": bool(h2_blk and not unrest),
            "h5_blocked": bool(h5_blk and not unrest),
            "trip": trip,
            "reason": reason,
        })

    # ANSI 87Q Negative-Sequence Differential (sensitive to turn-to-turn faults, restrained on heavy through-faults!)
    max_bias = max((p['i_bias'] for p in phase_metrics), default=0.0)
    q_thr = max(cfg.i_87q_pickup_pu, 0.25 * i_87q_bias, 0.14 * max_bias if max_bias > 2.5 else 0.0)
    trip_87q = (i_87q_diff >= q_thr) and (not any_h2_block or not cfg.use_harmonic_restraint) and (not any_h5_block or not cfg.use_harmonic_restraint)

    # ANSI 64REF Restricted Earth Fault (biased by 3I0+IN and max phase bias during heavy external CT sat)
    ref_thr = max(cfg.i_64ref_pickup_pu, 0.35 * i_64ref_bias, 0.45 * max_bias if max_bias > 2.5 else 0.0)
    trip_64ref = (i_64ref_diff >= ref_thr) and (not any_h2_block or not cfg.use_harmonic_restraint)

    # ANSI 24 Overexcitation (V/f)
    ansi24_state = "TRIP" if vf_pu >= cfg.vf_trip_pu else ("ALARM" if vf_pu >= cfg.vf_alarm_pu else "NORMAL")

    overall_trip = any_87t_trip or trip_87q or trip_64ref
    return {
        "overall_trip": overall_trip,
        "any_87t_trip": any_87t_trip,
        "any_87h_trip": any_87h_trip,
        "any_raw_above_curve": any_raw_above,
        "h2_blocking_active": bool(cfg.use_harmonic_restraint and any_h2_block and any_raw_above and not any_87h_trip),
        "h5_blocking_active": bool(cfg.use_harmonic_restraint and any_h5_block and any_raw_above and not any_87h_trip),
        "phases": phase_verdicts,
        "ansi_87q": {
            "i_diff_pu": round(i_87q_diff, 3),
            "i_bias_pu": round(i_87q_bias, 3),
            "threshold_pu": round(q_thr, 3),
            "trip": trip_87q,
        },
        "ansi_64ref": {
            "i_diff_pu": round(i_64ref_diff, 3),
            "pickup_pu": cfg.i_64ref_pickup_pu,
            "trip": trip_64ref,
        },
        "ansi_24": {
            "vf_pu": round(vf_pu, 3),
            "alarm_pu": cfg.vf_alarm_pu,
            "trip_pu": cfg.vf_trip_pu,
            "state": ansi24_state,
        },
    }
