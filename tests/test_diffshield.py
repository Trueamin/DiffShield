"""Unit & integration test suite for DiffShield (stdlib-only)."""

from __future__ import annotations

import cmath
import json
import math
import os
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from diffshield.busbar import simulate_busbar_87b
from diffshield.engine import analyze_scenario, run_all_scenarios_matrix
from diffshield.relay87 import Relay87Config, threshold_at_bias
from diffshield.server import DiffShieldState, create_server
from diffshield.store import ShieldStore
from diffshield.transformer import compensate_phase_and_zero_seq


class TestDifferentialPhysics(unittest.TestCase):
    def test_dyn11_matrix_cancels_phase_shift_and_zero_seq(self):
        # Balanced HV at -18 deg, LV leaving (+180) and leading (+30) => +192 deg
        hv = tuple(cmath.rect(1.0, math.radians(a - 18.0)) for a in (0, -120, 120))
        lv = tuple(cmath.rect(1.0, math.radians(a + 192.0)) for a in (0, -120, 120))
        lv_c = compensate_phase_and_zero_seq(*lv, setting_group="Dyn11", side="LV")
        for x, y in zip(hv, lv_c):
            self.assertAlmostEqual(abs(x + y), 0.0, places=9)

        # Inject pure zero-sequence I0 on LV -> must be cleanly eliminated by Dyn11 matrix!
        lv_z = (1.5 + 0j, 1.5 + 0j, 1.5 + 0j)
        lv_zc = compensate_phase_and_zero_seq(*lv_z, setting_group="Dyn11", side="LV")
        self.assertTrue(all(abs(v) < 1e-12 for v in lv_zc))

    def test_all_seven_scenarios_and_ablations(self):
        mat = {r["key"]: r for r in run_all_scenarios_matrix()}
        self.assertEqual(mat["internal_3p_fault"]["headline"], "TRIP_87T")
        self.assertEqual(mat["turn_to_turn_5pct"]["headline"], "TRIP_87Q")
        self.assertEqual(mat["external_through_ct_sat"]["headline"], "STABLE_RESTRAINED")
        self.assertEqual(mat["magnetizing_inrush"]["headline"], "BLOCKED_H2_INRUSH")
        self.assertGreater(mat["magnetizing_inrush"]["h2_pct"], 35.0)
        self.assertEqual(mat["overexcitation_v_over_f"]["headline"], "BLOCKED_H5_OVERFLUX")
        self.assertEqual(mat["overexcitation_v_over_f"]["ansi_24"], "TRIP")
        self.assertEqual(mat["earth_fault_64ref"]["headline"], "TRIP_64REF")
        self.assertEqual(mat["ct_ratio_tap_mismatch"]["headline"], "TRIP_87T")

        # Ablation: disabling Slope 2 + Harmonics causes false trip on external CT sat
        bad_ext = analyze_scenario("external_through_ct_sat", Relay87Config(use_slope2=False, use_harmonic_restraint=False))
        self.assertEqual(bad_ext["headline"], "TRIP_87T")

        # Ablation: disabling H2 blocking causes false trip on inrush
        bad_inr = analyze_scenario("magnetizing_inrush", Relay87Config(use_harmonic_restraint=False))
        self.assertEqual(bad_inr["headline"], "TRIP_87T")

    def test_busbar_87b_stability_and_internal_trip(self):
        b_ext = simulate_busbar_87b("external_f3_sat", slope_k=0.50, check_zone_en=True)
        self.assertFalse(b_ext["final_trip"])
        b_int = simulate_busbar_87b("internal_bus_fault", slope_k=0.50, check_zone_en=True)
        self.assertTrue(b_int["final_trip"])
        self.assertEqual(b_int["verdict"], "TRIP_87B")

    def test_dual_slope_piecewise_values(self):
        cfg = Relay87Config(i_pickup_pu=0.25, k1_slope=0.30, k2_slope=0.75, knee_bias_pu=2.0, i_unrest_pu=8.0)
        self.assertAlmostEqual(threshold_at_bias(0.4, cfg), 0.25, places=4)
        self.assertAlmostEqual(threshold_at_bias(1.5, cfg), 0.45, places=4)
        self.assertAlmostEqual(threshold_at_bias(4.0, cfg), 2.10, places=4)
        self.assertAlmostEqual(threshold_at_bias(15.0, cfg), 8.0, places=4)


class TestCLIAndHTTP(unittest.TestCase):
    def test_cli_demo_and_exports(self):
        script = os.path.join(ROOT_DIR, "diffshield.py")
        with tempfile.TemporaryDirectory() as tmpd:
            m_p = os.path.join(tmpd, "ds.m")
            t_p = os.path.join(tmpd, "ds.tex")
            c_p = os.path.join(tmpd, "ds.csv")
            md_p = os.path.join(tmpd, "ds.md")
            s_p = os.path.join(tmpd, "ds.sarif.json")
            r = subprocess.run(
                [sys.executable, script, "--demo", "--no-color",
                 "--export-matlab", m_p, "--export-latex", t_p, "--export-csv", c_p, "--export-md", md_p, "--export-sarif", s_p],
                check=True, capture_output=True, text=True,
            )
            self.assertIn("DIFFSHIELD", r.stdout)
            self.assertNotIn("\033[", r.stdout)
            for fp in (m_p, t_p, c_p, md_p, s_p):
                self.assertGreater(os.path.getsize(fp), 200)
            with open(s_p, encoding="utf-8") as fh:
                self.assertEqual(json.loads(fh.read())["version"], "2.1.0")

    def test_http_api_and_security(self):
        store = ShieldStore(":memory:")
        st = DiffShieldState(store)
        srv = create_server(st, "127.0.0.1", 0)
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        th = threading.Thread(target=srv.serve_forever, daemon=True)
        th.start()
        try:
            def req(path, method="GET", body=None):
                data = json.dumps(body).encode("utf-8") if body is not None else None
                hdrs = {"Content-Type": "application/json"} if data is not None else {}
                rq = urllib.request.Request(base + path, data=data, headers=hdrs, method=method)
                try:
                    with urllib.request.urlopen(rq, timeout=5) as resp:
                        return resp.status, dict(resp.headers), resp.read()
                except urllib.error.HTTPError as exc:
                    return exc.code, dict(exc.headers), exc.read()

            c, hdrs, _ = req("/api/health")
            self.assertEqual(c, 200)
            self.assertEqual(hdrs.get("X-Frame-Options"), "DENY")
            self.assertIn("default-src 'self'", hdrs.get("Content-Security-Policy", ""))

            ce, _, raw_e = req("/api/evaluate", "POST", {"scenario": "magnetizing_inrush", "use_harmonic_restraint": False})
            self.assertEqual(ce, 200)
            self.assertEqual(json.loads(raw_e)["report"]["headline"], "TRIP_87T")

            ci, _, raw_i = req("/")
            self.assertEqual(ci, 200)
            self.assertIn(b"TRUEAMIN", raw_i)

            for bad in ("/../diffshield.py", "/%2e%2e/diffshield.py"):
                self.assertEqual(req(bad)[0], 404)
        finally:
            srv.shutdown()
            srv.server_close()
            store.close()


if __name__ == "__main__":
    unittest.main()
