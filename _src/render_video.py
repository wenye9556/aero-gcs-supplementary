# -*- coding: utf-8 -*-
"""Render the 90 s Aero-GCS film in EN/ZH with Playwright + ffmpeg.

Requirements: Playwright Chromium (the scene imports three.js from
``_src/node_modules``) and ffmpeg on PATH.  Intermediate JPEG frames are
written to the system temp directory and removed after encoding.
"""
import argparse
import functools
import http.server
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
VIDEO = ROOT / "video"
DUR = 90.8
FPS = 30
N = int(round(DUR * FPS))


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--langs", default="en,zh")
    ap.add_argument("--port", type=int, default=8767)
    ap.add_argument("--crf", type=int, default=20)
    ap.add_argument("--keep-frames", action="store_true")
    args = ap.parse_args()
    langs = [x.strip() for x in args.langs.split(",") if x.strip()]
    for lang in langs:
        if not (HERE / "tts" / f"narration_{lang}.mp3").exists():
            raise SystemExit(f"missing narration_{lang}.mp3; run make_tts.py first")
        if not (HERE / "node_modules" / "three").exists():
            raise SystemExit("missing _src/node_modules/three; run `npm ci` in _src")
    VIDEO.mkdir(parents=True, exist_ok=True)
    tmp_root = Path(tempfile.gettempdir()) / "aero_video_frames"
    handler = functools.partial(QuietHandler, directory=str(HERE))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=["--use-gl=angle", "--enable-webgl", "--ignore-gpu-blocklist",
                      "--disable-gpu-sandbox"],
            )
            for lang in langs:
                fdir = tmp_root / lang
                if fdir.exists():
                    shutil.rmtree(fdir)
                fdir.mkdir(parents=True)
                page = browser.new_page(viewport={"width": 1920, "height": 1080},
                                        device_scale_factor=1)
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto(f"http://127.0.0.1:{args.port}/v8/scene.html?lang={lang}&scale=1",
                          wait_until="load", timeout=180000)
                page.wait_for_function("window.READY !== undefined", timeout=180000)
                page.evaluate("window.READY")
                page.wait_for_timeout(500)
                t0 = time.time()
                for i in range(N):
                    ms = i * 1000.0 / FPS
                    page.evaluate(f"window.render({ms:.3f})")
                    page.screenshot(path=str(fdir / f"f_{i:05d}.jpg"),
                                    type="jpeg", quality=94)
                    if i % 300 == 0:
                        print(f"[{lang}] frame {i}/{N} elapsed {time.time()-t0:.0f}s",
                              flush=True)
                page.close()
                out = VIDEO / f"aero_gcs_90s_{lang}.mp4"
                cmd = [
                    "ffmpeg", "-y", "-loglevel", "error",
                    "-framerate", str(FPS), "-i", str(fdir / "f_%05d.jpg"),
                    "-i", str(HERE / "tts" / f"narration_{lang}.mp3"),
                    "-c:v", "libx264", "-preset", "medium", "-crf", str(args.crf),
                    "-profile:v", "high", "-level", "4.0",
                    "-vf", "scale=in_range=full:out_range=tv,format=yuv420p",
                    "-color_range", "tv",
                    "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
                    "-t", f"{DUR:.3f}", "-movflags", "+faststart", str(out),
                ]
                subprocess.run(cmd, check=True)
                shutil.copyfile(HERE / f"narration_{lang}.srt",
                                VIDEO / f"aero_gcs_90s_{lang}.srt")
                print(f"[{lang}] wrote {out} in {time.time()-t0:.0f}s "
                      f"errors={errors[:3]}", flush=True)
                if not args.keep_frames:
                    shutil.rmtree(fdir, ignore_errors=True)
            browser.close()
    finally:
        httpd.shutdown()
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
