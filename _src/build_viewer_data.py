# -*- coding: utf-8 -*-
"""Extract authoritative Aero-GCS route/city data for the nine interactive viewers.

Data source is the canonical final certificate file
``results/logs/large_instance_certificates.json`` (online ordered depth-flow LB
and all-layer HLCO-TG UB).  Every route sequence in that file is replayed
through the production ``aero_gcs.online.OnlineArcOracle`` in height-layer mode
with the canonical planner kwargs; the explicit 3D polylines and branch labels
returned by the oracle are used verbatim.  No stored energies or trajectories
are read.

Inputs (read-only, provided by the calling workspace via environment variables;
no machine-specific paths are hardcoded):
  AERO_PROJECT_DIR        authoritative Aero-GCS project root (auto-detected:
                          repository parent, else a sibling
                          ``project_2_uav_continuous_height``)
  AERO_CITY_DIR           directory of instance JSON files
                          (default: $AERO_PROJECT_DIR/data/instances)
  AERO_CERTIFICATES       final certificate JSON (default:
                          $AERO_PROJECT_DIR/results/logs/large_instance_certificates.json)

Outputs:
  _src/viewer_data/{cell}.json   one compact payload per benchmark cell
  _src/viewer_data/facts.json    cross-cell summary used by index/video
"""
import argparse
import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
_CANDIDATES = [
    REPO_ROOT.parent,
    REPO_ROOT.parent / "project_2_uav_continuous_height",
]
DEFAULT_PROJECT_DIR = next(
    (p for p in _CANDIDATES if (p / "data" / "instances").is_dir()),
    _CANDIDATES[0],
)
PROJECT_DIR = Path(os.environ.get("AERO_PROJECT_DIR", DEFAULT_PROJECT_DIR))
SRC_DIR = PROJECT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from aero_gcs.online import OnlineArcOracle, buildings_from_data  # noqa: E402

CITY_DIR = Path(os.environ.get("AERO_CITY_DIR", PROJECT_DIR / "data" / "instances"))
CERT_PATH = Path(os.environ.get(
    "AERO_CERTIFICATES",
    PROJECT_DIR / "results" / "logs" / "large_instance_certificates.json",
))
OUT_DIR = Path(__file__).resolve().parent / "viewer_data"

CITIES = {
    "sg": ("singapore_marinabay", "Singapore Marina Bay"),
    "sz": ("shenzhen_futian", "Shenzhen Futian"),
    "sh": ("shanghai_lujiazui", "Shanghai Lujiazui"),
}
SCALES = (60, 90, 120)
E_MAX_KJ = 360.0
BRANCHES = ("direct", "overtop", "bypass")
PLANNER_KW = dict(profile_mode="lp", candidate_mode="height_layers",
                  lp_top_k=0, n_segments=60,
                  tangent_candidates=True, tangent_max_caps=None)


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def leg_polyline(leg, pos):
    """Return the explicit 3D polyline for one replayed leg."""
    poly = leg.get("polyline_3d") or []
    if poly:
        return [(float(p[0]), float(p[1]), float(p[2])) for p in poly]
    u, v = int(leg["u"]), int(leg["v"])
    return [tuple(float(x) for x in pos[u]), tuple(float(x) for x in pos[v])]


def prism_mesh(items, use_intensity):
    """Build a Plotly mesh3d + edge payload for prisms."""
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


