"""Low-impedance 4-feeder 230 kV busbar differential protection (ANSI 87B) with check-zone supervision."""

from __future__ import annotations

import cmath
import math
from typing import Any, Dict, List


def simulate_busbar_87b(
    scenario: str = "external_f3_sat",
    slope_k: float = 0.50,
    pickup_pu: float = 0.30,
    check_zone_en: bool = True,
) -> Dict[str, Any]:
    """Evaluate 4-bay 230 kV busbar (Bays 1..4) under internal vs external saturated-CT faults."""
    # All currents entering busbar are positive (p.u. on bay rated base)
    if scenario == "internal_bus_fault":
        bays = [
            {"id": "BAY-1 (Infeed 1)", "zone": "Z1", "mag": 3.40, "deg": -82.0, "ct_sat": False},
            {"id": "BAY-2 (Infeed 2)", "zone": "Z1", "mag": 2.85, "deg": -80.0, "ct_sat": False},
            {"id": "BAY-3 (Feeder 1)", "zone": "Z1", "mag": 0.40, "deg": 98.0, "ct_sat": False},
            {"id": "BAY-4 (Feeder 2)", "zone": "Z1", "mag": 0.35, "deg": 100.0, "ct_sat": False},
        ]
        fault_label = "Internal Busbar Z1 Fault (all infeeds converge)"
    elif scenario == "external_f3_sat":
        # Heavy fault on Feeder 1 (Bay 3 leaves busbar); Bay-3 CT saturates losing 38% magnitude & shifting +18 deg!
        i1 = cmath.rect(3.80, math.radians(-82.0))
        i2 = cmath.rect(3.20, math.radians(-82.0))
        i4 = cmath.rect(0.30, math.radians(98.0))
        i3_true = -(i1 + i2 + i4)
        # Simulated CT saturation distorts Bay-3 secondary output
        i3_meas = i3_true * cmath.rect(0.62, math.radians(18.0))
        bays = [
            {"id": "BAY-1 (Infeed 1)", "zone": "Z1", "mag": round(abs(i1), 2), "deg": round(math.degrees(cmath.phase(i1)), 1), "ct_sat": False},
            {"id": "BAY-2 (Infeed 2)", "zone": "Z1", "mag": round(abs(i2), 2), "deg": round(math.degrees(cmath.phase(i2)), 1), "ct_sat": False},
            {"id": "BAY-3 (Feeder 1 *SAT)", "zone": "Z1", "mag": round(abs(i3_meas), 2), "deg": round(math.degrees(cmath.phase(i3_meas)), 1), "ct_sat": True},
            {"id": "BAY-4 (Feeder 2)", "zone": "Z1", "mag": round(abs(i4), 2), "deg": round(math.degrees(cmath.phase(i4)), 1), "ct_sat": False},
        ]
        fault_label = "External Fault on Feeder 1 w/ Bay-3 CT Saturation"
    else:  # normal_load
        bays = [
            {"id": "BAY-1 (Infeed 1)", "zone": "Z1", "mag": 0.90, "deg": -18.0, "ct_sat": False},
            {"id": "BAY-2 (Infeed 2)", "zone": "Z1", "mag": 0.85, "deg": -18.0, "ct_sat": False},
            {"id": "BAY-3 (Feeder 1)", "zone": "Z1", "mag": 0.95, "deg": 162.0, "ct_sat": False},
            {"id": "BAY-4 (Feeder 2)", "zone": "Z1", "mag": 0.80, "deg": 162.0, "ct_sat": False},
        ]
        fault_label = "Balanced Normal Load (KCL Sum ≈ 0)"

    phasors = [cmath.rect(b["mag"], math.radians(b["deg"])) for b in bays]
    i_diff_vec = sum(phasors, 0j)
    i_diff = abs(i_diff_vec)
    i_bias = sum(abs(p) for p in phasors)  # Sum of magnitudes (standard busbar restraint!)
    thresh = max(pickup_pu, slope_k * i_bias)
    # Check zone uses conservative slope 0.55 to supervise against isolator image errors
    cz_thresh = max(0.35, 0.55 * i_bias)
    cz_pass = i_diff >= cz_thresh
    z1_trip = i_diff >= thresh
    final_trip = (z1_trip and cz_pass) if check_zone_en else z1_trip

    return {
        "scenario": scenario,
        "label": fault_label,
        "bays": bays,
        "i_diff_pu": round(i_diff, 3),
        "i_bias_pu": round(i_bias, 3),
        "slope_k": slope_k,
        "z1_threshold_pu": round(thresh, 3),
        "cz_threshold_pu": round(cz_thresh, 3),
        "z1_asserted": z1_trip,
        "check_zone_asserted": cz_pass,
        "check_zone_enabled": check_zone_en,
        "final_trip": final_trip,
        "verdict": "TRIP_87B" if final_trip else ("SUPPRESSED_BY_CHECKZONE" if (z1_trip and not cz_pass) else "STABLE_RESTRAINED"),
    }
