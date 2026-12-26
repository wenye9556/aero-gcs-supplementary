# Aero-GCS — Interactive Supplementary Material

Supplementary material for the EJOR submission *"Online Trajectory Oracles and Path-Valid Certificates for Energy-Minimal Three-Dimensional Urban Drone Routing"* (Aero-GCS).

**Live gallery:** <https://wenye9556.github.io/aero-gcs-supplementary/>  
**Code and certificates:** <https://github.com/wenye9556/Aero-GCS>

## Contents

| Path | Description |
|---|---|
| `index.html` | Landing page: nine benchmark cells (Singapore / Shenzhen / Shanghai at 60 / 90 / 120 nodes) with final open-interval summaries, dataset/subtitle links, viewers and both films |
| `S1_instances/` | Supplementary file S1: the nine benchmark instance files (identical to the canonical `data/instances` in the main repository) |
| `S2_certified_dispatch.json` | Supplementary file S2: final feasible route sequences, loads, route energies, LB/UB/gap and `open_interval` status for all nine cells |
| `viz/*.html` | Supplementary file S3: interactive 3D flight-plan visualizations (Plotly, self-contained, offline) for all nine cells |
| `video/aero_gcs_90s_{en,zh}.mp4` | Supplementary file S4: 90-second narrated walkthrough (English / Mandarin), with external `.srt` subtitles |
| `assets/plotly.min.js` | Bundled Plotly library (pages run fully offline) |
| `_src/` | Reproducible build chain: viewer/S2/video data builders, TTS/subtitle builder, inset-figure painter, 90 s scene and Playwright renderer |

## Final certified results shown here

All nine rows are `open_interval` certificates for the unrestricted continuous model: LB is the online ordered depth-flow global lower bound, UB is the energy of an explicit feasible HLCO-TG height-layer dispatch, and gap = (UB − LB)/UB. **Endpoints are displayed conservatively outward** (LB down, UB up to two decimals).

- LB **912.75–1,894.13 kJ**; UB **948.23–2,016.45 kJ**
- Gaps **3.59%–6.07%** (mean **4.93%**, median **5.15%**)
- All UBs pass clearance, payload-capacity and the 360 kJ route-battery check; largest single route **334.46 kJ** (SZ60)
- These are open intervals, **not closed optima**; the historical 21-anchor planner-cost baseline (2.70%–11.45%) certifies a different finite table and is reported separately in the paper
- Historical planar-versus-3D diagnostic (different cost object, 21-anchor campaign): 3D replay is **1.53–2.17×** the planar estimate and **13/72 (18.1%)** of sorties exceed 360 kJ

## How to view

- **Online:** open the GitHub Pages link above.
- **Offline:** clone/download this repository and open `index.html`; all pages are self-contained and only the films use relative `video/*.mp4` paths.
- **Rebuild (from the main project):** run `_src/build_viewer_data.py --jobs 4` → `build_s2_dispatch.py` → `build_viewers.py` → `build_video_data_90.py` → `make_video_figs.py` → `make_tts.py` → `render_video.py`. Inputs default to the parent Aero-GCS project or `AERO_PROJECT_DIR`.

## Data provenance and licences

- Building footprints and customer coordinates are OpenStreetMap-derived LOD1 prisms (342 / 138 / 206 buildings for Singapore Marina Bay / Shenzhen Futian / Shanghai Lujiazui), © OpenStreetMap contributors under the Open Database License (ODbL).
- Routes are replayed by the production HLCO-TG oracle from the final certificates in the main repository; no synthetic geometry and no manual route edits.
- Code (scripts, HTML/JS viewers): MIT. Original videos, narration, figures and route visualisations: CC-BY 4.0. **OSM-derived building data remains ODbL and is not relicensed by CC-BY/MIT.** See `LICENSE`.
- The 90 s narration uses synthetic voices (edge-tts) generated from the scripts in `_src/narration_*.txt`; subtitles are provided as `.srt`.

## Fleet size

The two narrated MP4 files are kept in-repo (about 40 MB each) so a plain clone is fully offline; historical video takes are not distributed. The build dependencies (`_src/node_modules`) are not committed: run `npm ci` in `_src` if you need to re-render.
