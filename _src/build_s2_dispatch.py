# -*- coding: utf-8 -*-
"""Build S2_certified_dispatch.json from the final certificate and viewer data.

The dispatch sequences are the canonical feasible routes in
``results/logs/large_instance_certificates.json`` (all-layer HLCO-TG replay).
Per-route loads and energies are read from ``_src/viewer_data/{cell}.json``
after the online replay in ``build_viewer_data.py``.
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA = HERE / "viewer_data"
DEFAULT_CERT = ROOT.parent / "results" / "logs" / "large_instance_certificates.json"
CERT = Path(__import__("os").environ.get("AERO_CERTIFICATES", DEFAULT_CERT))
ORDER = ["sg_60", "sg_90", "sg_120", "sz_60", "sz_90", "sz_120",
         "sh_60", "sh_90", "sh_120"]


def main():
    certs = json.loads(Path(CERT).read_text(encoding="utf-8"))
    out = {}
    for cell in ORDER:
        entry = certs["instances"][cell]
        payload = json.loads((DATA / f"{cell}.json").read_text(encoding="utf-8"))
        assert payload["certificate"]["lb_kJ"] == entry["lb_kJ"]
        assert payload["certificate"]["ub_kJ"] == entry["ub_kJ"]
        assert payload["certificate"]["gap_pct"] == entry["gap_pct"]
        routes = [{
            "sequence": r["sequence"],
            "load_g": r["load_g"],
            "cost_kJ": r["energy_kJ"],
            "energy_kJ": r["energy_kJ"],
        } for r in payload["routes"]]
        total = sum(r["cost_kJ"] for r in routes)
        assert abs(total - entry["ub_kJ"]) < 0.01, (cell, total, entry["ub_kJ"])
        out[cell] = {
            "status": entry["status"],
            "lb_kJ": entry["lb_kJ"],
            "ub_kJ": entry["ub_kJ"],
            "gap_pct": entry["gap_pct"],
            "max_route_kJ": payload["battery"]["max_route_kJ"],
            "routes": routes,
        }
    path = ROOT / "S2_certified_dispatch.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                    encoding="utf-8")
    print("wrote", path, "cells", len(out))


if __name__ == "__main__":
    main()
