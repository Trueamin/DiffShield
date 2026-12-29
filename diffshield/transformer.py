"""Power transformer parameters & IEC 60076 vector-group phase/zero-sequence compensation matrices."""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass
from typing import Dict, List, Tuple

SQRT3 = math.sqrt(3.0)


@dataclass(frozen=True)
class TransformerSpec:
    name: str
    mva_rating: float
    v_hv_kv: float
    v_lv_kv: float
    vector_group: str      # Dyn11 | Dyn1 | Yd1 | Ynyn0 | Dd0
    z_leak_pu: float       # Leakage reactance p.u.
    ct_hv_ratio: float     # e.g. 400 -> 400:1 or 400:5 normalized in p.u.
    ct_lv_ratio: float     # e.g. 1200 -> 1200:5
    oltc_step_pct: float = 1.25
    freq_hz: float = 50.0

    @property
    def i_rated_hv_a(self) -> float:
        return (self.mva_rating * 1000.0) / (SQRT3 * self.v_hv_kv)

    @property
    def i_rated_lv_a(self) -> float:
        return (self.mva_rating * 1000.0) / (SQRT3 * self.v_lv_kv)


DEFAULT_TX = TransformerSpec(
    name="T1 125 MVA 230/63 kV (Dyn11)",
    mva_rating=125.0,
    v_hv_kv=230.0,
    v_lv_kv=63.0,
    vector_group="Dyn11",
    z_leak_pu=0.125,
    ct_hv_ratio=400.0,
    ct_lv_ratio=1200.0,
    oltc_step_pct=1.25,
    freq_hz=50.0,
)

# Clock-number phase shift of LV relative to HV (standard IEC 60076: lag by clock * 30 deg)
# Dyn11 -> LV leads HV by 30 deg (+30 deg); Yd1/Dyn1 -> LV lags HV by 30 deg (-30 deg).
VECTOR_GROUPS: Dict[str, Dict[str, object]] = {
    "Dyn11": {
        "clock": 11,
        "lv_shift_deg": 30.0,       # LV leads HV by +30 deg
        "hv_winding": "D",
        "lv_winding": "Yn",
        "zero_seq_trap": True,
        "desc": "HV Delta / LV Grounded Wye — LV leads HV by +30°",
    },
    "Dyn1": {
        "clock": 1,
        "lv_shift_deg": -30.0,      # LV lags HV by -30 deg
        "hv_winding": "D",
        "lv_winding": "Yn",
        "zero_seq_trap": True,
        "desc": "HV Delta / LV Grounded Wye — LV lags HV by -30°",
    },
    "Yd1": {
        "clock": 1,
        "lv_shift_deg": -30.0,
        "hv_winding": "Y",
        "lv_winding": "d",
        "zero_seq_trap": True,
        "desc": "HV Wye / LV Delta — LV lags HV by -30°",
    },
    "Ynyn0": {
        "clock": 0,
        "lv_shift_deg": 0.0,
        "hv_winding": "Yn",
        "lv_winding": "Yn",
        "zero_seq_trap": False,
        "desc": "HV Grounded Wye / LV Grounded Wye — 0° shift",
    },
    "Dd0": {
        "clock": 0,
        "lv_shift_deg": 0.0,
        "hv_winding": "D",
        "lv_winding": "d",
        "zero_seq_trap": True,
        "desc": "HV Delta / LV Delta — 0° shift",
    },
}


def compensate_phase_and_zero_seq(
    ia: complex,
    ib: complex,
    ic: complex,
    setting_group: str = "Dyn11",
    side: str = "LV",
) -> Tuple[complex, complex, complex]:
    """Apply numerical relay 3x3 vector-group phase & zero-sequence removal matrix.

    For Dyn11 (LV leads HV by +30°):
      - Apply Clarke/delta matrix to LV (Y-grounded) currents to eliminate I0 and shift -30° onto HV frame:
        I_comp_A = (Ia - Ib) / sqrt(3)  [magnitude 1.0, phase -30° for positive-sequence!]
        I_comp_B = (Ib - Ic) / sqrt(3)
        I_comp_C = (Ic - Ia) / sqrt(3)
    For Dyn1 / Yd1 (LV lags HV by -30°):
      - Shift +30° via (Ia - Ic) / sqrt(3) cyclic transform.
    For Ynyn0:
      - Zero-sequence elimination only: I_comp = I - (Ia+Ib+Ic)/3.
    """
    grp = setting_group if setting_group in VECTOR_GROUPS else "Dyn11"
    if side.upper() == "HV":
        # HV Delta winding naturally traps zero-sequence internally; pass HV reference frame through
        if grp in ("Ynyn0", "Yd1"):
            i0 = (ia + ib + ic) / 3.0
            return ia - i0, ib - i0, ic - i0
        return ia, ib, ic

    # LV side transformation into HV reference frame
    # Note: for positive sequence (A=0°, B=-120°, C=+120°):
    #   (Ia - Ic)/sqrt(3) = 1 ∠ -30°  (cancels Dyn11 LV +30° lead!)
    #   (Ia - Ib)/sqrt(3) = 1 ∠ +30°  (cancels Dyn1/Yd1 LV -30° lag!)
    if grp == "Dyn11":
        return (ia - ic) / SQRT3, (ib - ia) / SQRT3, (ic - ib) / SQRT3
    if grp == "Dyn1":
        return (ia - ib) / SQRT3, (ib - ic) / SQRT3, (ic - ia) / SQRT3
    if grp == "Yd1":
        return (ia - ib) / SQRT3, (ib - ic) / SQRT3, (ic - ia) / SQRT3
    if grp == "Ynyn0":
        i0 = (ia + ib + ic) / 3.0
        return ia - i0, ib - i0, ic - i0
    # Dd0
    return ia, ib, ic


def compensation_matrix_display(setting_group: str = "Dyn11") -> List[List[str]]:
    """Return human-readable symbolic 3x3 LV compensation matrix entries for UI & docs."""
    if setting_group == "Dyn11":
        return [[" 1/√3", "  0  ", "-1/√3"], ["-1/√3", " 1/√3", "  0  "], ["  0  ", "-1/√3", " 1/√3"]]
    if setting_group in ("Dyn1", "Yd1"):
        return [[" 1/√3", "-1/√3", "  0  "], ["  0  ", " 1/√3", "-1/√3"], ["-1/√3", "  0  ", " 1/√3"]]
    if setting_group == "Ynyn0":
        return [[" 2/3 ", "-1/3 ", "-1/3 "], ["-1/3 ", " 2/3 ", "-1/3 "], ["-1/3 ", "-1/3 ", " 2/3 "]]
    return [["  1  ", "  0  ", "  0  "], ["  0  ", "  1  ", "  0  "], ["  0  ", "  0  ", "  1  "]]
