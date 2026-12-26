"""Decode files independently of film.py and recognize text without a supplied lexicon."""
from concurrent.futures import ThreadPoolExecutor
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import wave

import numpy as np
from PIL import Image

from corpus import facts, inputs


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read_output(*cmd, **kw):
    return subprocess.check_output(cmd, **kw)


def ocr(frame):
    # Put fixed rectangular text crops in reading order, excluding chart geometry.
    image = Image.fromarray(frame).convert("L")
    tile = Image.new("L", (850, 330), 255)
    tile.paste(image.crop((20, 72, 845, 190)), (0, 4))
    for k, cy in enumerate([255, 351]):
        tile.paste(image.crop((20, cy - 30, 140, cy + 30)), (0, 140 + k * 90))
        tile.paste(image.crop((590, cy - 30, 840, cy + 30)), (150, 140 + k * 90))
    buf = io.BytesIO()
    tile.resize((1700, 660)).save(buf, format="PNG")
    result = read_output("tesseract", "stdin", "stdout", "-l", "eng", "--psm", "6",
                         input=buf.getvalue(), env={**os.environ, "OMP_THREAD_LIMIT": "1"})
    return " ".join(result.decode().split())


def visible(row, text):
    def tokens(s):
        return re.findall(r"[a-z]+|\d+(?:\.\d+)?|%", s.lower().replace(",", ""))
    sign, pct = facts(row)
    desc = "population people" if row["measure"] == "population" else "fertility births per woman"
    dates = " ".join(f"{y} {a}" for y, a in zip(row["years"], row["values"], strict=True))
    return tokens(text) == tokens(f'{row["place"]} {sign} {pct}% {desc} {dates}')


def widths(gray):
    # Averages over the interior of a bar separate it from its pale rail.
    return [int((gray[cy - 6:cy + 6, 144:587].mean(0) < 155).sum()) for cy in (255, 351)]


def decode(path):
    opts = ["ffmpeg", "-nostdin", "-v", "error", "-threads", "1", "-filter_threads", "1", "-i", str(path)]
    trajectory = []
    pixels = 864 * 486
    with subprocess.Popen(opts + ["-an", "-pix_fmt", "gray", "-f", "rawvideo", "-"],
                          stdout=subprocess.PIPE) as proc:
        while True:
            chunk = proc.stdout.read(pixels)
            if not chunk:
                break
            final = np.frombuffer(chunk, np.uint8).reshape(486, 864)
            trajectory.append(widths(final))
        if proc.wait() != 0 or not trajectory:
            raise RuntimeError("invalid movie")
    aac = read_output(*opts, "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-")
    return np.array(trajectory), final, np.frombuffer(aac, "<i2").astype(float)


def audio_video(wav, trajectory, aac, streams):
    with wave.open(str(wav), "rb") as fp:
        if (fp.getnchannels(), fp.getsampwidth(), fp.getframerate()) != (1, 2, 16000):
            raise ValueError("unexpected raw audio")
        ref = np.frombuffer(fp.readframes(fp.getnframes()), "<i2").astype(float)
    n = min(len(ref), len(aac))
    ref_energy, aac_energy = (ref[:n] ** 2).sum(), (aac[:n] ** 2).sum()
    corr = (ref[:n] * aac[:n]).sum() / max(1., np.sqrt(ref_energy * aac_energy))
    info = {s["codec_type"]: s for s in streams}
    a, v = info["audio"], info["video"]
    ok = (len(streams) == 2 and a["codec_name"] == "aac" and v["codec_name"] == "h264"
          and (v["width"], v["height"], v["avg_frame_rate"]) == (864, 486, "12/1")
          and abs(float(a["start_time"]) - float(v["start_time"])) <= 1 / 16000
          and abs(float(a["duration"]) - float(v["duration"])) <= .01
          and abs(len(ref) - len(trajectory) * 16000 / 12) <= .51
          and abs(len(ref) - len(aac)) <= 1024 and corr > .97)
    return bool(ok), round(float(corr), 7)


def motion_ok(row, trajectory, still):
    target = np.array(row["values"], float)
    target *= 443 / target.max()
    loss = max(np.abs(trajectory[-1] - target).max(), np.abs(widths(still) - target).max())
    moving = (np.diff(trajectory, axis=0) > 1).sum(axis=0)
    ok = (np.max(trajectory[0]) <= 1 and np.min(moving) >= 8
          and np.diff(trajectory, axis=0).min() >= -1 and loss <= 1.51
          and np.abs(trajectory[-len(trajectory) // 4:] - target).max() <= 1.51)
    return bool(ok), round(float(loss), 4)


def inspect(row, folder):
    movie = folder / "motion.mp4"
    wav = folder / "speech.wav"
    streams = json.loads(read_output("ffprobe", "-v", "error", "-show_streams",
                                     "-of", "json", str(movie)))["streams"]
    still = np.asarray(Image.open(folder / "still.png").convert("L"))
    trajectory, final, audio = decode(movie)
    checks, corr = audio_video(wav, trajectory, audio, streams)
    motion, residual = motion_ok(row, trajectory, still)
    readings = [ocr(x) for x in (still, final)]
    fields = [visible(row, s) for s in readings]
    hashes = {key: digest(folder / key) for key in ("text.txt", "speech.wav", "still.png", "motion.mp4")}
    return dict(row=row["id"], hashes=hashes, geometry=motion, error_px=residual,
                frames=len(trajectory), sync=checks, corr=corr, ocr=readings, read=fields)


def worker(args):
    row, part, root = args
    result = inspect(row, root / part / f'{row["id"]:03}')
    return dict(part=part, **result)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    ap.add_argument("part", nargs="+", choices=["draft", "edit", "template", "event", "exact", "patch", "location"])
    ap.add_argument("--only", type=int, nargs="+")
    ap.add_argument("--jobs", type=int, default=2)
    args = ap.parse_args()
    todo = [(r, part, args.root) for part in args.part for r in inputs()
            if args.only is None or r["id"] in args.only]
    with ThreadPoolExecutor(args.jobs) as pool:
        for result in pool.map(worker, todo):
            print(json.dumps(result, separators=(",", ":")), flush=True)
