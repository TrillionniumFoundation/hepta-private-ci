"""Use only generated consistency counts and live readbacks for proposal."""
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sv_hia import _load
from nh_hia import _propose, apply, initial, need

HIST = "bd9ca5f389b8b7a7e55dda0cade448e9485da047e6615b8cb2098c66936fecd4"
FIT = "19d01bb05948ed980917978ee8eec10efa714ece86320dc61fa5f1b5b6369459"


def propose(stage, weights):
    counts = _load("nx_counts.json", HIST)
    return _propose(stage, weights, counts["feedback"], counts["size"])


def verify(weights=None, parent=None, first=None):
    base = initial() if parent is None else parent
    a = propose(0, base)
    mid = apply(base, a) if first is None else first
    need(mid == apply(base, a), "intermediate readback")
    b = propose(1, mid)
    final = apply(mid, b) if weights is None else weights
    need(final == apply(mid, b), "final readback")
    fit = _load("nx_fit.json", FIT)["f"]
    need(fit["banks"][:3] == [base, mid, final], "new fit")
    need(fit["ids"][1:3] == [a["selected"], b["selected"]], "decisions")
    return dict(actions=[a, b], readbacks=[w is not None for w in (parent, first, weights)])


if __name__ == "__main__":
    print(json.dumps(verify(), sort_keys=True))
