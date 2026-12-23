# -*- coding: utf-8 -*-
"""Generate EN/ZH narration, fit each act to its 90 s slot, and build SRT files."""
import asyncio
import array
import json
import re
import subprocess
import wave
from pathlib import Path

import edge_tts

HERE = Path(__file__).resolve().parent
TTS = HERE / "tts"
TTS.mkdir(exist_ok=True)
FF = "ffmpeg"
SR = 44100
TOTAL = 87.6
ACT_START = [0.0, 9.0, 18.0, 25.6, 35.6, 47.6, 59.6, 68.6, 78.6]
ACT_SLOT = [9.0, 9.0, 7.6, 10.0, 12.0, 12.0, 9.0, 10.0, 9.0]
VOICES = {"en": "en-US-AndrewNeural", "zh": "zh-CN-YunxiNeural"}


def parse_script(path):
    text = Path(path).read_text(encoding="utf-8")
    blocks = re.findall(r"\[(\d+)-(\d+)\]\s*\n(.+?)(?=\n\[\d+-\d+\]|\Z)", text, re.S)
    out = []
    for a, b, body in blocks:
        body = " ".join(line.strip() for line in body.strip().splitlines() if line.strip())
        out.append({"a": float(a), "b": float(b), "text": body})
    return out


async def synth(text, voice, path):
    for attempt in range(4):
        try:
            await edge_tts.Communicate(text, voice, rate="-2%").save(str(path))
            return
        except Exception:
            if attempt == 3:
                raise
            await asyncio.sleep(1.5 * (attempt + 1))


def to_wav(src, dst, tempo=1.0):
    cmd = [FF, "-y", "-loglevel", "error", "-i", str(src)]
    if abs(tempo - 1.0) > 1e-3:
        cmd += ["-filter:a", f"atempo={tempo:.4f}"]
    cmd += ["-ar", str(SR), "-ac", "1", str(dst)]
    subprocess.run(cmd, check=True)


def read_wav(path):
    with wave.open(str(path), "rb") as w:
        assert w.getnchannels() == 1 and w.getsampwidth() == 2
        sr = w.getframerate()
        data = w.readframes(w.getnframes())
    return sr, array.array("h", data)


def srt_time(sec):
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def split_chunks(text, lang):
    """Split a narration segment into subtitle-sized chunks at natural punctuation."""
    if lang == "zh":
        pieces = [p.strip() for p in re.split(r"(?<=[，；。！？])", text) if p.strip()]
        maxlen = 34
    else:
        pieces = [p.strip() for p in re.split(r"(?<=[,;.!?])\s+", text) if p.strip()]
        maxlen = 76
    chunks, cur = [], ""
    for p in pieces:
        cand = (cur + (" " if lang == "en" and cur else "") + p)
        if len(cand) > maxlen and cur:
            chunks.append(cur)
            cur = p
        else:
            cur = cand
    if cur:
        chunks.append(cur)
    out = []
    for c in chunks:
        if len(c) <= maxlen * 1.35:
            out.append(c)
            continue
        if lang == "en":
            words, line = c.split(), []
            for w in words:
                if len(" ".join(line + [w])) > maxlen and line:
                    out.append(" ".join(line)); line = [w]
                else:
                    line.append(w)
            if line:
                out.append(" ".join(line))
        else:
            for i in range(0, len(c), maxlen):
                out.append(c[i:i + maxlen])
    return out


def build_srt(segments, lang):
    lines = []
    idx = 1
    for seg in segments:
        chunks = split_chunks(seg["text"], lang)
        total_chars = sum(max(1, len(c)) for c in chunks)
        t = seg["start"]
        for c in chunks:
            dur = max(1.6, seg["dur"] * len(c) / total_chars)
            end = min(seg["start"] + seg["dur"], t + dur)
            if end - t < 0.8:
                end = t + 0.8
            lines.append(f"{idx}\n{srt_time(t)} --> {srt_time(end)}\n{c}\n")
            idx += 1
            t = end + 0.05
    return "\n".join(lines)


def make(lang):
    src = HERE / f"narration_{lang}.txt"
    blocks = parse_script(src)
    assert len(blocks) == 9, (lang, len(blocks))
    segs = []
    for i, b in enumerate(blocks):
        mp3 = TTS / f"{lang}_{i}.mp3"
        wav = TTS / f"{lang}_{i}.wav"
        print(f"[{lang}] synth {i}: {b['text'][:70]}...")
        asyncio.run(synth(b["text"], VOICES[lang], mp3))
        # measure raw duration
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(mp3)],
            capture_output=True, text=True, check=True)
        raw = float(probe.stdout.strip())
        slot = ACT_SLOT[i]
        tempo = 1.0
        if raw > slot - 0.35:
            tempo = min(1.30, raw / (slot - 0.35))
        to_wav(mp3, wav, tempo)
        sr, frames = read_wav(wav)
        dur = len(frames) / sr
        if dur > slot - 0.15:
            # hard trim as a last resort
            frames = frames[: int((slot - 0.15) * sr)]
            dur = len(frames) / sr
        segs.append({"start": ACT_START[i], "dur": dur, "text": b["text"],
                     "tempo": tempo, "raw": raw})
        print(f"   raw {raw:.2f}s  tempo {tempo:.3f}  fitted {dur:.2f}s  slot {slot:.1f}s")

    total = array.array("h", [0]) * int(TOTAL * SR)
    for s in segs:
        _, frames = read_wav(TTS / f"{lang}_{segs.index(s)}.wav")
        off = int(s["start"] * SR)
        n = min(len(frames), len(total) - off)
        total[off:off + n] = frames[:n]
    out_wav = TTS / f"narration_{lang}.wav"
    with wave.open(str(out_wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(total.tobytes())
    out_mp3 = TTS / f"narration_{lang}.mp3"
    subprocess.run([FF, "-y", "-loglevel", "error", "-i", str(out_wav),
                    "-c:a", "libmp3lame", "-b:a", "192k", str(out_mp3)], check=True)
    srt = HERE / f"narration_{lang}.srt"
    srt.write_text(build_srt(segs, lang), encoding="utf-8")
    # subtitle track for the film scene (act starts are fixed, text chunks follow the audio)
    subs, idx = [], 0
    for seg in segs:
        chunks = split_chunks(seg["text"], lang)
        total_chars = sum(max(1, len(c)) for c in chunks)
        t = seg["start"]
        for c in chunks:
            dur = max(1.6, seg["dur"] * len(c) / total_chars)
            end = min(seg["start"] + seg["dur"], t + dur)
            if end - t < 0.8:
                end = t + 0.8
            subs.append({"a": int(round(t * 1000)), "b": int(round(end * 1000)), "t": c})
            idx += 1
            t = end + 0.05
    (HERE / f"subs_{lang}.json").write_text(
        json.dumps(subs, ensure_ascii=False, indent=1), encoding="utf-8")
    (HERE / f"subs_v8_{lang}.json").write_text(
        json.dumps(subs, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[{lang}] wrote {out_mp3}, {srt} and subs_{lang}.json")


if __name__ == "__main__":
    make("en")
    make("zh")
