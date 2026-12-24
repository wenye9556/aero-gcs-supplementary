# -*- coding: utf-8 -*-
"""Extract authoritative Aero-GCS route/city data for the nine interactive viewers.

Updated for the current ``aero_gcs`` package (production Height-Layered
Continuous-height Oracle, HLCO; no offline route table, no legacy ``模型`` module):

  * certified routes are read from ``ablation4_post.json`` -> cell ``routes_M4``
    (M4 full-arm dispatch) and arm bounds from cell ``arms.M4``;
  * every leg is replayed through ``aero_gcs.online.OnlineArcOracle``
    (``planner_mode="height_layers"``, the canonical HLCO used by the solver)
    with ``include_trajectory=True``.  The oracle returns the branch label
    (``direct`` / ``overtop`` / ``bypass``), per-leg flight and hover energy and
    the explicit 3D waypoint polyline (including vertical climb/descent pieces)
    which is used verbatim for the viewer geometry;
  * the summed replay is checked against ``routes_M4`` route costs / M4 UB and,
    when available, against ``p4_energy_decomposition.json`` branch composition.

Inputs (read-only, provided by the calling workspace via environment variables;
no machine-specific paths are hardcoded):
  AERO_PROJECT_DIR  authoritative Aero-GCS project root (default: sibling
                    ``../project_2_uav_continuous_height`` of this repository)
  AERO_CITY_DIR     directory of per-city instance JSON files ({city}_{n}nodes.json)
                    (default: $AERO_PROJECT_DIR/data/instances)
  AERO_ABLATION     ablation certificate JSON (default:
                    $AERO_PROJECT_DIR/results/logs/ablation4_post.json)
  AERO_P4_DECOMP    optional four-channel decomposition JSON used for validation
                    (default: $AERO_PROJECT_DIR/results/logs/p4_energy_decomposition.json)

Outputs:
  _src/viewer_data/{cell}.json   one compact payload per benchmark cell
  _src/viewer_data/facts.json    cross-cell summary used by index/video
"""
import argparse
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

CITY_DIR = Path(os.environ.get("AERO_CITY_DIR", PROJECT_DIR / "data" / "instances"))
ABL_PATH = Path(os.environ.get(
    "AERO_ABLATION", PROJECT_DIR / "results" / "logs" / "ablation4_post.json"))
P4_PATH = Path(os.environ.get(
    "AERO_P4_DECOMP", PROJECT_DIR / "results" / "logs" / "p4_energy_decomposition.json"))
OUT_DIR = Path(__file__).resolve().parent / "viewer_data"

CITIES = {
    "sg": ("singapore_marinabay", "Singapore Marina Bay"),
    "sz": ("shenzhen_futian", "Shenzhen Futian"),
    "sh": ("shanghai_lujiazui", "Shanghai Lujiazui"),
}
SCALES = (60, 90, 120)
E_MAX_KJ = 360.0
BRANCHES = ("direct", "overtop", "bypass")


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def leg_polyline(leg, pos):
    """Return the explicit 3D polyline for one replayed leg.

    The online visibility/height-layer planner already returns the validated
    waypoint sequence (with vertical endpoint maneuvers), so the viewer uses
    that geometry directly.  A straight-line fallback is kept only for
    degenerate/zero-length or legacy-fallback legs.
    """
    poly = leg.get("polyline_3d") or []
    if poly:
        return [(float(p[0]), float(p[1]), float(p[2])) for p in poly]
    u, v = int(leg["u"]), int(leg["v"])
    return [tuple(float(x) for x in pos[u]), tuple(float(x) for x in pos[v])]


def prism_mesh(items, use_intensity):
    """Build a Plotly mesh3d + edge payload for prisms.

    items: list of dicts {poly:[(x,y)...], z0, z1}
    """
    vx, vy, vz, inten = [], [], [], []
    ii, jj, kk = [], [], []
    ex, ey, ez = [], [], []
    for it in items:
        poly = it["poly"]
        n = len(poly)
        if n < 3:
            continue
        z0, z1 = float(it["z0"]), float(it["z1"])
        base = len(vx)
        for (x, y) in poly:
            vx.append(round(float(x), 2))
            vy.append(round(float(y), 2))
            vz.append(z1)
            inten.append(z1 if use_intensity else 0.0)
        for (x, y) in poly:
            vx.append(round(float(x), 2))
            vy.append(round(float(y), 2))
            vz.append(z0)
            inten.append(0.0)
        for t in range(1, n - 1):
            ii.append(base)
            jj.append(base + t)
            kk.append(base + t + 1)
        for t in range(n):
            u = (t + 1) % n
            ii.append(base + n + t)
            jj.append(base + n + u)
            kk.append(base + u)
            ii.append(base + n + t)
            jj.append(base + u)
            kk.append(base + t)
        for loop_z in (z1, z0):
            for (x, y) in poly:
                ex.append(round(float(x), 2))
                ey.append(round(float(y), 2))
                ez.append(loop_z)
            ex.append(None)
            ey.append(None)
            ez.append(None)
    return {
        "x": vx, "y": vy, "z": vz, "intensity": inten,
        "i": ii, "j": jj, "k": kk,
        "edges": {"x": ex, "y": ey, "z": ez},
        "n_vertices": len(vx), "n_triangles": len(ii),
    }


