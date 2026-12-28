"""Does the proposed clock approximately line up with native speech? No result enters the model."""
import os
from pathlib import Path
import subprocess
from zipfile import ZipFile
import numpy as np
from scipy.signal import correlate
from av_data import digest, dump
from rav_reader import verify
from spoken_energy import read
from spoken_source import references
from resource_opt import require


def run(root, audio, folder):
    refs = references(root)
    verify(audio/"audio_25k.zip", *refs["audio_25k.zip"])
    verify(root/"alignments.zip", *refs["alignments.zip"])
    values = []
    with ZipFile(root/"alignments.zip") as ann, ZipFile(audio/"audio_25k.zip") as a:
        for i in (1, 9):
            name = f"s{i}.zip"
            file = folder/name
            verify(file, *refs[name])
            with ZipFile(file) as v:
                paths = sorted(n for n in v.namelist() if n.startswith(f"s{i}/") and n.endswith(".mpg"))
                for path in paths[::53]:
                    key = Path(path).stem
                    rows = ann.read(f"alignments/s{i}/{key}.align").splitlines()
                    start, stop = int(rows[0].split()[1]), int(rows[-1].split()[0])
                    x = read(a.read(f"audio_25k/s{i}/{key}.wav")).astype(float)
                    require(len(x) == stop-start+501, "clock")
                    data = subprocess.check_output(["ffmpeg", "-nostdin", "-loglevel", "error", "-threads",
                           "1", "-i", "pipe:0", "-map", "0:a:0", "-ac", "1", "-ar", "25000", "-f",
                           "f32le", "-"], input=v.read(path), timeout=60)
                    y = np.frombuffer(data, np.float32).astype(float)
                    require(len(y) >= len(x), "duration")
                    x -= x.mean()
                    y -= y.mean()
                    corr = correlate(y, x, mode="valid", method="fft")
                    lag = int(np.argmax(abs(corr)))
                    coef = corr[lag]/np.linalg.norm(x)/np.linalg.norm(y[lag:lag+len(x)])
                    values.append((lag-start, coef))
    delay, match = np.array(values).T
    require(len(values) == 38, "cross-check")
    return dict(checked=len(values), relative_to_lexical=[int(delay.min()), int(delay.max())],
                max_difference_ms=float(abs(delay+250).max()/25.), minimum=float(match.min()),
                median=float(np.median(match)), source=digest(__file__), assumptions=digest("SPOKEN_TIMING.md"))


if __name__ == "__main__":
    root = Path(os.environ["GRID_ROOT"])
    print(dump(Path("spoken-sync.json"), run(root, Path(os.environ.get("GRID_AUDIO", root)),
               Path(os.environ.get("GRID_SYNC", root)))))
