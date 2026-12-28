"""Render an original narrated historical comparison, one source row at a time."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
import subprocess

from PIL import Image, ImageDraw, ImageFont

from speech import FPS, lines, wav
from corpus import inputs, facts

W, H = 864, 486
BG, INK, SEA, TEAL, GREY = "#f7f6ed", "#0b2d3b", "#125675", "#028270", "#dbe3df"
FONT = Path("/usr/share/fonts/truetype/dejavu")


@lru_cache(maxsize=24)
def font(size, bold=True):
    return ImageFont.truetype(str(FONT / ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")), size)


def draw_text(canvas, center, text, size=26, color=INK, bold=True, anchor="lm"):
    canvas.text(center, text, font=font(size, bold), fill=color, anchor=anchor)


def card(row):
    image = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, W, 9), fill=TEAL)
    draw_text(draw, (44, 50), "HISTORICAL ESTIMATES", 19, SEA)
    draw_text(draw, (820, 50), "GAPMINDER", 18, SEA, False, "rm")
    place = row["place"]
    size = 48
    while font(size).getlength(place) > 540:
        size -= 1
    draw_text(draw, (42, 111), place, size)
    verb, value = facts(row)
    draw_text(draw, (821, 111), f"{verb.upper()} {value}%", 34, TEAL, True, "rm")
    measure = row["measure"].title()
    unit = "people" if measure == "Population" else "births per woman"
    draw_text(draw, (45, 162), f"{measure}  /  {unit}", 24, INK, False)
    draw.line((44, 201, 820, 201), fill=GREY, width=2)
    for k, (year, raw) in enumerate(zip(row["years"], row["values"], strict=True)):
        cy = 255 + 96 * k
        text = f"{int(raw):,}" if measure == "Population" else raw
        draw_text(draw, (42, cy), str(year), 28)
        draw.rectangle((144, cy - 18, 586, cy + 17), fill=GREY)
        draw_text(draw, (820, cy), text, 27, INK, True, "rm")
    draw.line((44, 405, 820, 405), fill=GREY, width=2)
    draw_text(draw, (44, 445), "Change is relative to the earlier estimate, rounded to the nearest percent.",
              19, INK, False)
    return image


def frame(base, row, phase=1.):
    panel = base.copy()
    draw = ImageDraw.Draw(panel)
    vals = list(map(float, row["values"]))
    for k, (value, color) in enumerate(zip(vals, (SEA, TEAL), strict=True)):
        cy = 255 + 96 * k
        t = max(0., min(1., phase * 1.3 - .3 * k))
        width = round(443 * value / max(vals) * t * t * (3 - 2 * t))
        if width > 0:
            draw.rectangle((144, cy - 18, 143 + width, cy + 17), fill=color)
    return panel


def produce(dirpath, row, text, spoken_line=None):
    dirpath.mkdir(parents=True, exist_ok=False)
    (dirpath / "text.txt").write_text(text + "\n")
    frames = wav(dirpath / "speech.wav", text if spoken_line is None else spoken_line)
    base = card(row)
    still = frame(base, row)
    still.save(dirpath / "still.png")
    finished = still.tobytes()
    cmd = ["ffmpeg", "-nostdin", "-loglevel", "error", "-threads", "1", "-filter_threads", "1",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-framerate", str(FPS),
           "-i", "-", "-i", "speech.wav", "-map_metadata", "-1", "-c:v", "libx264",
           "-threads:v", "1", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "18",
           "-c:a", "aac", "-b:a", "64k", "-movflags", "+faststart", "motion.mp4"]
    with subprocess.Popen(cmd, cwd=dirpath, stdin=subprocess.PIPE) as cp:
        with cp.stdin as sink:
            for j in range(frames):
                t = j / (.58 * frames)
                sink.write(frame(base, row, t).tobytes() if t < 1. else finished)
        if cp.wait() != 0:
            raise RuntimeError("video encoding failed")


def deliver(args):
    part, row, text, out = args
    folder = out / part / f'{row["id"]:03}'
    produce(folder, row, text)
    print(folder, flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("output", type=Path)
    ap.add_argument("part", nargs="+", choices=["draft", "edit", "template", "event", "exact", "patch", "location"])
    ap.add_argument("--only", type=int, nargs="+")
    ap.add_argument("--jobs", type=int, default=2)
    a = ap.parse_args()
    todo = [(part, r, text, a.output) for part in a.part
            for r, text in zip(inputs(), lines(part), strict=True)
            if a.only is None or r["id"] in a.only]
    with ThreadPoolExecutor(a.jobs) as pool:
        list(pool.map(deliver, todo))
