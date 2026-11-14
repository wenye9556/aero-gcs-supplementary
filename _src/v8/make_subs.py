# -*- coding: utf-8 -*-
"""Convert the archived v8 SRT files into the JSON cue format used by scene.html."""
import json
import re
from pathlib import Path

# v8 archived SRT folder (not distributed in this repository;
# place the archived files here if you need to rebuild subtitles)
SRC = Path(__file__).resolve().parent / "v8_subs_archive"
OUT = Path(__file__).resolve().parent


def parse(path):
    text = path.read_text(encoding="utf-8").strip()
    cues = []
    for block in re.split(r"\n\s*\n", text):
        lines = [l.strip() for l in block.splitlines() if l.strip()]
        if len(lines) < 3:
            continue
        m = re.match(r"(\d{2}):(\d{2}):(\d{2}),(\d{3}) --> (\d{2}):(\d{2}):(\d{2}),(\d{3})", lines[1])
        if not m:
            continue
        g = list(map(int, m.groups()))
        a = ((g[0] * 60 + g[1]) * 60 + g[2]) * 1000 + g[3]
        b = ((g[4] * 60 + g[5]) * 60 + g[6]) * 1000 + g[7]
        cues.append({"a": a, "b": b, "t": " ".join(lines[2:])})
    return cues


for lang in ("en", "zh"):
    cues = parse(SRC / f"aero_gcs_90s_{lang}.srt")
    (OUT.parent / f"subs_v8_{lang}.json").write_text(
        json.dumps(cues, ensure_ascii=False), encoding="utf-8"
    )
    print(lang, len(cues))