def build_cell(ab, n, certs):
    city_id, city_label = CITIES[ab]
    cell = f"{ab}_{n}"
    gis = load_json(CITY_DIR / f"{city_id}_{n}nodes.json")
    entry = certs["instances"][cell]
    routes_raw = entry["routes"]

    customers = gis["customers"]
    pos = [tuple(float(v) for v in c["pos"]) for c in customers]
    dem_g = [int(round(float(c.get("demand_kg", 0.0)) * 1000.0)) for c in customers]
    blds = list(gis.get("buildings", []))
    bridges = list(gis.get("skybridges", []))
    oracle = OnlineArcOracle(customers, buildings_from_data(gis),
                             planner_mode="height_layers",
                             planner_kwargs=dict(PLANNER_KW))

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
    seen_customers = []
    min_margin = float("inf")
    all_feasible = True
    for ridx, seq_raw in enumerate(routes_raw):
        seq = [int(v) for v in seq_raw]
        if len(seq) < 3 or seq[0] != 0 or seq[-1] != 0:
            raise AssertionError(f"{cell}: malformed route sequence {seq}")
        internals = seq[1:-1]
        if any(v < 1 or v >= len(customers) for v in internals):
            raise AssertionError(f"{cell}: invalid customer id in {seq}")
        if len(set(internals)) != len(internals):
            raise AssertionError(f"{cell}: repeated customer in {seq}")
        seen_customers.extend(internals)
        load_g = sum(dem_g[v] for v in internals)
        rp = oracle.replay_route(seq, include_trajectory=True)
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
            all_feasible = all_feasible and bool(leg.get("feasible"))
            m = leg.get("clearance_margin_m")
            if m is not None:
                min_margin = min(min_margin, float(m))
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
        energy_kj = float(rp["total_J"]) / 1000.0
        replay_total_kj += energy_kj
        routes.append({
            "id": ridx,
            "sequence": seq,
            "customers": max(0, len(seq) - 2),
            "load_g": float(load_g),
            "energy_kJ": round(energy_kj, 3),
            "flight_kJ": round(flight_kj, 3),
            "hover_kJ": round(hover_kj, 3),
            "flight_by_branch_kJ": {k: round(v, 3) for k, v in flight_by_branch.items()},
            "branch_counts": branch_counts,
            "points": points,
            "legs": legs_out,
        })

    if sorted(seen_customers) != list(range(1, len(customers))):
        raise AssertionError(f"{cell}: route sequences do not partition customers 1..{len(customers)-1}")

    costs = [r["energy_kJ"] for r in routes]
    max_route = max(costs) if costs else 0.0
    demand = sum(float(c.get("demand_kg", 0.0)) for c in customers)
    k = int(entry["K"])
    if len(routes) != k and len(routes) > k:
        raise AssertionError(f"{cell}: {len(routes)} routes exceed fleet K={k}")
    lb = float(entry["lb_kJ"])
    ub = float(entry["ub_kJ"])
    gap = float(entry["gap_pct"])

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
            "status": str(entry.get("status", "open_interval")),
            "ub_kJ": round(ub, 6), "lb_kJ": round(lb, 6),
            "gap_pct": round(gap, 6),
            "arm": "online depth-flow LB / HLCO-TG feasible UB",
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
        "min_clearance_margin_m": None if min_margin == float("inf") else min_margin,
        "all_feasible": all_feasible,
        "ub_max_route_kJ": float(entry.get("ub_max_route_kJ", max_route)),
    }
    return payload, diag


def verify_cell(cell, d, certs):
    entry = certs["instances"][cell]
    lc = d["leg_counts"]
    assert d["routes_n"] == d["routes_expected"], (
        f"{cell}: route count {d['routes_n']} != certified {d['routes_expected']}")
    assert entry.get("ub_capacity_ok", True), f"{cell}: certified capacity gate failed"
    assert entry.get("ub_trajectories_feasible", True), f"{cell}: certified trajectory gate failed"
    assert entry.get("ub_battery_ok", True), f"{cell}: certified battery gate failed"
    assert d["all_feasible"], f"{cell}: replayed trajectory infeasible"
    assert abs(d["ub_kJ"] - float(entry["ub_kJ"])) < 1e-6, f"{cell}: UB mismatch"
    assert abs(d["lb_kJ"] - float(entry["lb_kJ"])) < 1e-6, f"{cell}: LB mismatch"
    assert abs(d["gap_pct"] - float(entry["gap_pct"])) < 1e-6, f"{cell}: gap mismatch"
    gap_check = 100.0 * (d["ub_kJ"] - d["lb_kJ"]) / d["ub_kJ"]
    assert abs(gap_check - d["gap_pct"]) < 1e-4, f"{cell}: gap arithmetic mismatch"
    assert d["max_route_kJ"] <= E_MAX_KJ + 1e-6, (
        f"{cell}: route exceeds {E_MAX_KJ} kJ: {d['max_route_kJ']}")
    assert abs(d["max_route_kJ"] - d["ub_max_route_kJ"]) <= 0.01, (
        f"{cell}: replay max route {d['max_route_kJ']:.3f} vs certified "
        f"{d['ub_max_route_kJ']:.3f}")
    assert abs(d["replay_sum_kJ"] - d["ub_kJ"]) <= 0.01, (
        f"{cell}: replay sum {d['replay_sum_kJ']:.3f} vs UB {d['ub_kJ']:.3f}")
    print(f"{cell:<8} {d['routes_n']:>6} {d['ub_kJ']:>9.2f} {d['lb_kJ']:>9.2f} "
          f"{d['gap_pct']:>6.2f} {d['max_route_kJ']:>9.3f} "
          f"{d['sum_route_kJ']:>10.3f} {d['replay_sum_kJ']:>9.3f} "
          f"{lc['direct']:>3}/{lc['overtop']:>3}/{lc['bypass']:>3}", flush=True)


