"""7 physics-based transient 3-phase 125 MVA 230/63 kV (Dyn11) differential protection scenarios.

Conventions:
  - Normalized p.u. currents referenced to 125 MVA rating on HV (313.8 A) and LV (1145.5 A).
  - Positive direction for both HV and LV currents is ENTERING the transformer protected zone.
  - Under true Dyn11, LV positive-sequence LEADS HV positive-sequence by +30 deg, and during balanced
    external load/through-fault I_LV = -I_HV * e^{+j30°} (entering zone -> cancels after Dyn11 matrix!).
"""

from __future__ import annotations

import cmath
import math
from typing import Any, Dict, List, Tuple

FREQ_HZ = 50.0
W = 2.0 * math.pi * FREQ_HZ
FS_HZ = 3200.0   # 64 samples / cycle
CYCLES = 10      # 200 ms total capture
ONSET_MS = 40.0  # Event begins at cycle 2
N_SAMPLES = int(round(CYCLES * FS_HZ / FREQ_HZ))
SQRT3 = math.sqrt(3.0)

SCENARIO_CATALOG: Dict[str, Dict[str, Any]] = {
    "internal_3p_fault": {
        "title": "Internal 3-Phase Winding Fault (Zone Trip)",
        "expected": "TRIP_87T",
        "vf_pu": 1.00,
        "oltc_tap": 0,
        "desc": "Solid 3-phase fault inside the 125 MVA tank fed strongly from HV side and back-fed from LV.",
    },
    "turn_to_turn_5pct": {
        "title": "Low-Level 5% Turn-to-Turn Fault (87Q Sensitive)",
        "expected": "TRIP_87Q",
        "vf_pu": 1.00,
        "oltc_tap": 0,
        "desc": "Shorted turns on Phase A winding produce subtle 87T differential but strong negative-sequence 87Q.",
    },
    "external_through_ct_sat": {
        "title": "External Through-Fault w/ Heavy LV CT Saturation",
        "expected": "STABLE_SLOPE2",
        "vf_pu": 1.00,
        "oltc_tap": 0,
        "desc": "6.0 pu external feeder fault with asymmetrical DC offset saturating LV CT — stabilized by Slope 2!",
    },
    "magnetizing_inrush": {
        "title": "Transformer Energization Magnetizing Inrush (H2)",
        "expected": "BLOCKED_H2",
        "vf_pu": 1.00,
        "oltc_tap": 0,
        "desc": "Energizing from HV with LV breaker open creates unipolar peaks, dead-angle dwell & ~42% 2nd harmonic.",
    },
    "overexcitation_v_over_f": {
        "title": "Overexcitation / Overfluxing 1.24 pu V/f (H5 / ANSI 24)",
        "expected": "BLOCKED_H5_24",
        "vf_pu": 1.24,
        "oltc_tap": 0,
        "desc": "High voltage / low frequency core overfluxing yields rich 5th harmonic (~42%), blocking 87T & firing ANSI 24.",
    },
    "earth_fault_64ref": {
        "title": "Internal Neutral-End Earth Fault (64REF Active)",
        "expected": "TRIP_64REF",
        "vf_pu": 1.00,
        "oltc_tap": 0,
        "desc": "LV winding-to-ground fault 15% from star point creates low terminal I_diff but clear 64REF mismatch.",
    },
    "ct_ratio_tap_mismatch": {
        "title": "Commissioning Mismatch: +8 OLTC Tap & Wrong Vector Grp",
        "expected": "FALSE_DIFF_WARN",
        "vf_pu": 1.00,
        "oltc_tap": 8,
        "desc": "Normal balanced load with +10% OLTC tap mismatch and Ynyn0 setting applied to a Dyn11 transformer!",
    },
}


def _sin_ph(mag_rms: float, t: float, deg: float) -> float:
    return math.sqrt(2.0) * mag_rms * math.sin(W * t + math.radians(deg))