def fleet_k(customers, n):
    demand = sum(float(c.get("demand_kg", 0.0)) for c in customers)
    return int(math.ceil(demand / 1.0) + max(0, math.ceil((n - 60) / 30.0))), demand


def replay_route(oracle, route):
    """Replay one certified M4 route through the online 3D oracle.

    Returns the oracle replay dict with explicit ``polyline_3d`` per leg.
    """
    seq = [int(v) for v in route["sequence"]]
    return oracle.replay_route(seq, include_trajectory=True)


def build_cell(ab, n, abl, p4=None):
    city_id, city_label = CITIES[ab]
    cell = f"{ab}_{n}"
    gis = load_json(CITY_DIR / f"{city_id}_{n}nodes.json")
    routes_raw = list(abl[cell]["routes_M4"])

    customers = gis["customers"]
    pos = [tuple(float(v) for v in c["pos"]) for c in customers]
    blds = list(gis.get("buildings", []))
    bridges = list(gis.get("skybridges", []))
    oracle = OnlineArcOracle(customers, buildings_from_data(gis),
                             use_optimal_speed=True)

    building_items, bridge_items = [], []
    for b in blds:
        poly = b.get("vertices") or b.get("polygon") or []
        building_items.append({
            "poly": poly,
            "z0": float(b.get("z_min", 0.0)),
            "z1": float(b.get("z_max", b.get("height", 0.0))),
        })
    for b in bridges:
        poly = b.get("vertices") or b.get("polygon") or []
        bridge_items.append({
            "poly": poly,
            "z0": float(b.get("z_min", 0.0)),
            "z1": float(b.get("z_max", b.get("height", 0.0))),
        })

    buildings_mesh = prism_mesh(building_items, use_intensity=True)
    bridges_mesh = prism_mesh(bridge_items, use_intensity=False)

    routes = []
    replay_total_kj = 0.0
    replay_branch_kj = {b: 0.0 for b in BRANCHES}
    replay_leg_counts = {b: 0 for b in BRANCHES}
    max_route_err = 0.0
    for ridx, rt in enumerate(routes_raw):
        seq = [int(v) for v in rt["sequence"]]
        rp = replay_route(oracle, rt)
        points, s = [], 0.0
        flight_by_branch = {b: 0.0 for b in BRANCHES}
        branch_counts = {b: 0 for b in BRANCHES}
        hover_kj = 0.0
        legs_out = []
        for leg_idx, leg in enumerate(rp["legs"]):
            u, v = int(leg["u"]), int(leg["v"])
            branch = str(leg["branch"]).replace("legacy_fallback_", "")
            if branch not in BRANCHES:
                branch = "direct"
            pts = leg_polyline(leg, pos)
            leg_flight_kj = float(leg["flight_J"]) / 1000.0
            leg_hover_kj = float(leg["hover_J"]) / 1000.0
            for k, (x, y, z) in enumerate(pts):
                if k:
                    s += math.hypot(pts[k][0] - pts[k - 1][0],
                                    pts[k][1] - pts[k - 1][1])
                points.append({
                    "x": round(float(x), 2), "y": round(float(y), 2),
                    "z": round(float(z), 2), "s": round(s, 2),
                    "branch": branch, "load_g": float(leg["load_g"]),
                    "kJ": round(leg_flight_kj, 4),
                    "leg": leg_idx,
                })
            flight_by_branch[branch] += leg_flight_kj
            branch_counts[branch] += 1
            hover_kj += leg_hover_kj
            legs_out.append({
                "u": u, "v": v, "branch": branch,
                "load_g": float(leg["load_g"]),
                "flight_kJ": round(leg_flight_kj, 4),
                "hover_kJ": round(leg_hover_kj, 4),
            })
            replay_branch_kj[branch] += leg_flight_kj
            replay_leg_counts[branch] += 1
        flight_kj = sum(flight_by_branch.values())
        energy_kj = float(rt["cost_kJ"])
        replay_total_kj += float(rp["total_J"]) / 1000.0
        max_route_err = max(max_route_err,
                            abs(float(rp["total_J"]) / 1000.0 - energy_kj))
        routes.append({
            "id": ridx,
            "sequence": seq,
            "customers": max(0, len(seq) - 2),
            "load_g": float(rt.get("load_g", 0.0)),
            "energy_kJ": round(energy_kj, 3),
            "flight_kJ": round(flight_kj, 3),
            "hover_kJ": round(hover_kj, 3),
            "flight_by_branch_kJ": {k: round(v, 3) for k, v in flight_by_branch.items()},
            "branch_counts": branch_counts,
            "points": points,
            "legs": legs_out,
        })

    costs = [r["energy_kJ"] for r in routes]
    max_route = max(costs) if costs else 0.0
    k, demand = fleet_k(customers, n)
    m4 = abl[cell]["arms"]["M4"]
    lb = float(m4["lb_kJ"])
    ub = float(m4["ub_kJ"])
    gap = float(m4["gap_pct"])

    xs, ys = [], []
    for b in building_items + bridge_items:
        for (x, y) in b["poly"]:
            xs.append(float(x)); ys.append(float(y))
    for c in customers:
        xs.append(float(c["pos"][0])); ys.append(float(c["pos"][1]))
    pad = 50.0
    wx0, wx1 = min(xs) - pad, max(xs) + pad
    wy0, wy1 = min(ys) - pad, max(ys) + pad
    wz1 = max([b["z1"] for b in building_items + bridge_items] +
              [float(c["pos"][2]) for c in customers] + [10.0])

    payload = {
        "cell": cell,
        "city_id": city_id,
        "city_label": city_label,
        "n": n,
        "n_buildings": len(building_items),
        "n_skybridges": len(bridge_items),
        "fleet": {"K": k, "routes": len(routes), "demand_kg": round(demand, 4)},
        "certificate": {
            "ub_kJ": round(ub, 4), "lb_kJ": round(lb, 4),
            "gap_pct": round(gap, 4), "arm": "M4",
        },
        "battery": {
            "E_MAX_kJ": E_MAX_KJ, "max_route_kJ": round(max_route, 3),
            "max_util_pct": round(100.0 * max_route / E_MAX_KJ, 2),
        },
        "world": [round(wx0, 1), round(wx1, 1), round(wy0, 1), round(wy1, 1), 0.0, round(wz1, 1)],
        "buildings": buildings_mesh,
        "skybridges": bridges_mesh,
        "customers": [{
            "id": int(c["id"]), "name": c.get("name", ""),
            "pos": [round(float(v), 2) for v in c["pos"]],
            "demand_kg": float(c.get("demand_kg", 0.0)),
            "service_time_s": float(c.get("service_time_s", 0.0)),
            "node_type": c.get("node_type", "ground"),
        } for c in customers],
        "routes": routes,
    }
    diag = {
        "cell": cell,
        "routes_n": len(routes),
        "routes_expected": len(routes_raw),
        "ub_kJ": ub,
        "lb_kJ": lb,
        "gap_pct": gap,
        "max_route_kJ": max_route,
        "sum_route_kJ": sum(costs),
        "replay_sum_kJ": replay_total_kj,
        "max_route_err_kJ": max_route_err,
        "leg_counts": replay_leg_counts,
        "branch_kJ": replay_branch_kj,
    }
    if p4 and cell in p4:
        diag["p4_leg_counts"] = p4[cell].get("leg_counts")
        diag["p4_branch_kJ"] = {
            b: p4[cell].get(f"flight_{b}_kJ") for b in BRANCHES}
    return payload, diag


