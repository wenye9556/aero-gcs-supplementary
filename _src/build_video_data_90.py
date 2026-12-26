# -*- coding: utf-8 -*-
"""Build the data payload for the 90 s Aero-GCS video (EN/ZH scene).

Data sources (all inside the authoritative Aero-GCS project or the site's own
replayed viewer data; no machine-specific paths):
  * final certificates: results/logs/large_instance_certificates.json
  * historical planar-versus-3D diagnostic: results/logs/p5_lambda2_channels.json
  * final replayed routes/cities: _src/viewer_data/{cell}.json
  * illustrative 11-customer SG60 sortie: _src/video_pair_sg60.json, replayed
    by the current height-layer oracle.
"""
import json
import math
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
_CANDIDATES = [REPO_ROOT.parent, REPO_ROOT.parent / "project_2_uav_continuous_height"]
PROJECT_DIR = Path(os.environ.get(
    "AERO_PROJECT_DIR",
    next((p for p in _CANDIDATES if (p / "data" / "instances").is_dir()), _CANDIDATES[0])))
SRC_DIR = PROJECT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from aero_gcs.online import OnlineArcOracle, buildings_from_data  # noqa: E402

CITY_DIR = Path(os.environ.get("AERO_CITY_DIR", PROJECT_DIR / "data" / "instances"))
LOG_DIR = Path(os.environ.get("AERO_LOG_DIR", PROJECT_DIR / "results" / "logs"))
CERT_PATH = Path(os.environ.get(
    "AERO_CERTIFICATES", LOG_DIR / "large_instance_certificates.json"))
OUT = HERE / "video_data_90.json"
VIEW = HERE / "viewer_data"

CITIES = {
    "sg": ("singapore_marinabay", "Singapore Marina Bay", "SG"),
    "sz": ("shenzhen_futian", "Shenzhen Futian", "SZ"),
    "sh": ("shanghai_lujiazui", "Shanghai Lujiazui", "SH"),
}
SCALES = (60, 90, 120)
E_MAX = 360.0
PLANNER_KW = dict(profile_mode="lp", candidate_mode="height_layers",
                  lp_top_k=0, n_segments=60,
                  tangent_candidates=True, tangent_max_caps=None)
BRANCHES = ("direct", "overtop", "bypass")


def load(p):
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)


def norm_branch(b):
    b = str(b).replace("legacy_fallback_", "")
    if b in BRANCHES:
        return b
    if b.startswith("host_detour") or b.startswith("layer"):
        return "bypass"
    return "direct"


def route_payload(oracle, sequence):
    pos = [tuple(float(v) for v in c["pos"]) for c in oracle.customers]
    rep = oracle.replay_route([int(v) for v in sequence], include_trajectory=True)
    points, s = [], 0.0
    flight_branch = {b: 0.0 for b in BRANCHES}
    for leg_idx, leg in enumerate(rep["legs"]):
        u, v = int(leg["u"]), int(leg["v"])
        br = norm_branch(leg["branch"])
        poly = leg.get("polyline_3d") or [pos[u], pos[v]]
        for k, (x, y, z) in enumerate(poly):
            if k:
                s += math.hypot(poly[k][0] - poly[k - 1][0],
                                poly[k][1] - poly[k - 1][1])
            points.append({
                "x": round(float(x), 2), "y": round(float(y), 2),
                "z": round(float(z), 2), "s": round(s, 2),
                "branch": br, "load_g": round(float(leg["load_g"]), 1),
                "leg": leg_idx,
                "kJ": round(float(leg["flight_J"]) / 1000.0, 4),
            })
        flight_branch[br] += float(leg["flight_J"]) / 1000.0
    flight_kj = sum(flight_branch.values())
    hover_kj = sum(float(l["hover_J"]) for l in rep["legs"]) / 1000.0
    return {
        "sequence": [int(v) for v in sequence],
        "energy_kJ": round(float(rep["total_J"]) / 1000.0, 3),
        "flight_kJ": round(flight_kj, 3),
        "hover_kJ": round(hover_kj, 3),
        "flight_by_branch_kJ": {b: round(v, 3) for b, v in flight_branch.items()},
        "points": points,
        "total_s": round(s, 1),
    }


