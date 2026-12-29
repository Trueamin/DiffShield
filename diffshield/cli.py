"""Emerald/Molten-Amber ANSI console formatter for DiffShield."""

from __future__ import annotations

import sys
from typing import Any, Dict, List

RST = "\033[0m"
BLD = "\033[1m"
EMR = "\033[38;2;16;185;129m"
AMB = "\033[38;2;245;158;11m"
RED = "\033[38;2;244;63;94m"
SKY = "\033[38;2;56;189;248m"
DIM = "\033[38;2;148;163;184m"


def format_matrix(matrix: List[Dict[str, Any]], use_color: bool = True) -> str:
    if not use_color or not sys.stdout.isatty():
        rst = bd = em = am = rd = sk = dm = ""
    else:
        rst, bd, em, am, rd, sk, dm = RST, BLD, EMR, AMB, RED, SKY, DIM
    lines = [
        f"{em}{bd}DIFFSHIELD v1.0.0{rst} {dm}// Transformer & Busbar Differential (87T/87B/87Q/64REF/24) · Trueamin{rst}",
        f"{dm}{'─' * 82}{rst}",
        f"  {'SCENARIO':<26} {'Ib(pu)':>6} {'Id(pu)':>6} {'H2%':>6} {'H5%':>6}  {'ELEMENTS':<15} {'VERDICT'}",
        f"  {dm}{'─' * 78}{rst}",
    ]
    for m in matrix:
        elems = []
        if m["trip_87t"]: elems.append("87T")
        if m["trip_87q"]: elems.append("87Q")
        if m["trip_64ref"]: elems.append("64REF")
        if m["ansi_24"] != "NORMAL": elems.append(f"24:{m['ansi_24']}")
        ec = ",".join(elems) or "RESTRAIN"
        vc = rd if "TRIP" in m["headline"] else (am if "BLOCK" in m["headline"] else em)
        lines.append(
            f"  {sk}{m['key']:<26}{rst} {m['i_bias_pu']:6.2f} {m['i_diff_pu']:6.2f} {m['h2_pct']:5.1f}% {m['h5_pct']:5.1f}%  {ec:<15} {vc}{bd}{m['headline']}{rst}"
        )
    return "\n".join(lines)
