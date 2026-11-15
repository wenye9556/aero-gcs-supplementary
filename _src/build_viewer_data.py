# -*- coding: utf-8 -*-
"""Extract authoritative Aero-GCS route/city data for the nine interactive viewers.

Inputs (read-only, provided by the calling workspace via environment variables;
this public copy carries no hardcoded paths):
  AERO_CITY_DIR   directory of per-city GIS JSON files ({city}_{n}nodes.json)
  AERO_ROUTE_DIR  directory of route-plan JSON files ({ab}_{n}_routes.json)
  AERO_ABLATION   path of the ablation certificate JSON (M4 post-LNS)

Outputs:
  _src/viewer_data/{cell}.json   one compact payload per benchmark cell
  _src/viewer_data/facts.json    cross-cell summary used by index/video
"""
import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import 模型 as M  # noqa: E402

import os
CITY_DIR = Path(os.environ.get("AERO_CITY_DIR", "."))
ROUTE_DIR = Path(os.environ.get("AERO_ROUTE_DIR", "."))
ABL_PATH = Path(os.environ.get("AERO_ABLATION", "ablation4_post.json"))
OUT_DIR = Path(__file__).resolve().parent / "viewer_data"

CITIES = {
    "sg": ("singapore_marinabay", "Singapore Marina Bay"),
    "sz": ("shenzhen_futian", "Shenzhen Futian"),
    "sh": ("shanghai_lujiazui", "Shanghai Lujiazui"),
}
SCALES = (60, 90, 120)
E_MAX_KJ = 360.0


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def leg_geometry(oracle, p1, p2, branch):
    """Same geometry convention as scripts/p6_make_html.py."""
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
    out = []
    dist = 0.0
    total = sum(math.hypot(pts[k + 1][0] - pts[k][0], pts[k + 1][1] - pts[k][1])
                for k in range(len(pts) - 1)) or 1.0
    for k, (x, y, _) in enumerate(pts):
        if k:
            dist += math.hypot(pts[k][0] - pts[k - 1][0], pts[k][1] - pts[k - 1][1])
        out.append((x, y, z0 + (z1 - z0) * dist / total))
    return out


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


def build_cell(ab, n, abl):
    city_id, city_label = CITIES[ab]
    cell = f"{ab}_{n}"
    gis = load_json(CITY_DIR / f"{city_id}_{n}nodes.json")
    routes_raw = load_json(ROUTE_DIR / f"{ab}_{n}_routes.json")

    customers = gis["customers"]
    pos = [tuple(float(v) for v in c["pos"]) for c in customers]
    blds = list(gis.get("buildings", []))
    bridges = list(gis.get("skybridges", []))
    oracle_blds = blds + bridges
    oracle = M.TangentOracle3D(oracle_blds, h_safe=5.0, safety_margin_2d=1.0)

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
    for ridx, rt in enumerate(routes_raw["routes"]):
        seq = [int(v) for v in rt["sequence"]]
        points, s = [], 0.0
        flight_by_branch = {"direct": 0.0, "overtop": 0.0, "bypass": 0.0}
        branch_counts = {"direct": 0, "overtop": 0, "bypass": 0}
        hover_kj = 0.0
        for leg_idx, leg in enumerate(rt["legs"]):
            u, v = int(leg["u"]), int(leg["v"])
            branch = str(leg["branch"])
            pts = leg_geometry(oracle, pos[u], pos[v], branch)
            for k, (x, y, z) in enumerate(pts):
                if k:
                    s += math.hypot(pts[k][0] - pts[k - 1][0],
                                    pts[k][1] - pts[k - 1][1])
                points.append({
                    "x": round(float(x), 2), "y": round(float(y), 2),
                    "z": round(float(z), 2), "s": round(s, 2),
                    "branch": branch, "load_g": float(leg["load_g"]),
                    "kJ": round(float(leg["flight_J"]) / 1000.0, 4),
                    "leg": leg_idx,
                })
            flight_by_branch[branch] += float(leg["flight_J"]) / 1000.0
            branch_counts[branch] += 1
            hover_kj += float(leg["hover_J"]) / 1000.0
        flight_kj = sum(flight_by_branch.values())
        energy_kj = float(rt["cost_kJ"])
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
            "legs": [{
                "u": int(l["u"]), "v": int(l["v"]),
                "branch": str(l["branch"]), "load_g": float(l["load_g"]),
                "flight_kJ": round(float(l["flight_J"]) / 1000.0, 4),
                "hover_kJ": round(float(l["hover_J"]) / 1000.0, 4),
            } for l in rt["legs"]],
        })

    costs = [r["energy_kJ"] for r in routes]
    max_route = max(costs) if costs else 0.0
    k, demand = fleet_k(customers, n)
    arms = abl[cell]["arms"]
    m4 = arms["M4"]
    lb = float(m4["lb_kJ"])
    ub = float(routes_raw["ub_kJ"])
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
    return payload


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cells", default="", help="comma-separated cells, e.g. sg_60,sz_90")
    args = ap.parse_args()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    abl = load_json(ABL_PATH)
    todo = []
    for ab in CITIES:
        for n in SCALES:
            cell = f"{ab}_{n}"
            if not args.cells or cell in args.cells.split(","):
                todo.append((ab, n))
    facts = {}
    for ab, n in todo:
        cell = f"{ab}_{n}"
        print(f"[build] {cell} ...", flush=True)
        payload = build_cell(ab, n, abl)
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
        print(f"        -> {out.name}  buildings={facts[cell]['buildings']} "
              f"routes={len(payload['routes'])}  max={payload['battery']['max_route_kJ']} kJ",
              flush=True)
    facts_path = OUT_DIR / "facts.json"
    if facts_path.exists():
        old = load_json(facts_path)
        old.update(facts)
        facts = old
    with open(facts_path, "w", encoding="utf-8") as f:
        json.dump(facts, f, ensure_ascii=False, indent=2)
    print("[done]", facts_path)


if __name__ == "__main__":
    main()
