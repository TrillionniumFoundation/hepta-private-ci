"""Build a portable, full-precision fixture of the six synthetic blind cases."""
import json
from pathlib import Path

from reproduce import BITS, LABELS, adam, forward, grouped, init, np

ROOT = Path(__file__).resolve().parent
FIXTURE = ROOT / "clean_bases.json"


def train_bases():
    x, y, _ = grouped()
    cases = []
    for first in (601, 701):
        accepted = 0
        for seed in range(first, first + 50):
            clean = adam(init(seed), x, y, 1 / 17)
            if not np.all(forward(clean, BITS)[-1].argmax(axis=1) == LABELS):
                continue
            ids = np.random.default_rng(seed + 4000).choice(len(BITS), 64, replace=False)
            u, v, w = clean
            assert np.all(u[:, :-1] == u[:, :1])
            cases.append(dict(seed=seed, inputs=ids.tolist(), first=u[:, [0, -1]].tolist(),
                              middle=v.tolist(), head=w.tolist()))
            accepted += 1
            if accepted == 3:
                break
    assert len(cases) == 6
    return cases


def bases(group):
    data = json.loads(FIXTURE.read_text())
    assert group in (0, 1) and len(data) == 6
    for entry in data[group * 3:group * 3 + 3]:
        u = np.asarray(entry["first"])
        full = np.column_stack((np.repeat(u[:, :1], 16, axis=1), u[:, 1]))
        clean = full, np.asarray(entry["middle"]), np.asarray(entry["head"])
        ids = np.asarray(entry["inputs"], dtype=int)
        assert np.unique(ids).size == ids.size == 64
        assert np.all(forward(clean, BITS)[-1].argmax(axis=1) == LABELS)
        yield clean, ids


if __name__ == "__main__":
    raw = json.dumps(train_bases(), separators=(",", ":")) + "\n"
    if FIXTURE.exists():
        if raw != FIXTURE.read_text():
            raise RuntimeError("Training trajectory differs. Retained the recorded original fixture.")
        print("Training reproduced all six archived synthetic models.")
    else:
        FIXTURE.write_text(raw)
