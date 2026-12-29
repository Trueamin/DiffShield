"""Numerical differential-relay DSP: Full-Cycle DFT, harmonics, dead-angle dwell & Fortescue transform."""

from __future__ import annotations

import cmath
import math
from typing import Any, Dict, List, Tuple

ALPHA = cmath.rect(1.0, math.radians(120.0))
ALPHA2 = ALPHA * ALPHA


def abc_to_seq(a: complex, b: complex, c: complex) -> Tuple[complex, complex, complex]:
    """Fortescue transform returning (I0, I1, I2)."""
    s0 = (a + b + c) / 3.0
    s1 = (a + ALPHA * b + ALPHA2 * c) / 3.0
    s2 = (a + ALPHA2 * b + ALPHA * c) / 3.0
    return s0, s1, s2


def seq_to_abc(s0: complex, s1: complex, s2: complex) -> Tuple[complex, complex, complex]:
    return (s0 + s1 + s2, s0 + ALPHA2 * s1 + ALPHA * s2, s0 + ALPHA * s1 + ALPHA2 * s2)


def dft_harmonic(samples: List[float], start_idx: int, fs_hz: float, freq_hz: float = 50.0, order: int = 1) -> complex:
    """Compute RMS phasor at the given harmonic order over one full fundamental cycle."""
    spc = max(8, int(round(fs_hz / freq_hz)))
    end = min(len(samples), start_idx + spc)
    n_eff = end - start_idx
    if n_eff < 8:
        return 0j
    re_s = 0.0
    im_s = 0.0
    scale = math.sqrt(2.0) / n_eff
    for k in range(n_eff):
        ang = 2.0 * math.pi * order * k / spc
        x = samples[start_idx + k]
        re_s += x * math.sin(ang)
        im_s += x * math.cos(ang)
    return complex(scale * re_s, scale * im_s)


def harmonic_spectrum(samples: List[float], start_idx: int, fs_hz: float, freq_hz: float = 50.0, max_order: int = 7) -> Dict[str, Any]:
    """Return RMS magnitudes and % of fundamental for orders 1..max_order plus THD."""
    h1_c = dft_harmonic(samples, start_idx, fs_hz, freq_hz, order=1)
    h1 = abs(h1_c)
    orders: List[Dict[str, Any]] = []
    sq_sum = 0.0
    for order in range(1, max_order + 1):
        mag = abs(dft_harmonic(samples, start_idx, fs_hz, freq_hz, order=order))
        pct = (mag * 100.0 / h1) if h1 > 1e-4 else 0.0
        orders.append({"order": order, "mag_pu": round(mag, 4), "pct_h1": round(pct, 2)})
        if order >= 2:
            sq_sum += mag * mag
    thd_pct = (math.sqrt(sq_sum) * 100.0 / h1) if h1 > 1e-4 else 0.0
    return {
        "h1_pu": round(h1, 4),
        "h2_pct": orders[1]["pct_h1"] if len(orders) > 1 else 0.0,
        "h3_pct": orders[2]["pct_h1"] if len(orders) > 2 else 0.0,
        "h5_pct": orders[4]["pct_h1"] if len(orders) > 4 else 0.0,
        "thd_pct": round(thd_pct, 2),
        "orders": orders,
    }


def dead_angle_dwell_pct(samples: List[float], start_idx: int, fs_hz: float, freq_hz: float = 50.0, threshold_pu: float = 0.08) -> float:
    """Measure % of one fundamental cycle dwelling near zero (classic inrush gap indicator!)."""
    spc = max(8, int(round(fs_hz / freq_hz)))
    seg = samples[start_idx:min(len(samples), start_idx + spc)]
    if not seg:
        return 0.0
    peak = max((abs(x) for x in seg), default=0.0)
    if peak < 0.05:
        return 0.0
    low_cnt = sum(1 for x in seg if abs(x) <= max(threshold_pu, 0.06 * peak))
    return round((low_cnt * 100.0) / len(seg), 1)