def print_verification(diags, abl, p4=None):
    print("\nVerification (M4 routes replayed by the online visibility/height oracle)")
    header = (f"{'cell':<8} {'routes':>6} {'ub_kJ':>9} {'lb_kJ':>9} {'gap%':>6} "
              f"{'max_route':>9} {'sum_routes':>10} {'replay':>9} "
              f"{'d/o/b legs':>12} {'branch_check':>12}")
    print(header)
    print("-" * len(header))
    for cell in sorted(diags):
        d = diags[cell]
        lc = d["leg_counts"]
        branch_check = "ok"
        if p4 and cell in p4:
            exp = p4[cell].get("leg_counts", {})
            ok = all(int(lc.get(b, 0)) == int(exp.get(b, -1))
                     for b in BRANCHES)
            # branch channel energy check (p4 logs rounded to 1e-3 kJ)
            for b in BRANCHES:
                ref = p4[cell].get(f"flight_{b}_kJ")
                if ref is not None and abs(d["branch_kJ"][b] - float(ref)) > 0.01:
                    ok = False
            branch_check = "ok" if ok else "MISMATCH"
            if not ok:
                raise AssertionError(
                    f"{cell}: branch composition/energy disagrees with p4 log: "
                    f"legs {lc} vs {exp}; branch_kJ {d['branch_kJ']} vs {d['p4_branch_kJ']}")
        print(f"{cell:<8} {d['routes_n']:>6} {d['ub_kJ']:>9.2f} {d['lb_kJ']:>9.2f} "
              f"{d['gap_pct']:>6.2f} {d['max_route_kJ']:>9.3f} "
              f"{d['sum_route_kJ']:>10.3f} {d['replay_sum_kJ']:>9.3f} "
              f"{lc['direct']:>3}/{lc['overtop']:>3}/{lc['bypass']:>3} "
              f"{branch_check:>12}")
        assert d["routes_n"] == d["routes_expected"], (
            f"{cell}: route count {d['routes_n']} != routes_M4 {d['routes_expected']}")
        m4 = abl[cell]["arms"]["M4"]
        assert abs(d["ub_kJ"] - float(m4["ub_kJ"])) < 1e-9, f"{cell}: UB mismatch"
        assert abs(d["gap_pct"] - float(m4["gap_pct"])) < 1e-9, f"{cell}: gap mismatch"
        assert d["max_route_kJ"] <= E_MAX_KJ + 1e-6, (
            f"{cell}: route exceeds {E_MAX_KJ} kJ: {d['max_route_kJ']}")
        assert d["max_route_err_kJ"] <= 0.02, (
            f"{cell}: replay vs certified route cost residual "
            f"{d['max_route_err_kJ']:.3f} kJ too large")
        assert abs(d["sum_route_kJ"] - d["ub_kJ"]) <= 0.1, (
            f"{cell}: sum of route costs {d['sum_route_kJ']:.3f} vs UB {d['ub_kJ']:.3f}")
        assert abs(d["replay_sum_kJ"] - d["ub_kJ"]) <= 0.1, (
            f"{cell}: replay sum {d['replay_sum_kJ']:.3f} vs UB {d['ub_kJ']:.3f}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cells", default="", help="comma-separated cells, e.g. sg_60,sz_90")
    args = ap.parse_args()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    abl = load_json(ABL_PATH)
    p4 = load_json(P4_PATH) if P4_PATH.exists() else None
    todo = []
    for ab in CITIES:
        for n in SCALES:
            cell = f"{ab}_{n}"
            if not args.cells or cell in args.cells.split(","):
                todo.append((ab, n))
    facts, diags = {}, {}
    for ab, n in todo:
        cell = f"{ab}_{n}"
        print(f"[build] {cell} ...", flush=True)
        payload, diag = build_cell(ab, n, abl, p4)
        out = OUT_DIR / f"{cell}.json"
        with open(out, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
        facts[cell] = {
            "city": payload["city_label"],
            "n": n,
            "K": payload["fleet"]["K"],
            "routes": payload["fleet"]["routes"],
            "ub_kJ": payload["certificate"]["ub_kJ"],
            "lb_kJ": payload["certificate"]["lb_kJ"],
            "gap_pct": payload["certificate"]["gap_pct"],
            "max_route_kJ": payload["battery"]["max_route_kJ"],
            "max_util_pct": payload["battery"]["max_util_pct"],
            "buildings": payload["n_buildings"],
            "skybridges": payload["n_skybridges"],
        }
        diags[cell] = diag
        print(f"        -> {out.name}  buildings={facts[cell]['buildings']} "
              f"routes={len(payload['routes'])}  max={payload['battery']['max_route_kJ']} kJ",
              flush=True)
    facts_path = OUT_DIR / "facts.json"
    if args.cells and facts_path.exists():
        old = load_json(facts_path)
        old.update(facts)
        facts = old
    with open(facts_path, "w", encoding="utf-8") as f:
        json.dump(facts, f, ensure_ascii=False, indent=2)
    print_verification(diags, abl, p4)
    print("[done]", facts_path)


if __name__ == "__main__":
    main()
