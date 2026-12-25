"""Diagnose strict whole-record errors using a separate first-24-frame decode and no labels."""
from pathlib import Path
import os
import re
import sys
from zipfile import ZipFile
import subprocess
import numpy as np
from av_data import digest, dump
from av_extract import windows
from resource_opt import require
from spoken_source import get, references
from spoken_video import frame, load, pool, restore


def check(root, i, discard=False):
    refs = references(root)
    locked = load(root, i, refs)
    file = get(root, f"s{i}.zip", refs)
    saved = dict(zip(locked["names"].tolist(), locked["features"]))
    common = ["ffmpeg", "-nostdin", "-loglevel", "error", "-xerror", "-threads", "1", "-i",
              "pipe:0", "-filter_threads", "1", "-map", "0:v:0", "-vf",
              "fps=20,crop=268:288:46:0,scale=32:32:flags=area", "-pix_fmt", "gray"]
    tested = missed = limited = after = 0
    difference = 0.
    with ZipFile(file) as z:
        names = sorted(n for n in z.namelist() if re.fullmatch(f"s{i}/[a-z0-9]{{6}}[.]mpg", n))
        for n, key in enumerate(names):
            label = Path(key).stem
            if label in saved and n % 41:
                continue
            data = z.read(key)
            cut = subprocess.run([*common, "-frames:v", "24", "-f", "rawvideo", "-"],
                                  input=data, capture_output=True, timeout=60)
            valid = cut.returncode == 0 and len(cut.stdout) == 24*1024 and not cut.stderr
            if label not in saved:
                missed += 1
                v, error = frame(data)
                require(error and v is None, "whole-record error reproduced")
                limited += int(not valid)
                after += int(valid)
                continue
            require(valid and np.array_equal(saved[label], pool(
                    np.frombuffer(cut.stdout, np.uint8).reshape(24, 32, 32))), "earlier stop")
            full, err = frame(data)
            require(not err and np.array_equal(full[:24].ravel(),
                    np.frombuffer(cut.stdout, np.uint8)), "same decode")
            a, b = restore(saved[label])
            original = windows(np.zeros((12, 27)), full, np.zeros(19200), 12)
            difference = max(difference, float(abs(a-original[:, 27:91]).max()),
                             float(abs(b-original[:, 95:]).max()))
            tested += 1
    require(difference < 1.e-12 and tested > 0 and missed == limited+after, "summaries")
    if discard:
        file.unlink()
    return dict(archive=refs[f"s{i}.zip"][1], full_failures=missed, short_decode_failed=limited,
                short_decode_passed=after, visible_rechecks=tested, max_roundoff=difference,
                source=digest(__file__), decoder=digest("spoken_video.py"))


if __name__ == "__main__":
    root = Path(os.environ["GRID_ROOT"])
    i = int(sys.argv[1])
    print(dump(Path(f"spoken-recheck-{i}.json"), check(root, i, os.environ.get("GRID_DISCARD") == "1")))
