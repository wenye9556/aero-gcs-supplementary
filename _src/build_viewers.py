# -*- coding: utf-8 -*-
"""Generate the nine offline 3D flight-plan viewers and the gallery index."""
import argparse
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA_DIR = HERE / "viewer_data"
VIZ_DIR = ROOT / "viz"
ASSETS = ROOT / "assets"
OUT_INDEX = ROOT / "index.html"

CITIES = [
    ("sg", "Singapore Marina Bay", "SG"),
    ("sz", "Shenzhen Futian", "SZ"),
    ("sh", "Shanghai Lujiazui", "SH"),
]
SCALES = (60, 90, 120)



def lb2(x):
    """Conservative lower-bound display: round down to two decimals."""
    return math.floor(float(x) * 100.0 + 1e-9) / 100.0


def ub2(x):
    """Conservative upper-bound display: round up to two decimals."""
    return math.ceil(float(x) * 100.0 - 1e-9) / 100.0

def load(p):
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)


def nav_html(current):
    rows = []
    for ab, city, short in CITIES:
        links = []
        for n in SCALES:
            cell = f"{ab}_{n}"
            cls = "nav-link active" if cell == current else "nav-link"
            links.append(f'<a class="{cls}" href="./{cell}.html">{n}</a>')
        rows.append(
            f'<div class="nav-row"><span class="nav-city">{short}</span>'
            f'{"".join(links)}</div>'
        )
    return "".join(rows)


PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
 :root{
  --bg:#0b0f19; --panel:#0f172a; --panel2:#111c33; --line:#1e293b;
  --ink:#e2e8f0; --muted:#94a3b8; --accent:#38bdf8; --danger:#ef4444;
 }
 *{box-sizing:border-box}
 html,body{margin:0;background:var(--bg);color:var(--ink);
  font-family:Inter,Arial,Helvetica,"Segoe UI",sans-serif;}
 body{min-height:100vh}
 .top{display:flex;justify-content:space-between;align-items:flex-end;gap:18px;
  padding:16px 20px 10px;border-bottom:1px solid var(--line);flex-wrap:wrap}
 .eyebrow{font-size:10px;letter-spacing:2.2px;color:var(--accent);font-weight:700}
 h1{margin:4px 0 0;font-size:23px;letter-spacing:.2px}
 h1 span{color:var(--muted);font-weight:500}
 .sub{margin-top:5px;font-size:11.5px;color:var(--muted);line-height:1.5}
 .sub b{color:var(--ink);font-weight:600}
 .nav{display:flex;flex-direction:column;gap:3px}
 .nav-row{display:flex;align-items:center;gap:3px}
 .nav-city{width:24px;font-size:9px;letter-spacing:1px;color:#64748b;text-align:right;margin-right:4px}
 .nav-link{padding:2px 7px;border-radius:5px;font-size:10.5px;color:var(--muted);
  text-decoration:none;border:1px solid transparent;font-variant-numeric:tabular-nums}
 .nav-link:hover{color:var(--ink);border-color:var(--line)}
 .nav-link.active{background:#0c4a6e;color:#e0f2fe;border-color:#0284c7}
 main{display:grid;grid-template-columns:minmax(0,1fr) 372px;
  grid-template-rows:minmax(420px,62vh) auto;gap:12px;padding:12px 16px 18px}
 .card{background:var(--panel);border:1px solid var(--line);border-radius:12px;overflow:hidden}
 .scene-card{grid-column:1;grid-row:1;position:relative;min-height:420px}
 #scene{width:100%;height:100%;min-height:420px}
 .scene-tools{position:absolute;left:12px;top:10px;z-index:5;display:flex;gap:6px;
  align-items:center;flex-wrap:wrap;background:rgba(11,15,25,.72);
  border:1px solid var(--line);border-radius:9px;padding:5px 7px;backdrop-filter:blur(6px)}
 .scene-tools button{background:#0f172a;border:1px solid #334155;color:#cbd5e1;
  border-radius:6px;padding:3px 8px;font-size:10px;cursor:pointer}
 .scene-tools button:hover{border-color:var(--accent);color:#e0f2fe}
 .scene-tools label{font-size:10px;color:var(--muted);display:flex;align-items:center;gap:3px;cursor:pointer}
 .scene-tools input{accent-color:#38bdf8;margin:0}
 .hint{position:absolute;left:12px;bottom:9px;z-index:5;font-size:9.5px;color:#64748b;
  background:rgba(11,15,25,.7);border:1px solid var(--line);border-radius:6px;padding:3px 7px}
 .side{grid-column:2;grid-row:1/span 2;display:flex;flex-direction:column;gap:12px;min-width:0}
 .panel{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:10px 11px}
 .panel-head{display:flex;justify-content:space-between;align-items:center;gap:8px;
  font-size:10.5px;letter-spacing:.7px;color:var(--muted);text-transform:uppercase;margin-bottom:6px}
 .panel-head b{color:var(--ink);font-size:11px;letter-spacing:0;text-transform:none}
 #battery{width:100%;height:214px}
 .legend{display:flex;flex-wrap:wrap;gap:8px 12px;margin-top:6px;font-size:9.5px;color:var(--muted)}
 .lg{display:inline-flex;align-items:center;gap:4px}
 .dot{width:8px;height:8px;border-radius:50%;display:inline-block}
 .side-head{padding:0 2px 1px;font-size:10px;letter-spacing:.7px;color:var(--muted);
  text-transform:uppercase;display:flex;justify-content:space-between}
 .side-head b{color:#64748b;font-weight:500;letter-spacing:0;text-transform:none}
 .route-list{max-height:calc(100vh - 470px);min-height:180px;overflow:auto;padding:6px}
 .rrow{display:grid;grid-template-columns:10px 30px 1fr;grid-template-rows:auto auto;
  gap:2px 7px;padding:5px 7px;border-radius:8px;cursor:pointer;border:1px solid transparent}
 .rrow:hover{background:#111c33}
 .rrow.active{background:#0c2a45;border-color:#0369a1}
 .rrow .dot{grid-row:1/span 2;align-self:center}
 .rrow .rname{font-weight:700;font-size:10.5px;color:var(--ink)}
 .rrow .rmeta{font-size:9.5px;color:var(--muted);grid-column:2/span 2}
 .rrow .rbar{grid-column:2/span 2;height:3px;background:#1e293b;border-radius:2px;overflow:hidden}
 .rrow .rbar i{display:block;height:100%}
 .profile-card{grid-column:1;grid-row:2;min-height:250px}
 #profile{width:100%;height:250px}
 .foot{padding:0 20px 18px;font-size:9.5px;color:#64748b;line-height:1.6}
 .foot b{color:#94a3b8}
 @media(max-width:1000px){
  main{grid-template-columns:1fr;grid-template-rows:auto auto auto}
  .side{grid-column:1;grid-row:2}
  .profile-card{grid-column:1;grid-row:3}
  .scene-card{min-height:58vh}
  #scene{min-height:58vh}
 }
</style>
</head>
<body>
<header class="top">
 <div>
  <div class="eyebrow">AERO-GCS · CERTIFIED 3D URBAN DISPATCH</div>
  <h1>__CITY__ <span>· __N__ nodes</span></h1>
  <div class="sub">__STATS__</div>
 </div>
 <nav class="nav" aria-label="Benchmark cells">
  __NAV__
 </nav>
</header>

<main>
 <section class="card scene-card">
  <div class="scene-tools">
   <button data-cam="iso">Isometric</button>
   <button data-cam="top">Top</button>
   <button data-cam="side">Side</button>
   <label><input type="checkbox" id="tg-build" checked> Buildings</label>
   <label><input type="checkbox" id="tg-stops" checked> Stops</label>
   <label><input type="checkbox" id="tg-routes" checked> Routes</label>
  </div>
  <div id="scene"></div>
  <div class="hint">Drag to orbit · scroll to zoom · click a route or a bar to inspect</div>
 </section>

 <aside class="side">
  <div class="panel">
   <div class="panel-head"><span>Route energy vs 360 kJ</span><b id="max-util"></b></div>
   <div id="battery"></div>
   <div class="legend">
    <span class="lg"><span class="dot" style="background:#38bdf8"></span>Direct</span>
    <span class="lg"><span class="dot" style="background:#f59e0b"></span>Overtop</span>
    <span class="lg"><span class="dot" style="background:#ef4444"></span>Bypass</span>
    <span class="lg"><span class="dot" style="background:#94a3b8"></span>Hover</span>
    <span class="lg"><span class="dot" style="background:#22c55e"></span>Payload</span>
   </div>
  </div>
  <div class="side-head"><span>Fleet routes</span><b>click to inspect</b></div>
  <div class="panel route-list" id="route-list"></div>
 </aside>

 <section class="card profile-card">
  <div class="panel" style="border:0;background:transparent;padding:10px 12px 0">
   <div class="panel-head"><span>Selected route profile</span><b id="sel-label"></b></div>
  </div>
  <div id="profile"></div>
 </section>
</main>

<div class="foot">
 <b>Data provenance.</b> Real LOD1 building footprints, customer coordinates, final feasible 3D plans,
 and online <code>open_interval</code> certificates consolidated in <code>_src/viewer_data/*.json</code>. Battery ceiling
 <b>E_usable = 360 kJ</b>. All 3D polylines are generated by the production <code>HLCO-TG</code>
 (Height-Layered Continuous-height Oracle with all-layer tangent augmentation) used in the paper. No synthetic geometry, no manual route edits.
</div>

<script src="../assets/plotly.min.js"></script>
<script>
const DATA = __DATA__;
const ROUTE_COLORS = ["#00F0FF","#FF007F","#FFB703","#A855F7","#00E676","#FF6B6B",
                      "#4ADE80","#60A5FA","#F472B6","#FACC15","#2DD4BF","#FB923C"];
const BRANCH_COLORS = {direct:"#38bdf8", overtop:"#f59e0b", bypass:"#ef4444"};
const TYPE_STYLE = {
  roof:   {label:"Roof station",     color:"#38bdf8", symbol:"circle",      size:5},
  rooftop:{label:"Rooftop helipad",  color:"#10b981", symbol:"circle",      size:6},
  balcony:{label:"Balcony station",  color:"#f59e0b", symbol:"square",      size:6},
  ground: {label:"Ground locker",    color:"#06b6d4", symbol:"circle-open", size:5}
};
const CFG = {responsive:true, displaylogo:false, displayModeBar:false, scrollZoom:true};
const P = 360.0;

let sceneTraces = [], routeLineIdx = [], routeStopIdx = [];
let stopTraceIdx = [], buildingTraceIdx = [], selected = 0;

function fmt(v, d=1){ return Number(v).toFixed(d); }

function buildScene(){
  sceneTraces = [];
  buildingTraceIdx = [];
  // buildings mesh
  sceneTraces.push({
    type:"mesh3d", name:"Buildings", x:DATA.buildings.x, y:DATA.buildings.y, z:DATA.buildings.z,
    i:DATA.buildings.i, j:DATA.buildings.j, k:DATA.buildings.k,
    intensity:DATA.buildings.intensity, cmin:0, cmax:DATA.world[5],
    colorscale:[[0,"#1e293b"],[0.3,"#334155"],[0.6,"#475569"],[0.85,"#64748b"],[1,"#94a3b8"]],
    flatshading:true, opacity:0.9, hoverinfo:"skip", showlegend:true,
    showscale:true,
    colorbar:{title:{text:"Height (m)", side:"right", font:{size:9}},
      thickness:9, len:0.55, x:0.998, tickfont:{size:8},
      outlinewidth:0, bgcolor:"rgba(0,0,0,0)"},
    lighting:{ambient:0.72, diffuse:0.76, roughness:0.5, specular:0.3}
  });
  buildingTraceIdx.push(sceneTraces.length-1);
  // structural edges
  sceneTraces.push({
    type:"scatter3d", mode:"lines", name:"Structural edges",
    x:DATA.buildings.edges.x, y:DATA.buildings.edges.y, z:DATA.buildings.edges.z,
    line:{color:"#e2e8f0", width:1.35}, opacity:0.55, hoverinfo:"skip", showlegend:false
  });
  buildingTraceIdx.push(sceneTraces.length-1);
  // skybridges
  if (DATA.skybridges && DATA.skybridges.n_triangles > 0){
    sceneTraces.push({
      type:"mesh3d", name:"Skybridges", x:DATA.skybridges.x, y:DATA.skybridges.y, z:DATA.skybridges.z,
      i:DATA.skybridges.i, j:DATA.skybridges.j, k:DATA.skybridges.k,
      color:"#f59e0b", opacity:0.92, hoverinfo:"skip", flatshading:true,
      lighting:{ambient:0.8, diffuse:0.6}
    });
    buildingTraceIdx.push(sceneTraces.length-1);
  }
  // customer markers by node type
  stopTraceIdx = [];
  for (const t of ["rooftop","roof","balcony","ground"]){
    const pts = DATA.customers.filter(c => c.node_type === t);
    if (!pts.length) continue;
    const st = TYPE_STYLE[t];
    sceneTraces.push({
      type:"scatter3d", mode:"markers", name:`${st.label} (${pts.length})`,
      x:pts.map(c=>c.pos[0]), y:pts.map(c=>c.pos[1]), z:pts.map(c=>c.pos[2]),
      marker:{color:st.color, size:st.size, symbol:st.symbol, line:{color:"#ffffff", width:1}},
      text:pts.map(c=>`${st.label} · node ${c.id} · z=${fmt(c.pos[2],0)} m · demand ${fmt(c.demand_kg,2)} kg`),
      hovertemplate:"%{text}<extra></extra>", legendgroup:"stops"
    });
    stopTraceIdx.push(sceneTraces.length-1);
  }
  // depot
  const depot = DATA.customers.find(c=>c.node_type==="depot") || DATA.customers[0];
  sceneTraces.push({
    type:"scatter3d", mode:"markers+text", name:"Central depot",
    x:[depot.pos[0]], y:[depot.pos[1]], z:[depot.pos[2]],
    marker:{color:"#ef4444", size:11, symbol:"diamond", line:{color:"#ffffff", width:2}},
    text:["Central Vertiport"], textposition:"top center",
    textfont:{color:"#fca5a5", size:9},
    hovertemplate:"Central Vertiport · z="+fmt(depot.pos[2],0)+" m<extra></extra>",
    legendgroup:"stops"
  });
  stopTraceIdx.push(sceneTraces.length-1);
  // routes: line + stop markers
  routeLineIdx = []; routeStopIdx = [];
  DATA.routes.forEach((r, i) => {
    const c = ROUTE_COLORS[i % ROUTE_COLORS.length];
    sceneTraces.push({
      type:"scatter3d", mode:"lines",
      name:`R${i+1} · ${r.customers} stops · ${fmt(r.energy_kJ)} kJ`,
      x:r.points.map(p=>p.x), y:r.points.map(p=>p.y), z:r.points.map(p=>p.z),
      line:{color:c, width:6.2}, opacity:1, showlegend:false,
      text:r.points.map(p=>`R${i+1} · leg ${p.leg+1} · ${p.branch} · alt ${fmt(p.z,0)} m · ${fmt(p.kJ,2)} kJ`),
      hovertemplate:"%{text}<extra></extra>", legendgroup:"routes"
    });
    routeLineIdx.push(sceneTraces.length-1);
    const seq = r.sequence;
    const stops = seq.map((ci, k) => ({c: DATA.customers[ci], k}));
    sceneTraces.push({
      type:"scatter3d", mode:"markers", name:`R${i+1} stops`, showlegend:false,
      x:stops.map(s=>s.c.pos[0]), y:stops.map(s=>s.c.pos[1]), z:stops.map(s=>s.c.pos[2]),
      marker:{color:c, size:4.5, line:{color:"#ffffff", width:0.6}},
      text:stops.map(s=>`R${i+1} · stop ${s.k} · ${s.c.node_type} · node ${s.c.id} · z=${fmt(s.c.pos[2],0)} m · demand ${fmt(s.c.demand_kg,2)} kg`),
      hovertemplate:"%{text}<extra></extra>", opacity:1, legendgroup:"routes"
    });
    routeStopIdx.push(sceneTraces.length-1);
  });
}

function sceneLayout(){
  return {
    paper_bgcolor:"#0b0f19", plot_bgcolor:"#0b0f19",
    font:{color:"#94a3b8", family:"Inter,Arial,sans-serif", size:10},
    margin:{l:0, r:0, t:0, b:0}, showlegend:true,
    legend:{x:0.012, y:0.99, bgcolor:"rgba(15,23,42,.86)", bordercolor:"#334155",
      borderwidth:1, font:{size:10}, itemsizing:"constant", tracegroupgap:4},
    hoverlabel:{bgcolor:"#0f172a", bordercolor:"#334155", font:{color:"#e2e8f0", size:10}},
    scene:{
      bgcolor:"#0b0f19", aspectmode:"data", dragmode:"orbit",
      camera:{eye:{x:1.18, y:-1.28, z:0.95}, center:{x:0, y:0, z:-0.1}},
      xaxis:{title:{text:"East–West X (m)", font:{size:10}}, backgroundcolor:"#0b0f19",
        gridcolor:"#1e293b", showbackground:true, zerolinecolor:"#1e293b", tickfont:{size:9}},
      yaxis:{title:{text:"North–South Y (m)", font:{size:10}}, backgroundcolor:"#0b0f19",
        gridcolor:"#1e293b", showbackground:true, zerolinecolor:"#1e293b", tickfont:{size:9}},
      zaxis:{title:{text:"Altitude Z (m)", font:{size:10}}, backgroundcolor:"#0b0f19",
        gridcolor:"#1e293b", showbackground:true, zerolinecolor:"#1e293b", tickfont:{size:9}}
    }
  };
}

function batteryTraces(){
  return [{
    type:"bar", orientation:"h",
    x:DATA.routes.map(r=>r.energy_kJ),
    y:DATA.routes.map((r,i)=>`R${i+1}`),
    marker:{color:DATA.routes.map((r,i)=>ROUTE_COLORS[i%ROUTE_COLORS.length]), opacity:1},
    text:DATA.routes.map(r=>fmt(r.energy_kJ)+" kJ"),
    textposition:"outside", cliponaxis:false,
    textfont:{size:9, color:"#cbd5e1"},
    customdata:DATA.routes.map(r=>100*r.energy_kJ/P),
    hovertemplate:"%{y}: %{x:.1f} kJ · %{customdata:.1f}% of 360 kJ<extra></extra>"
  }];
}

function batteryLayout(){
  const n = DATA.routes.length;
  return {
    paper_bgcolor:"#0b0f19", plot_bgcolor:"#0b0f19",
    font:{color:"#94a3b8", family:"Inter,Arial,sans-serif", size:9},
    margin:{l:34, r:12, t:16, b:26}, showlegend:false, bargap:0.34,
    xaxis:{range:[0, 405], gridcolor:"#1e293b", zeroline:false,
      title:{text:"Route energy (kJ)", font:{size:9}}, tickfont:{size:8}},
    yaxis:{autorange:"reversed", gridcolor:"#1e293b", zeroline:false, tickfont:{size:9}},
    shapes:[{type:"line", x0:P, x1:P, y0:-0.5, y1:n-0.5,
      line:{color:"#ef4444", width:1.4, dash:"dot"}}],
    annotations:[{x:P, y:1.06, xref:"x", yref:"paper", text:"360 kJ", showarrow:false,
      font:{color:"#fca5a5", size:9}}],
    hoverlabel:{bgcolor:"#0f172a", bordercolor:"#334155", font:{color:"#e2e8f0", size:10}}
  };
}

function profileTraces(i){
  const r = DATA.routes[i], out = [];
  for (const br of ["direct","overtop","bypass"]){
    const xs=[], ys=[], cd=[];
    let any=false;
    for (const p of r.points){
      if (p.branch === br){ xs.push(p.s); ys.push(p.z); cd.push([p.load_g, p.kJ, p.leg+1]); any=true; }
      else { xs.push(null); ys.push(null); cd.push([null,null,null]); }
    }
    if (!any) continue;
    out.push({
      type:"scatter", mode:"lines", name:br.charAt(0).toUpperCase()+br.slice(1),
      x:xs, y:ys, connectgaps:false, line:{color:BRANCH_COLORS[br], width:2.6},
      customdata:cd,
      hovertemplate:"dist %{x:.0f} m · alt %{y:.0f} m · payload %{customdata[0]:.0f} g · leg %{customdata[1]:.2f} kJ<extra>"+br+"</extra>"
    });
  }
  out.push({
    type:"scatter", mode:"lines", name:"Payload", yaxis:"y2",
    x:r.points.map(p=>p.s), y:r.points.map(p=>p.load_g),
    line:{color:"#22c55e", width:1.8, dash:"dot"},
    hovertemplate:"dist %{x:.0f} m · payload %{y:.0f} g<extra>Payload</extra>"
  });
  return out;
}

function profileLayout(i){
  const r = DATA.routes[i], shapes = [];
  let lastLeg = -1;
  for (const p of r.points){
    if (p.leg !== lastLeg){ lastLeg = p.leg;
      shapes.push({type:"line", x0:p.s, x1:p.s, y0:0, y1:1, yref:"paper",
        line:{color:"#334155", width:1, dash:"dot"}});
    }
  }
  const last = r.points[r.points.length-1];
  shapes.push({type:"line", x0:last.s, x1:last.s, y0:0, y1:1, yref:"paper",
    line:{color:"#334155", width:1, dash:"dot"}});
  return {
    paper_bgcolor:"#0b0f19", plot_bgcolor:"#0b0f19",
    font:{color:"#94a3b8", family:"Inter,Arial,sans-serif", size:9},
    margin:{l:48, r:48, t:26, b:34}, hovermode:"closest",
    legend:{orientation:"h", x:0, y:1.14, font:{size:9}, bgcolor:"rgba(0,0,0,0)"},
    xaxis:{title:{text:"Cumulative horizontal distance (m)", font:{size:9}},
      gridcolor:"#1e293b", zeroline:false, tickfont:{size:8}},
    yaxis:{title:{text:"Altitude (m)", font:{size:9}}, gridcolor:"#1e293b",
      zeroline:false, rangemode:"tozero", tickfont:{size:8}},
    yaxis2:{title:{text:"Payload (g)", font:{size:9}}, overlaying:"y", side:"right",
      gridcolor:"rgba(0,0,0,0)", zeroline:false, rangemode:"tozero", tickfont:{size:8},
      showgrid:false},
    shapes:shapes,
    hoverlabel:{bgcolor:"#0f172a", bordercolor:"#334155", font:{color:"#e2e8f0", size:10}}
  };
}

function drawBattery(){
  document.getElementById("max-util").textContent =
    `max ${fmt(DATA.battery.max_route_kJ)} kJ · ${fmt(DATA.battery.max_util_pct)}%`;
  Plotly.newPlot("battery", batteryTraces(), batteryLayout(), CFG);
}

function drawRouteList(){
  const el = document.getElementById("route-list");
  el.innerHTML = DATA.routes.map((r,i)=>`
    <div class="rrow${i===0?" active":""}" data-i="${i}">
      <span class="dot" style="background:${ROUTE_COLORS[i%ROUTE_COLORS.length]}"></span>
      <span class="rname">R${i+1}</span>
      <span class="rmeta">${r.customers} stops · ${fmt(r.energy_kJ)} kJ · ${fmt(100*r.energy_kJ/P)}%</span>
      <span class="rbar"><i style="width:${Math.min(100,100*r.energy_kJ/P)}%;background:${ROUTE_COLORS[i%ROUTE_COLORS.length]}"></i></span>
    </div>`).join("");
  el.querySelectorAll(".rrow").forEach(row=>{
    row.addEventListener("click", ()=>selectRoute(Number(row.dataset.i)));
  });
}

function selectRoute(i){
  selected = i;
  const lineOpacity = [], lineWidth = [], stopOpacity = [];
  DATA.routes.forEach((r,k)=>{
    lineOpacity.push(k===i ? 1 : 0.16);
    lineWidth.push(k===i ? 8 : 3.6);
    stopOpacity.push(k===i ? 1 : 0.22);
  });
  Plotly.restyle("scene", {"opacity":lineOpacity, "line.width":lineWidth}, routeLineIdx);
  Plotly.restyle("scene", {"opacity":stopOpacity}, routeStopIdx);
  Plotly.restyle("battery", {"marker.opacity":DATA.routes.map((r,k)=>k===i?1:0.42)}, [0]);
  document.querySelectorAll(".rrow").forEach((row,k)=>row.classList.toggle("active", k===i));
  const r = DATA.routes[i];
  document.getElementById("sel-label").textContent =
    `R${i+1} · ${r.customers} stops · ${fmt(r.energy_kJ)} kJ · flight ${fmt(r.flight_kJ)} + hover ${fmt(r.hover_kJ)} kJ`;
  Plotly.react("profile", profileTraces(i), profileLayout(i), CFG);
}

function bindUI(){
  const cams = {
    iso:{eye:{x:1.35,y:-1.45,z:1.05}, center:{x:0,y:0,z:-0.1}},
    top:{eye:{x:0,y:0,z:2.45}, center:{x:0,y:0,z:0}, up:{x:0,y:1,z:0}},
    side:{eye:{x:2.45,y:0,z:0.55}, center:{x:0,y:0,z:-0.1}}
  };
  document.querySelectorAll("[data-cam]").forEach(b=>{
    b.addEventListener("click", ()=>Plotly.relayout("scene", {"scene.camera":cams[b.dataset.cam]}));
  });
  document.getElementById("tg-build").addEventListener("change", e=>{
    Plotly.restyle("scene", {"visible":e.target.checked}, buildingTraceIdx);
  });
  document.getElementById("tg-stops").addEventListener("change", e=>{
    Plotly.restyle("scene", {"visible":e.target.checked}, stopTraceIdx);
  });
  document.getElementById("tg-routes").addEventListener("change", e=>{
    Plotly.restyle("scene", {"visible":e.target.checked},
      routeLineIdx.concat(routeStopIdx));
  });
  document.getElementById("scene").on("plotly_click", e=>{
    if (!e.points || !e.points.length) return;
    const nm = e.points[0].data.name || "";
    const m = nm.match(/^R(\d+)/);
    if (m) selectRoute(Number(m[1])-1);
  });
  document.getElementById("battery").on("plotly_click", e=>{
    if (e.points && e.points.length) selectRoute(e.points[0].pointNumber);
  });
}

buildScene();
Plotly.newPlot("scene", sceneTraces, sceneLayout(), CFG);
drawBattery();
drawRouteList();
bindUI();
selectRoute(0);
</script>
</body>
</html>
"""


INDEX = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Aero-GCS — Interactive 3D Flight Plans</title>
<style>
 :root{--bg:#0b0f19;--panel:#0f172a;--line:#1e293b;--ink:#e2e8f0;--muted:#94a3b8;--accent:#38bdf8}
 *{box-sizing:border-box}
 body{margin:0;background:var(--bg);color:var(--ink);
  font-family:Inter,Arial,Helvetica,"Segoe UI",sans-serif}
 .wrap{max-width:1180px;margin:0 auto;padding:34px 22px 56px}
 .eyebrow{font-size:10px;letter-spacing:2.4px;color:var(--accent);font-weight:700}
 h1{margin:6px 0 6px;font-size:30px;letter-spacing:.2px}
 .lead{color:var(--muted);font-size:13px;line-height:1.65;max-width:900px}
 .lead b{color:var(--ink)}
 .video{display:flex;gap:10px;flex-wrap:wrap;margin:18px 0 8px}
 .video a{display:inline-flex;align-items:center;gap:8px;background:#0c4a6e;color:#e0f2fe;
  text-decoration:none;border:1px solid #0284c7;border-radius:9px;padding:8px 14px;font-size:12px}
 .video a.alt{background:#0f172a;color:#cbd5e1;border-color:#334155}
 .video a:hover{filter:brightness(1.15)}
 .note{margin:8px 0 0;font-size:10.5px;color:#64748b;line-height:1.6;max-width:900px}
 h2{font-size:12px;letter-spacing:1.6px;color:var(--muted);text-transform:uppercase;
  margin:28px 0 10px;font-weight:600}
 .grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}
 .citycol{display:flex;flex-direction:column;gap:9px}
 .cityhead{font-size:12px;color:var(--ink);font-weight:700;padding:0 2px 3px;
  border-bottom:1px solid var(--line)}
 .cityhead span{color:var(--muted);font-weight:400;font-size:10px;margin-left:6px}
 a.cell{display:block;background:var(--panel);border:1px solid var(--line);border-radius:11px;
  padding:11px 12px;text-decoration:none;color:inherit;transition:border-color .15s,transform .15s}
 a.cell:hover{border-color:#38bdf8;transform:translateY(-1px)}
 .cell-top{display:flex;justify-content:space-between;align-items:baseline}
 .cell-scale{font-size:19px;font-weight:800;color:var(--ink);font-variant-numeric:tabular-nums}
 .cell-scale small{font-size:9px;color:var(--muted);font-weight:500;margin-left:2px}
 .cell-gap{font-size:11px;color:var(--accent);font-variant-numeric:tabular-nums}
 .cell-meta{margin-top:5px;font-size:9.5px;color:var(--muted);line-height:1.5}
 .cell-meta b{color:#cbd5e1;font-weight:600}
 .cell-bar{height:3px;background:#1e293b;border-radius:2px;overflow:hidden;margin-top:7px}
 .cell-bar i{display:block;height:100%;background:linear-gradient(90deg,#38bdf8,#22d3ee)}
 .notes{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin-top:12px}
 .note{background:var(--panel);border:1px solid var(--line);border-radius:11px;padding:12px 14px}
 .note h3{margin:0 0 5px;font-size:11px;color:var(--ink)}
 .note p{margin:0;font-size:10px;color:var(--muted);line-height:1.6}
 .note a{color:#7dd3fc;text-decoration:none}
 .prov{margin-top:22px;font-size:10px;color:#64748b;line-height:1.7;
  border-top:1px solid var(--line);padding-top:14px}
 .prov b{color:#94a3b8}
 @media(max-width:900px){.grid,.notes{grid-template-columns:1fr}}
</style>
</head>
<body>
<div class="wrap">
 <div class="eyebrow">AERO-GCS · SUPPLEMENTARY MATERIAL</div>
 <h1>Interactive 3D Flight Plans</h1>
 <p class="lead">
  Nine feasible Aero-GCS dispatches with certified open intervals on real city geometry:
  Singapore Marina Bay, Shenzhen Futian and Shanghai Lujiazui at 60 / 90 / 120 nodes. Every route
  is replayed by the production <b>HLCO-TG</b> oracle used in the paper (direct / overtop / bypass
  branches) and respects the onboard battery ceiling <b>E_usable = 360 kJ</b>. The shipped lower bound
  is valid for every model-feasible continuous trajectory; the gap is not closed.
  Click any cell to orbit the city, inspect per-route energy, and read the altitude–payload profile.
 </p>
 <div class="video">
  <a href="./video/aero_gcs_90s_en.mp4">▶ 90 s paper walkthrough · English</a>
  <a class="alt" href="./video/aero_gcs_90s_zh.mp4">▶ 90 秒论文讲解 · 中文</a>
 </div>
 <p class="note">The 90 s film summarises the paper's motivation, validation and final nine-cell certificates; the nine pages below are the full per-route evidence (SG / SZ / SH × 60 / 90 / 120). Subtitles: <a href="./video/aero_gcs_90s_en.srt">EN SRT</a> · <a href="./video/aero_gcs_90s_zh.srt">ZH SRT</a>. Data: <a href="./S1_instances/singapore_marinabay_60nodes.json">S1 instance example</a> (all nine in <code>S1_instances/</code>) · <a href="./S2_certified_dispatch.json">S2 dispatch JSON</a>.</p>

 <h2>Nine benchmark cells</h2>
 <div class="grid">
  __CARDS__
 </div>

 <h2>What the three numbers mean</h2>
 <div class="notes">
  <div class="note"><h3>Open-interval gap</h3><p>The plan ships with a proven global lower bound:
   gap = (UB − LB)/UB. All nine certificates have status <code>open_interval</code>:
   LB ≤ Z<sup>cont</sup> ≤ UB, not a closed optimum.</p></div>
  <div class="note"><h3>Route energy vs 360 kJ</h3><p>Each bar is one sortie's executed energy
   (hover + flight). The dotted red line is the usable battery. No certified route crosses it.</p></div>
  <div class="note"><h3>Branch decomposition</h3><p>Blue = direct cruise, orange = vertical overtop,
   red = lateral bypass. The profile colors each leg by the branch actually flown.</p></div>
 </div>

 <div class="prov">
  <b>Data provenance.</b> Building footprints, customer coordinates, final feasible route plans, and
  online depth-flow/HLCO-TG open-interval certificates are consolidated in
  <code>_src/viewer_data/*.json</code> (real LOD1 prisms, 342 / 138 / 206 buildings for SG / SZ / SH).
  Battery ceiling: 360 kJ. No synthetic geometry, no manual route edits. All pages run offline from
  <code>assets/plotly.min.js</code>.
 </div>
</div>
</body>
</html>
"""


def stats_line(payload):
    c = payload["certificate"]
    b = payload["battery"]
    f = payload["fleet"]
    return (f'Fleet K={f["K"]} · {f["routes"]} routes · '
            f'LB <b>{lb2(c["lb_kJ"]):.2f} kJ</b> · UB <b>{ub2(c["ub_kJ"]):.2f} kJ</b> · '
            f'open-interval gap <b>{c["gap_pct"]:.2f}%</b> · '
            f'max route <b>{b["max_route_kJ"]:.1f} kJ</b> ({b["max_util_pct"]:.1f}% of 360 kJ)')


def build_page(cell):
    payload = load(DATA_DIR / f"{cell}.json")
    html = (PAGE
            .replace("__TITLE__", f'Aero-GCS Flight Plan — {payload["city_label"]} · {payload["n"]} nodes')
            .replace("__CITY__", payload["city_label"])
            .replace("__N__", str(payload["n"]))
            .replace("__STATS__", stats_line(payload))
            .replace("__NAV__", nav_html(cell))
            .replace("__DATA__", json.dumps(payload, ensure_ascii=False, separators=(",", ":"))))
    out = VIZ_DIR / f"{cell}.html"
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)
    return out, len(html)


def build_index(facts):
    cards = []
    for ab, city, short in CITIES:
        rows = []
        for n in SCALES:
            cell = f"{ab}_{n}"
            f = facts[cell]
            rows.append(f'''<a class="cell" href="./viz/{cell}.html">
 <div class="cell-top"><span class="cell-scale">{n}<small>nodes</small></span>
  <span class="cell-gap">gap {f["gap_pct"]:.2f}%</span></div>
 <div class="cell-meta">K={f["K"]} · {f["routes"]} routes · LB <b>{lb2(f["lb_kJ"]):.2f}</b> · UB <b>{ub2(f["ub_kJ"]):.2f} kJ</b><br>
  max route <b>{f["max_route_kJ"]:.1f} kJ</b> ({f["max_util_pct"]:.1f}%)</div>
 <div class="cell-bar"><i style="width:{min(100, f["max_util_pct"]):.1f}%"></i></div>
</a>''')
        cards.append(f'''<div class="citycol">
 <div class="cityhead">{city}<span>{short}</span></div>
 {"".join(rows)}
</div>''')
    html = INDEX.replace("__CARDS__", "\n".join(cards))
    with open(OUT_INDEX, "w", encoding="utf-8") as f:
        f.write(html)
    return OUT_INDEX


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cells", default="", help="comma-separated cells")
    args = ap.parse_args()
    facts = load(DATA_DIR / "facts.json")
    cells = [c for c in facts.keys() if c.split("_")[0] in ("sg", "sz", "sh")]
    if args.cells:
        cells = [c for c in args.cells.split(",") if c in facts]
    for cell in cells:
        out, size = build_page(cell)
        print(f"[viewer] {out.name}  {size/1024:.0f} KB")
    if not args.cells:
        out = build_index(facts)
        print("[index]", out)


if __name__ == "__main__":
    main()
