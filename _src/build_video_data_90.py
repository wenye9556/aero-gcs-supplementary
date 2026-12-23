# -*- coding: utf-8 -*-
"""Build the data payload for the 90 s Aero-GCS video (all acts).

Updated for the current ``aero_gcs`` project layout and online oracle:
  * instances live in ``data/instances`` and logs in ``results/logs`` of the
    authoritative project (overridable with AERO_PROJECT_DIR / AERO_CITY_DIR /
    AERO_LOG_DIR / AERO_ABLATION; no machine-specific paths are hardcoded);
  * L2 / L3 polylines are taken from the current ``p6_matched_sg_60.json``
    (which already stores the explicit ``polyline_3d`` produced by the online
    visibility/height-layer planner); the legacy fallback uses the physics
    tangent oracle only if a polyline is absent;
  * ``p6_eta.json`` is no longer emitted by the pipeline.  If it is absent the
    city excess-ratio means (eta = payload-weighted climb work / ascending
    ideal, manuscript Eq. eta) are recomputed from the p6_matched logs;
  * all other channels (fleet 2D-vs-3D, four-channel decomposition, M1/M4
    certificate bands) are read from the same current log files.
"""
import json
import math
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PROJECT_DIR = REPO_ROOT.parent / "project_2_uav_continuous_height"
PROJECT_DIR = Path(os.environ.get("AERO_PROJECT_DIR", DEFAULT_PROJECT_DIR))
SRC_DIR = PROJECT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from aero_gcs.online import OnlineArcOracle, buildings_from_data  # noqa: E402

HERE = Path(__file__).resolve().parent
GIS_DIR = Path(os.environ.get("AERO_CITY_DIR", PROJECT_DIR / "data" / "instances"))
LOG_DIR = Path(os.environ.get("AERO_LOG_DIR", PROJECT_DIR / "results" / "logs"))
ABL_PATH = Path(os.environ.get("AERO_ABLATION", LOG_DIR / "ablation4_post.json"))
OUT = HERE / "video_data_90.json"

CITIES = {
    "sg": ("singapore_marinabay", "Singapore Marina Bay", "SG"),
    "sz": ("shenzhen_futian", "Shenzhen Futian", "SZ"),
    "sh": ("shanghai_lujiazui", "Shanghai Lujiazui", "SH"),
}
SCALES = (60, 90, 120)
E_MAX = 360.0


def load(p):
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)


def leg_geometry(oracle, p1, p2, branch):
    """Fallback 3D geometry for a leg lacking an explicit oracle polyline."""
    if branch == "bypass":
        d, path = oracle.compute_bypass_tangent(p1, p2, return_path=True)
        if path and math.isfinite(d):
            pts = [(float(x), float(y), None) for (x, y) in path]
            return interp_z(pts, p1[2], p2[2])
    if branch == "overtop":
        _, h_bar = oracle.compute_overtop_tangent(p1, p2)
        z_peak = max(float(h_bar), p1[2], p2[2])
        xa = p1[0] + (p2[0] - p1[0]) * 0.35
        ya = p1[1] + (p2[1] - p1[1]) * 0.35
        xb = p1[0] + (p2[0] - p1[0]) * 0.65
        yb = p1[1] + (p2[1] - p1[1]) * 0.65
        return [(p1[0], p1[1], p1[2]), (xa, ya, z_peak),
                (xb, yb, z_peak), (p2[0], p2[1], p2[2])]
    return [(p1[0], p1[1], p1[2]), (p2[0], p2[1], p2[2])]


def interp_z(pts, z0, z1):
    out, dist = [], 0.0
    total = sum(math.hypot(pts[k + 1][0] - pts[k][0], pts[k + 1][1] - pts[k][1])
                for k in range(len(pts) - 1)) or 1.0
    for k, (x, y, _) in enumerate(pts):
        if k:
            dist += math.hypot(pts[k][0] - pts[k - 1][0], pts[k][1] - pts[k - 1][1])
        out.append((x, y, z0 + (z1 - z0) * dist / total))
    return out