def generate_scenario_waveforms(key: str) -> Dict[str, Any]:
    """Synthesize 10-cycle (200 ms) HV, LV & neutral CT secondary waveforms in p.u."""
    if key not in SCENARIO_CATALOG:
        key = "internal_3p_fault"
    meta = SCENARIO_CATALOG[key]

    t_ms: List[float] = []
    hv_a, hv_b, hv_c = [], [], []
    lv_a, lv_b, lv_c = [], [], []
    i_neutral: List[float] = []
    phase_angles = (0.0, -120.0, 120.0)
    tap_factor = 1.0 + meta["oltc_tap"] * 0.0125

    for k in range(N_SAMPLES):
        ms = (k * 1000.0) / FS_HZ
        t = ms / 1000.0
        t_rel = max(0.0, (ms - ONSET_MS) / 1000.0)
        active = ms >= ONSET_MS
        t_ms.append(round(ms, 3))

        # Pre-fault balanced nominal load (0.85 pu HV entering, LV leaving => -0.85 pu shifted +30° on Dyn11!)
        load_mag = 0.85
        pre_hv = [_sin_ph(load_mag, t, ang - 18.0) for ang in phase_angles]
        # LV leads HV by +30° and leaves zone (+180°) => ang - 18 + 30 + 180 = ang + 192°
        pre_lv = [_sin_ph(load_mag * tap_factor, t, ang + 192.0) for ang in phase_angles]

        in_val = 0.0

        if not active:
            ha, hb, hc = pre_hv
            la, lb, lc = pre_lv
        elif key == "internal_3p_fault":
            # Strong HV feed (4.8 pu) + LV back-feed (1.4 pu) BOTH entering tank (lagging -78°)
            ramp = min(1.0, t_rel / 0.004)
            ha = _sin_ph(4.8 * ramp, t, -78.0) + pre_hv[0] * (1.0 - ramp)
            hb = _sin_ph(4.8 * ramp, t, -198.0) + pre_hv[1] * (1.0 - ramp)
            hc = _sin_ph(4.8 * ramp, t, 42.0) + pre_hv[2] * (1.0 - ramp)
            # LV back-feed enters zone with +30° Dyn11 lead (-48°)!
            la = _sin_ph(1.4 * ramp, t, -48.0)
            lb = _sin_ph(1.4 * ramp, t, -168.0)
            lc = _sin_ph(1.4 * ramp, t, 72.0)
        elif key == "turn_to_turn_5pct":
            # Subtle shorted-turn winding fault on Phase A (HV increases +0.34 pu on A, unbalanced!)
            ha = pre_hv[0] + _sin_ph(0.28, t, -68.0)
            hb = pre_hv[1]
            hc = pre_hv[2]
            la, lb, lc = pre_lv
        elif key == "external_through_ct_sat":
            # Massive 5.8 pu external feeder fault: HV enters, LV leaves (-180° + 30°)
            # Asymmetric DC offset causes severe LV Phase A/B CT saturation during cycles 2..6!
            sat_decay = math.exp(-t_rel / 0.048)
            ha = _sin_ph(5.8, t, -82.0)
            hb = _sin_ph(5.8, t, -202.0)
            hc = _sin_ph(5.8, t, 38.0)
            dc_a = 4.6 * sat_decay
            dc_b = -3.8 * sat_decay
            raw_la = _sin_ph(5.8, t, 128.0) + dc_a
            raw_lb = _sin_ph(5.8, t, 8.0) + dc_b
            raw_lc = _sin_ph(5.8, t, -112.0)
            # Soft clipping on saturated LV CT (loses ~32-40% fundamental on peak half-cycles -> I_diff spikes past Slope 1!)
            sat_lvl = 5.4
            la = raw_la if abs(raw_la) < sat_lvl else math.copysign(sat_lvl + 0.15 * (abs(raw_la) - sat_lvl), raw_la)
            lb = raw_lb if abs(raw_lb) < sat_lvl else math.copysign(sat_lvl + 0.18 * (abs(raw_lb) - sat_lvl), raw_lb)
            lc = raw_lc
        elif key == "magnetizing_inrush":
            # Energized from HV only (LV open = 0!). Classic unipolar half-sine inrush peaks w/ dead-angle dwell & H2 ~ 44%!
            env = math.exp(-t_rel / 0.24)
            def inrush_wave(ang_deg: float, amp: float) -> float:
                s = math.sin(W * t + math.radians(ang_deg))
                # Half-wave rectified + slight negative tail produces authentic ~42% H2 & ~28% dead angle!
                val = (s + 0.42 * math.sin(2.0 * W * t + 2.0 * math.radians(ang_deg)) + 0.14 * math.sin(3.0 * W * t + 3.0 * math.radians(ang_deg)))
                if s < -0.35:
                    return 0.02 * amp * env * s  # Flat dead-angle dwell near zero!
                return max(0.0, val) * amp * env

            ha = inrush_wave(0.0, 2.25)
            hb = inrush_wave(-120.0, 1.35)
            hc = inrush_wave(120.0, 1.65)
            la = lb = lc = 0.0
        elif key == "overexcitation_v_over_f":
            # 1.24 pu V/f symmetrical overfluxing: rich odd 5th harmonic (~42%) + modest 3rd!
            ha = pre_hv[0] + _sin_ph(0.75, t, -85.0) + _sin_ph(0.32, t, -85.0 * 5.0)
            hb = pre_hv[1] + _sin_ph(0.75, t, -205.0) + _sin_ph(0.32, t, -205.0 * 5.0)
            hc = pre_hv[2] + _sin_ph(0.75, t, 35.0) + _sin_ph(0.32, t, 35.0 * 5.0)
            # Note: need explicit 5*W*t!
            def ov_h(ang_deg: float, p_load: float) -> float:
                th = W * t + math.radians(ang_deg)
                return p_load + 0.85 * math.sin(th) + 0.38 * math.sin(5.0 * th) + 0.09 * math.sin(7.0 * th)
            ha = ov_h(-85.0, pre_hv[0])
            hb = ov_h(-205.0, pre_hv[1])
            hc = ov_h(35.0, pre_hv[2])
            la, lb, lc = pre_lv
        elif key == "earth_fault_64ref":
            # Internal ground fault 15% up the LV Yn winding: neutral CT sees huge 0.85 pu earth fault,
            # while terminal HV sees small ~0.13 pu transformed delta bump (below 87T minimum 0.25 pu!).
            ha = pre_hv[0] + _sin_ph(0.11, t, -75.0)
            hb = pre_hv[1] - _sin_ph(0.11, t, -75.0)
            hc = pre_hv[2]
            la = pre_lv[0] + _sin_ph(0.18, t, -45.0)
            lb = pre_lv[1]
            lc = pre_lv[2]
            # Neutral CT current returning into faulted LV star winding (opposite sense to 3I0 sum for internal!)
            in_val = _sin_ph(0.88, t, 135.0)
        else:  # ct_ratio_tap_mismatch
            ha, hb, hc = pre_hv
            la, lb, lc = pre_lv

        hv_a.append(round(ha, 4))
        hv_b.append(round(hb, 4))
        hv_c.append(round(hc, 4))
        lv_a.append(round(la, 4))
        lv_b.append(round(lb, 4))
        lv_c.append(round(lc, 4))
        i_neutral.append(round(in_val, 4))

    return {
        "key": key,
        "meta": meta,
        "fs_hz": FS_HZ,
        "freq_hz": FREQ_HZ,
        "t_ms": t_ms,
        "hv": {"a": hv_a, "b": hv_b, "c": hv_c},
        "lv": {"a": lv_a, "b": lv_b, "c": lv_c},
        "i_neutral": i_neutral,
    }
