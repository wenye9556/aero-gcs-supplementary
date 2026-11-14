# Aero-GCS — Interactive Supplementary Material

Supplementary material for the paper *"Energy-Optimal Multi-UAV Routing in 3D Urban Airspace:
A Certified Branch-and-Price Method"* (Aero-GCS).

**Live viewer:** <https://wenye9556.github.io/aero-gcs-supplementary/>

## Contents

| Path | Description |
|---|---|
| `index.html` | Landing page: nine certified dispatches (Singapore / Shenzhen / Shanghai at N = 60/90/120) with certified-gap summaries, plus links to every visualization and both videos |
| `viz/*.html` | Interactive 3D flight-plan visualizations (Plotly, self-contained, work offline) for all nine benchmark instances and a guided SG60 demo |
| `video/aero_gcs_90s_{en,zh}.mp4` | 90-second narrated walkthrough of the framework and results (English / Mandarin, with SRT subtitles) |
| `assets/plotly.min.js` | Bundled Plotly library (all pages run fully offline) |
| `_src/` | Build scripts, narration transcripts/subtitles, TTS audio (mp3), viewer data, and the video scene source (`_src/v8/scene.html`) |

## How to view

- **Online:** open the GitHub Pages URL above — everything runs in the browser, no install.
- **Repository size note:** ~260 MB (the two narrated videos are kept in-repo so a plain clone is fully offline; historical video takes are archived internally and not distributed).
- **Offline:** clone or download this repository and open `index.html` in any modern browser
  (all pages are self-contained; only the videos reference `video/*.mp4` by relative path).

## Data provenance

- Building footprints and customer coordinates are real LOD1 prisms extracted from OpenStreetMap
  (342 / 138 / 206 buildings for Singapore Marina Bay / Shenzhen Futian / Shanghai Lujiazui).
  Building data © OpenStreetMap contributors, licensed under the Open Database License (ODbL).
- Flight plans are the certified Aero-GCS dispatch solutions reported in the paper
  (certified optimality gaps, mean 6.73%); battery ceiling 360 kJ.
- No synthetic geometry and no manual route edits: every shown trajectory is the executed
  branch (direct / overtop / bypass) returned by the obstacle-clearance oracle.

## License

- Code (scripts, HTML/JS viewers): [MIT](LICENSE)
- Videos, narration audio, and embedded route/building data: [CC-BY 4.0](LICENSE)

OpenStreetMap building data is © OpenStreetMap contributors under ODbL.
