"""Resolve whole-file rejects by the first 24 decoded frames, never by a stop flag racing read-ahead."""
from pathlib import Path
from zipfile import ZipFile
import os
import re
import sys
import subprocess
import numpy as np

from av_data import identity, digest
from resource_opt import require
from spoken_source import get, references, PEOPLE
from spoken_video import load as strict, pool

SIZE = 24*1024


def outcome(raw, truncated=False):
    opt = ["-frames:v", "24"] if truncated else []
    cmd = ["ffmpeg", "-nostdin", "-loglevel", "error", "-xerror", "-threads", "1", "-i", "pipe:0",
           "-filter_threads", "1", "-map", "0:v:0", "-vf", "fps=20,crop=268:288:46:0,scale=32:32:flags=area",
           "-pix_fmt", "gray", *opt, "-f", "rawvideo", "-"]
    try:
        p = subprocess.run(cmd, input=raw, capture_output=True, timeout=60)
    except subprocess.TimeoutExpired:
        return b"", -1, True
    return p.stdout[:SIZE], len(p.stdout)//1024, bool(p.returncode or p.stderr)


def inspect(raw):
    # A truncated process can observe an error from buffered later input. Its status
    # is diagnostic only. Compare raw frames emitted before the full strict process fails.
    a, n, failed = outcome(raw)
    if n < 24:
        return None, ("early" if failed else "short"), 0
    b, m, other = outcome(raw)
    if m < 24 or a != b or len(a) != SIZE:
        return None, "unstable", 0
    cuts = [outcome(raw, True) for _ in range(3)]
    if any(block != a for block, k, _ in cuts if k >= 24):
        return None, "unstable", 0
    return pool(np.frombuffer(a, np.uint8).reshape(24, 32, 32)), "usable", sum(int(flag) for _, _, flag in cuts)


def path(root, i):
    return root/f"prefix-{i:02}.npz"


def verify_rejects(root, i, refs, discard):
    old = strict(root, i, refs)
    errors = int(old["error"]+old["short"])
    if not errors or path(root, i).is_file():
        load(root, i, refs)
        return
    name = f"s{i}.zip"
    saved = root/"verify-windows"
    folder = saved if (saved/name).is_file() else root
    archive = get(folder, name, refs)
    kept, codes, reasons = [], [], dict(early=0, short=0, unstable=0, usable=0, read_ahead=0)
    with ZipFile(archive) as z:
        have = set(old["names"].tolist())
        files = sorted(k for k in z.namelist() if re.fullmatch(f"s{i}/[a-z0-9]{{6}}[.]mpg", k))
        absent = [k for k in files if Path(k).stem not in have]
        require(len(absent) == errors, "recovered population")
        for key in absent:
            v, state, flags = inspect(z.read(key))
            reasons[state] += 1
            reasons["read_ahead"] += flags
            if v is not None:
                kept.append(v)
                codes.append(Path(key).stem)
    pack = dict(names=np.array(codes, dtype="U6"), features=np.array(kept, dtype=np.uint16).reshape(-1, 12, 80),
                **{k: np.array(v) for k, v in reasons.items()})
    tmp = root/f"resolution-{i:02}.tmp.npz"
    np.savez_compressed(tmp, **pack, arrays=identity(pack), archive=refs[name][1], source=digest(__file__))
    tmp.replace(path(root, i))
    data, meta = load(root, i, refs)
    print("resolved", i, meta, flush=True)
    if discard and not meta["unstable"]:
        archive.unlink()


def load(root, i, refs):
    old = strict(root, i, refs)
    data = {k: old[k] for k in ("names", "features")}
    failures = int(old["error"]+old["short"])
    reasons = dict(early=0, short=0, unstable=0, usable=0, read_ahead=0)
    if failures:
        with np.load(path(root, i), allow_pickle=False) as z:
            pack = {k: z[k] for k in (*data, *reasons)}
            require(str(z["source"]) == digest(__file__) and str(z["arrays"]) == identity(pack)
                    and str(z["archive"]) == refs[f"s{i}.zip"][1], "repair content")
        reasons.update({k: int(pack[k]) for k in reasons})
        require(len(pack["names"]) == reasons["usable"], "prefix")
        data = {k: np.concatenate((old[k], pack[k])) for k in data}
    left = reasons["early"]+reasons["short"]+reasons["unstable"]
    require(left+reasons["usable"] == failures and len(np.unique(data["names"])) == len(data["names"]),
            "resolution totals")
    return data, dict(full=len(old["names"]), short=int(old["short"]), errors=int(old["error"]),
            recovered=reasons["usable"], failed=left, absent=1000-len(old["names"])-failures,
            early=reasons["early"], incomplete=reasons["short"], unstable=reasons["unstable"],
            late_status=reasons["read_ahead"], frames=[int(old["length"].min()), int(old["length"].max())])


if __name__ == "__main__":
    work = Path(os.environ["GRID_ROOT"])
    refs = references(work)
    for t in sys.argv[1:]:
        i = int(t)
        require(i in PEOPLE, "speaker list")
        verify_rejects(work, i, refs, os.environ.get("GRID_DISCARD") == "1")