def svg_geometry(polys, route_pts=None, W=320, H=232, pad=14):
    xs = [p[0] for poly in polys for p in poly]
    ys = [p[1] for poly in polys for p in poly]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    s = min((W - 2 * pad) / max(1e-6, x1 - x0), (H - 2 * pad) / max(1e-6, y1 - y0))
    ox = (W - (x1 - x0) * s) / 2 - x0 * s
    oy = (H - (y1 - y0) * s) / 2 - y0 * s

    def tf(x, y):
        return (x * s + ox, H - (y * s + oy))
    parts = []
    for poly in polys:
        pts = [tf(x, y) for (x, y) in poly]
        if len(pts) < 3:
            continue
        parts.append("M" + " L".join(f"{px:.1f},{py:.1f}" for px, py in pts) + "Z")
    rpath = ""
    if route_pts:
        pts = [tf(x, y) for (x, y) in route_pts]
        rpath = "M" + " L".join(f"{px:.1f},{py:.1f}" for px, py in pts)
    return " ".join(parts), rpath


def main():
    certs = load(CERT_PATH)
    p5 = load(LOG_DIR / "p5_lambda2_channels.json")
    pair = load(HERE / "video_pair_sg60.json")

    # Illustrative single sortie, replayed under the current height-layer oracle.
    gis_sg = load(CITY_DIR / "singapore_marinabay_60nodes.json")
    oracle = OnlineArcOracle(gis_sg["customers"], buildings_from_data(gis_sg),
                             planner_mode="height_layers",
                             planner_kwargs=dict(PLANNER_KW))
    L2 = route_payload(oracle, pair["L2_sequence"])
    L3 = route_payload(oracle, pair["L3_sequence"])
    l2_kj = L2["energy_kJ"]
    l3_kj = L3["energy_kJ"]
    planar_2d = float(pair["planar_estimate_2D_kJ"])

    # Fleet diagnostic: L1 planar estimate, L2 3D replay, L3 final certified UB.
    fleet = []
    for ab, (cid, clabel, short) in CITIES.items():
        for n in SCALES:
            cell = f"{ab}_{n}"
            d = p5[cell]
            rs = d["route_stats"]
            cert = certs["instances"][cell]
            l1 = float(d["S1_planar_kJ"])
            l2 = float(d["S2_replay_kJ"])
            l3 = float(cert["ub_kJ"])
            fleet.append({
                "cell": cell, "city": clabel, "short": short, "n": n,
                "L1": round(l1, 2), "L2": round(l2, 2), "L3": round(l3, 2),
                "ratio": round(l2 / l1, 3),
                "breaches": int(rs["S2_over_Emax"]),
                "routes": len(cert["routes"]),
                "historical_routes": int(rs["routes_n"]),
                "max_route": round(float(rs["S2_route_max_kJ"]), 2),
                "max_util": round(100.0 * float(rs["S2_route_max_kJ"]) / E_MAX, 1),
                "certified_max_route": round(float(cert["ub_max_route_kJ"]), 2),
                "object_note": "L1/L2 are the historical 21-anchor planar-replay diagnostic; L3 is the final open-interval feasible UB (different cost object).",
            })

    # Energy structure: historical 2D plan replay (p5) vs final 3D dispatch (viewer).
    channels = {}
    for ab in ("sg", "sz", "sh"):
        cell = f"{ab}_60"
        d2 = p5[cell]
        v3 = load(VIEW / f"{cell}.json")
        h3 = sum(float(r["hover_kJ"]) for r in v3["routes"])
        b3 = {b: sum(float(r["flight_by_branch_kJ"].get(b, 0.0)) for r in v3["routes"])
              for b in BRANCHES}
        f3 = sum(b3.values())

        def shares(h, f, direct, overtop, bypass):
            total = h + f
            return {
                "hover": round(100.0 * h / total, 1),
                "hover_kJ": round(h, 1), "flight_kJ": round(f, 1),
                "direct": round(100.0 * direct / f, 1),
                "overtop": round(100.0 * overtop / f, 1),
                "bypass": round(100.0 * bypass / f, 1),
                "direct_kJ": round(direct, 1),
                "overtop_kJ": round(overtop, 1),
                "bypass_kJ": round(bypass, 1),
                "total_kJ": round(total, 1),
            }
        channels[cell] = {
            "city": CITIES[ab][1],
            "two_d": shares(float(d2["hover_kJ"]), float(d2["flight_kJ"]),
                            float(d2["flight_direct_kJ"]),
                            float(d2["flight_overtop_kJ"]),
                            float(d2["flight_bypass_kJ"])),
            "three_d": shares(h3, f3, b3["direct"], b3["overtop"], b3["bypass"]),
        }

    # Three city cards (real footprints, one final route, 60-node planar/3D ratio).
    cities = []
    for ab, (cid, clabel, short) in CITIES.items():
        gis = load(CITY_DIR / f"{cid}_60nodes.json")
        polys = [(b.get("vertices") or b.get("polygon") or []) for b in gis["buildings"]]
        polys = [p for p in polys if len(p) >= 3]
        v3 = load(VIEW / f"{ab}_60.json")
        longest = max(v3["routes"], key=lambda r: float(r["energy_kJ"]))
        rpts = [tuple(float(v) for v in gis["customers"][int(i)]["pos"][:2])
                for i in longest["sequence"]]
        path, rpath = svg_geometry(polys, rpts)
        hs = [float(b.get("height", b.get("z_max", 0))) for b in gis["buildings"]]
        cell = f"{ab}_60"
        ratio = float(p5[cell]["S2_replay_kJ"]) / float(p5[cell]["S1_planar_kJ"])
        cities.append({
            "id": ab, "label": clabel, "short": short,
            "buildings": len(gis["buildings"]),
            "mean_h": round(sum(hs) / len(hs), 1),
            "max_h": round(max(hs), 1),
            "share_gt150": round(100.0 * sum(1 for h in hs if h > 150) / len(hs), 1),
            "ratio": round(ratio, 3),
            "delta_pct": round(100.0 * (ratio - 1.0), 1),
            "hover_share": channels[cell]["three_d"]["hover"],
            "max_route": round(float(certs["instances"][cell]["ub_max_route_kJ"]), 1),
            "gap_pct": round(float(certs["instances"][cell]["gap_pct"]), 2),
            "svg_path": path, "route_path": rpath,
            "route_energy": round(float(longest["energy_kJ"]), 1),
        })

    cert_rows = []
    for ab, (cid, clabel, short) in CITIES.items():
        for n in SCALES:
            cell = f"{ab}_{n}"
            e = certs["instances"][cell]
            cert_rows.append({
                "cell": cell, "city": clabel, "short": short, "n": n,
                "lb_kJ": round(float(e["lb_kJ"]), 2),
                "ub_kJ": round(float(e["ub_kJ"]), 2),
                "gap_pct": round(float(e["gap_pct"]), 3),
            })
    gaps = [c["gap_pct"] for c in cert_rows]
    ratios = [f["ratio"] for f in fleet]
    headline = {
        "single_2d": round(planar_2d, 1),
        "single_3d_exec": round(l2_kj, 1),
        "single_3d_opt": round(l3_kj, 1),
        "single_ratio": round(l2_kj / planar_2d, 2),
        "single_d_pct": round(100.0 * (l2_kj - l3_kj) / l2_kj, 1),
        "fleet_ratio_min": min(ratios),
        "fleet_ratio_max": max(ratios),
        "breaches": sum(f["breaches"] for f in fleet),
        "routes_2d": sum(f["historical_routes"] for f in fleet),
        "worst_route": max(f["max_route"] for f in fleet),
        "certified_max_route": max(f["certified_max_route"] for f in fleet),
        "gap_min": round(min(gaps), 2),
        "gap_max": round(max(gaps), 2),
        "gap_mean": round(sum(gaps) / len(gaps), 2),
        "lb_min": math.floor(min(float(certs["instances"][x["cell"]]["lb_kJ"]) for x in cert_rows) * 100 + 1e-9) / 100,
        "lb_max": math.floor(max(float(certs["instances"][x["cell"]]["lb_kJ"]) for x in cert_rows) * 100 + 1e-9) / 100,
        "ub_min": math.ceil(min(float(certs["instances"][x["cell"]]["ub_kJ"]) for x in cert_rows) * 100 - 1e-9) / 100,
        "ub_max": math.ceil(max(float(certs["instances"][x["cell"]]["ub_kJ"]) for x in cert_rows) * 100 - 1e-9) / 100,
        "sg60_lb": math.floor(float(certs["instances"]["sg_60"]["lb_kJ"]) * 100 + 1e-9) / 100,
        "sg60_ub": math.ceil(float(certs["instances"]["sg_60"]["ub_kJ"]) * 100 - 1e-9) / 100,
        "sg60_gap": round(float(certs["instances"]["sg_60"]["gap_pct"]), 2),
    }

    out = {
        "city": "Singapore Marina Bay",
        "n": 60,
        "customers": gis_sg["customers"],
        "L2": L2, "L3": L3,
        "planar_2D_kJ": round(planar_2d, 4),
        "battery_limit_kJ": E_MAX,
        "fleet": fleet,
        "channels": channels,
        "cities": cities,
        "certificate": cert_rows,
        "headline": headline,
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")),
                   encoding="utf-8")
    print("wrote", OUT)
    print("headline", json.dumps(headline, ensure_ascii=False))


if __name__ == "__main__":
    main()