def route_payload(oracle, route, pos, energy_kj):
    """Convert one replay/route dict into the compact video-route payload.

    ``oracle`` is the current OnlineArcOracle; its inner physics oracle is only
    used if a leg arrives without ``polyline_3d``.
    """
    phys = getattr(oracle, "oracle", oracle)
    points, s = [], 0.0
    for leg_idx, leg in enumerate(route["legs"]):
        u, v = int(leg["u"]), int(leg["v"])
        branch = str(leg["branch"]).replace("legacy_fallback_", "")
        poly = leg.get("polyline_3d") or []
        if poly:
            pts = [(float(p[0]), float(p[1]), float(p[2])) for p in poly]
        else:
            pts = leg_geometry(phys, pos[u], pos[v], branch)
        for k, (x, y, z) in enumerate(pts):
            if k:
                s += math.hypot(pts[k][0] - pts[k - 1][0],
                                pts[k][1] - pts[k - 1][1])
            points.append({
                "x": round(float(x), 2), "y": round(float(y), 2),
                "z": round(float(z), 2), "s": round(s, 2),
                "branch": branch, "load_g": round(float(leg["load_g"]), 1),
                "leg": leg_idx,
                "kJ": round(float(leg["flight_J"]) / 1000.0, 3),
            })
    return {
        "sequence": [int(v) for v in route["sequence"]],
        "energy_kJ": round(float(energy_kj), 3),
        "flight_kJ": round(sum(float(l["flight_J"]) for l in route["legs"]) / 1000.0, 3),
        "hover_kJ": round(sum(float(l["hover_J"]) for l in route["legs"]) / 1000.0, 3),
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
    path = " ".join(parts)
    rpath = ""
    if route_pts:
        pts = [tf(x, y) for (x, y) in route_pts]
        rpath = "M" + " L".join(f"{px:.1f},{py:.1f}" for px, py in pts)
    return path, rpath


def derive_city_eta(ab, city_id):
    """City mean excess ratio eta (2D and 3D) from p6_matched logs.

    eta = payload-weighted climb work / ascending ideal climb work
    (manuscript Eq. eta), averaged over the three scales of the city.
    """
    e2, e3 = [], []
    for n in SCALES:
        mf = LOG_DIR / f"p6_matched_{ab}_{n}.json"
        gf = GIS_DIR / f"{city_id}_{n}nodes.json"
        if not (mf.exists() and gf.exists()):
            continue
        d = load(mf)
        data = load(gf)
        cust = data["customers"]
        z = [float(c["pos"][2]) for c in cust]
        q = [float(c.get("demand_kg", 0.0)) for c in cust]
        seq = d["L3"]["route"]["sequence"]
        ideal = sum(q[i] * max(0.0, z[i] - z[0]) for i in seq if i != 0)
        if ideal > 0:
            e2.append(100.0 * float(d["L2"]["wclimb_kg_m"]) / ideal)
            e3.append(100.0 * float(d["L3"]["wclimb_kg_m"]) / ideal)
    return {
        "eta2d_mean": sum(e2) / len(e2) if e2 else 0.0,
        "eta3d_mean": sum(e3) / len(e3) if e3 else 0.0,
    }


def main():
    abl = load(ABL_PATH)
    p4 = load(LOG_DIR / "p4_energy_decomposition.json")
    p5 = load(LOG_DIR / "p5_lambda2_channels.json")
    eta_path = LOG_DIR / "p6_eta.json"
    if eta_path.exists():
        eta = load(eta_path)
    else:
        eta = {"city_eta": {ab: derive_city_eta(ab, CITIES[ab][0])
                            for ab in CITIES}}
    matched = load(LOG_DIR / "p6_matched_summary.json")
    match_sg = load(LOG_DIR / "p6_matched_sg_60.json")

    # single-sortie matched pair
    gis_sg = load(GIS_DIR / "singapore_marinabay_60nodes.json")
    pos = [tuple(float(v) for v in c["pos"]) for c in gis_sg["customers"]]
    oracle = OnlineArcOracle(gis_sg["customers"], buildings_from_data(gis_sg),
                             use_optimal_speed=True)
    L2 = route_payload(oracle, match_sg["L2"]["route"], pos, match_sg["L2"]["total_kJ"])
    L3 = route_payload(oracle, match_sg["L3"]["route"], pos, match_sg["L3"]["total_kJ"])

    # fleet 2D-vs-3D counterfactual (nine cells)
    fleet = []
    for ab, (cid, clabel, short) in CITIES.items():
        for n in SCALES:
            cell = f"{ab}_{n}"
            d = load(LOG_DIR / f"p3_2d3d_{cell}.json")
            leg = d["legs"][cell]
            rs = d["route_stats"][cell]
            fleet.append({
                "cell": cell, "city": clabel, "short": short, "n": n,
                "L1": round(float(leg["S1"]), 2),
                "L2": round(float(leg["S2"]), 2),
                "L3": round(float(d["S3_univ_UB"][cell]), 2),
                "ratio": round(float(leg["S2"]) / max(1e-9, float(leg["S1"])), 3),
                "breaches": int(rs["S2_over_Emax"]),
                "routes": int(rs["routes_n"]),
                "max_route": round(float(rs["S2_route_max_kJ"]), 2),
                "max_util": round(100.0 * float(rs["S2_route_max_kJ"]) / E_MAX, 1),
            })

    # four-channel decomposition for the three 60-node cells
    channels = {}
    for ab in ("sg", "sz", "sh"):
        cell = f"{ab}_60"
        d2 = p5[cell]
        d3 = p4[cell]
        h2, f2 = float(d2["hover_kJ"]), float(d2["flight_kJ"])
        h3, f3 = float(d3["hover_kJ"]), float(d3["flight_kJ"])

        def shares(h, f, direct, overtop, bypass):
            total = h + f
            return {
                "hover": round(100.0 * h / total, 1),
                "hover_kJ": round(h, 1),
                "flight_kJ": round(f, 1),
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
            "two_d": shares(h2, f2, float(d2["flight_direct_kJ"]),
                            float(d2["flight_overtop_kJ"]), float(d2["flight_bypass_kJ"])),
            "three_d": shares(h3, f3, float(d3["flight_direct_kJ"]),
                              float(d3["flight_overtop_kJ"]), float(d3["flight_bypass_kJ"])),
        }

    # three city cards with real footprints + one representative route
    cities = []
    for ab, (cid, clabel, short) in CITIES.items():
        gis = load(GIS_DIR / f"{cid}_60nodes.json")
        polys = [(b.get("vertices") or b.get("polygon") or []) for b in gis["buildings"]]
        polys = [p for p in polys if len(p) >= 3]
        routes = load(LOG_DIR / "p4_routes" / f"{ab}_60_routes.json")["routes"]
        longest = max(routes, key=lambda r: float(r["cost_kJ"]))
        rpts = [tuple(float(v) for v in gis["customers"][int(i)]["pos"][:2])
                for i in longest["sequence"]]
        path, rpath = svg_geometry(polys, rpts)
        hs = [float(b.get("height", b.get("z_max", 0))) for b in gis["buildings"]]
        eta_city = eta["city_eta"][ab]
        ch = channels[f"{ab}_60"]
        cities.append({
            "id": ab, "label": clabel, "short": short,
            "buildings": len(gis["buildings"]),
            "mean_h": round(sum(hs) / len(hs), 1),
            "max_h": round(max(hs), 1),
            "share_gt150": round(100.0 * sum(1 for h in hs if h > 150) / len(hs), 1),
            "eta2d": round(float(eta_city["eta2d_mean"]), 1),
            "eta3d": round(float(eta_city["eta3d_mean"]), 1),
            "delta_pct": round(float(matched["city_mean"][ab]["delta_pct"]), 1),
            "wclimb_drop_pct": round(float(matched["city_mean"][ab]["wclimb_drop_pct"]), 1),
            "hover_share": ch["three_d"]["hover"],
            "max_route": round(float(p4[f"{ab}_60"]["max_route_E_kJ"]), 1),
            "svg_path": path,
            "route_path": rpath,
            "route_energy": round(float(longest["cost_kJ"]), 1),
        })

    # certificate bands (M1 vs M4)
    cert = []
    for ab, (cid, clabel, short) in CITIES.items():
        for n in SCALES:
            cell = f"{ab}_{n}"
            m1 = abl[cell]["arms"]["M1"]
            m4 = abl[cell]["arms"]["M4"]
            cert.append({
                "cell": cell, "city": clabel, "short": short, "n": n,
                "m1_lb": round(float(m1["lb_kJ"]), 2),
                "m1_ub": round(float(m1["ub_kJ"]), 2),
                "m1_gap": round(float(m1["gap_pct"]), 3),
                "m4_lb": round(float(m4["lb_kJ"]), 2),
                "m4_ub": round(float(m4["ub_kJ"]), 2),
                "m4_gap": round(float(m4["gap_pct"]), 3),
            })
    mean_m1 = sum(c["m1_gap"] for c in cert) / len(cert)
    mean_m4 = sum(c["m4_gap"] for c in cert) / len(cert)

    out = {
        "city": "Singapore Marina Bay",
        "n": 60,
        "customers": gis_sg["customers"],
        "L2": L2,
        "L3": L3,
        "planar_2D_kJ": round(match_sg["planar_cost_2D_J"] / 1000.0, 4),
        "planar_3D_kJ": round(match_sg["planar_cost_3D_J"] / 1000.0, 4),
        "d_kJ": round(match_sg["d_kJ"], 3),
        "d_pct": round(100.0 * match_sg["d_kJ"] / match_sg["L2"]["total_kJ"], 2),
        "battery_limit_kJ": E_MAX,
        "fleet": fleet,
        "channels": channels,
        "cities": cities,
        "certificate": cert,
        "headline": {
            "single_2d": round(match_sg["planar_cost_2D_J"] / 1000.0, 1),
            "single_3d_exec": round(match_sg["L2"]["total_kJ"], 1),
            "single_3d_opt": round(match_sg["L3"]["total_kJ"], 1),
            "single_ratio": round(match_sg["L2"]["total_kJ"] /
                                   (match_sg["planar_cost_2D_J"] / 1000.0), 2),
            "single_d_pct": round(100.0 * match_sg["d_kJ"] / match_sg["L2"]["total_kJ"], 1),
            "fleet_ratio_min": min(f["ratio"] for f in fleet),
            "fleet_ratio_max": max(f["ratio"] for f in fleet),
            "breaches": sum(f["breaches"] for f in fleet),
            "routes_2d": sum(f["routes"] for f in fleet),
            "worst_route": max(f["max_route"] for f in fleet),
            "mean_m1_gap": round(mean_m1, 2),
            "mean_m4_gap": round(mean_m4, 2),
            "gap_improvement": round(mean_m1 - mean_m4, 2),
        },
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    print("wrote", OUT)
    print("fleet ratio", out["headline"]["fleet_ratio_min"], out["headline"]["fleet_ratio_max"],
          "breaches", out["headline"]["breaches"], "/", out["headline"]["routes_2d"],
          "worst", out["headline"]["worst_route"])
    print("cert", out["headline"]["mean_m1_gap"], "->", out["headline"]["mean_m4_gap"])
    for c in channels.values():
        print(c["city"], c["two_d"]["hover"], c["three_d"]["hover"],
              c["two_d"]["overtop"], c["three_d"]["overtop"])


if __name__ == "__main__":
    main()
