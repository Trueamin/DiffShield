#!/usr/bin/env python3
"""DiffShield — Transformer & Busbar Differential Protection (ANSI 87T/87B/87Q/64REF/24) Workbench."""

from __future__ import annotations

import argparse
import json
import os
import sys
import webbrowser

from diffshield import __version__
from diffshield.cli import format_matrix
from diffshield.engine import analyze_scenario, run_all_scenarios_matrix
from diffshield.exporters import export_latex_table, export_markdown_report, export_matlab_script, export_sarif, export_trajectory_csv
from diffshield.relay87 import Relay87Config
from diffshield.scenarios import SCENARIO_CATALOG
from diffshield.server import DiffShieldState, create_server
from diffshield.store import ShieldStore


def parse_args(argv=None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="diffshield",
        description="Industrial Transformer & Busbar Differential Protection (87T/87B/87Q/64REF/24) Workbench by Trueamin.",
    )
    p.add_argument("--version", action="version", version=f"DiffShield {__version__}")
    p.add_argument("--demo", action="store_true", help="Evaluate all 7 transformer differential scenarios & print matrix")
    p.add_argument("--scenario", choices=list(SCENARIO_CATALOG.keys()), default="external_through_ct_sat", help="Scenario for detail exports")
    p.add_argument("--k1", type=float, default=0.30, help="Slope 1 ratio (default: 0.30)")
    p.add_argument("--k2", type=float, default=0.75, help="Slope 2 ratio (default: 0.75)")
    p.add_argument("--h2", type=float, default=15.0, help="2nd harmonic block threshold %% (default: 15.0)")
    p.add_argument("--h5", type=float, default=35.0, help="5th harmonic block threshold %% (default: 35.0)")
    p.add_argument("--db", default="diffshield.db", help="SQLite3 WAL history DB path")
    p.add_argument("--export-md", metavar="FILE", help="Export Markdown verification report")
    p.add_argument("--export-matlab", metavar="FILE", help="Export MATLAB dual-slope verification script (.m)")
    p.add_argument("--export-latex", metavar="FILE", help="Export IEEEtran LaTeX summary table (.tex)")
    p.add_argument("--export-csv", metavar="FILE", help="Export dynamic trajectory CSV")
    p.add_argument("--export-sarif", metavar="FILE", help="Export SARIF 2.1.0 findings")
    p.add_argument("--export-json", metavar="FILE", help="Export full JSON bundle")
    p.add_argument("--host", default="127.0.0.1", help="Web workbench bind host (default: 127.0.0.1)")
    p.add_argument("--port", type=int, default=8108, help="Web workbench port (default: 8108)")
    p.add_argument("--open", action="store_true", help="Open Transformer Differential Workbench in browser")
    p.add_argument("--no-color", action="store_true", help="Disable ANSI color codes")
    return p.parse_args(argv)


def _save_exports(args: argparse.Namespace, rep: dict, matrix: list) -> None:
    def wr(path, data: bytes, label: str):
        if path:
            with open(os.path.abspath(path), "wb") as fh:
                fh.write(data)
            print(f"Exported {label} -> {path} ({len(data):,} B)")
    wr(args.export_md, export_markdown_report(rep, matrix).encode("utf-8"), "Markdown report")
    wr(args.export_matlab, export_matlab_script(rep).encode("utf-8"), "MATLAB script")
    wr(args.export_latex, export_latex_table(matrix).encode("utf-8"), "LaTeX table")
    wr(args.export_csv, export_trajectory_csv(rep), "Trajectory CSV")
    wr(args.export_sarif, export_sarif(matrix), "SARIF 2.1.0")
    wr(args.export_json, json.dumps({"report": rep, "matrix": matrix}, indent=2).encode("utf-8"), "Analysis JSON")


def main(argv=None) -> int:
    args = parse_args(argv)
    cfg = Relay87Config(k1_slope=args.k1, k2_slope=args.k2, h2_block_pct=args.h2, h5_block_pct=args.h5)
    any_cli = args.demo or any([args.export_md, args.export_matlab, args.export_latex, args.export_csv, args.export_sarif, args.export_json])
    if any_cli:
        matrix = run_all_scenarios_matrix()
        rep = analyze_scenario(args.scenario, cfg)
        print(format_matrix(matrix, use_color=not args.no_color))
        _save_exports(args, rep, matrix)
        return 0

    store = ShieldStore(args.db)
    state = DiffShieldState(store, initial_key=args.scenario)
    srv = create_server(state, host=args.host, port=args.port)
    url = f"http://{args.host}:{srv.server_address[1]}"
    print(f"DiffShield v{__version__} // Transformer & Busbar Differential Lab listening on {url}")
    print(f"Loaded 125 MVA 230/63 kV (Dyn11) · {len(SCENARIO_CATALOG)} scenarios + ANSI 87B Busbar check.")
    print("Press Ctrl+C to stop.")
    if args.open:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nDiffShield stopped.")
    finally:
        srv.server_close()
        store.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