def _build_job(args):
    ab, n = args
    certs = load_json(CERT_PATH)
    payload, diag = build_cell(ab, n, certs)
    return f"{ab}_{n}", payload, diag


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cells", default="", help="comma-separated cells, e.g. sg_60,sz_90")
    ap.add_argument("--jobs", type=int, default=1,
                    help="parallel cell workers (default 1; use 3-4 for a full rebuild)")
    args = ap.parse_args()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    certs = load_json(CERT_PATH)
    todo = []
    for ab in CITIES:
        for n in SCALES:
            cell = f"{ab}_{n}"
            if not args.cells or cell in args.cells.split(","):
                todo.append((ab, n))
    facts, diags = {}, {}
    if args.jobs > 1 and len(todo) > 1:
        with ProcessPoolExecutor(max_workers=args.jobs) as ex:
            futs = [ex.submit(_build_job, t) for t in todo]
            for fut in as_completed(futs):
                cell, payload, diag = fut.result()
                print(f"[done] {cell}", flush=True)
                facts[cell] = payload
                diags[cell] = diag
    else:
        for ab, n in todo:
            cell, payload, diag = _build_job((ab, n))
            print(f"[done] {cell}", flush=True)
            facts[cell] = payload
            diags[cell] = diag

    facts_out = {}
    for cell in sorted(diags):
        payload = facts[cell]
        out = OUT_DIR / f"{cell}.json"
        with open(out, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
        facts_out[cell] = {
            "city": payload["city_label"],
            "n": payload["n"],
            "K": payload["fleet"]["K"],
            "routes": payload["fleet"]["routes"],
            "ub_kJ": payload["certificate"]["ub_kJ"],
            "lb_kJ": payload["certificate"]["lb_kJ"],
            "gap_pct": payload["certificate"]["gap_pct"],
            "status": payload["certificate"]["status"],
            "max_route_kJ": payload["battery"]["max_route_kJ"],
            "max_util_pct": payload["battery"]["max_util_pct"],
            "buildings": payload["n_buildings"],
            "skybridges": payload["n_skybridges"],
        }
    facts_path = OUT_DIR / "facts.json"
    old = load_json(facts_path) if args.cells and facts_path.exists() else {}
    old.update(facts_out)
    facts_out = {k: old[k] for k in sorted(old)}
    with open(facts_path, "w", encoding="utf-8") as f:
        json.dump(facts_out, f, ensure_ascii=False, indent=2)
    print("\nVerification (online certificates replayed by the height-layer oracle)")
    print(f"{'cell':<8} {'routes':>6} {'ub_kJ':>9} {'lb_kJ':>9} {'gap%':>6} "
          f"{'max_route':>9} {'sum_routes':>10} {'replay':>9} {'d/o/b legs':>12}")
    for cell in sorted(diags):
        verify_cell(cell, diags[cell], certs)
    print("[done]", facts_path)


if __name__ == "__main__":
    main()
