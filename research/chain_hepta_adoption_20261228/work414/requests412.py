"""Request consecutive HRS1 frames from a pinned HSD2 index on a single receiver."""
import hashlib
from pathlib import Path
import runpy

P = Path(__file__).resolve().parent
receiver = runpy.run_path(str(P/"stripe412.py"))["Receiver"]
KEY = "bddb70ffdff44a9ffc5355f1b41b71552a98a7f7e1520072c1b4dc8fdd32b785"
COMPACT = "18a641bc311565f34ab53c84da67fc218d3ec67f632cbbc8674f68d5483f6516"
ENDS = [1383, 1772, 2090, 2899]
LIVE = [7, 5, 6, 3]


def ck(condition, name):
    if not condition:
        raise ValueError(name)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def ask(r, i):
    """0-based prefix. Preferred first-group pairs AB, AC, BC for the parallel layout."""
    ck(type(i) is int and 0 <= i < 4, "frame index")
    masks = [0, 0, 0]
    for slot, available, need in r.missing(0, ENDS[i], LIVE[i]):
        preferred = (3, 5, 6)[slot] if i == 0 and r.layout == "parallel" else LIVE[i]
        order = sorted(range(3), key=lambda j: not (preferred & (1 << j)))
        active = [j for j in order if available & (1 << j)]
        ck(len(active) >= need, "not enough live roles")
        for j in active[:need]:
            masks[j] |= 1 << slot
    return {role: r.request(role, m) for role, m in zip("ABC", masks) if m}
