"""Small tests, including duplicate chunk export. Never writes a full model."""
from pathlib import Path
import json
import tempfile
import numpy as np

from kernels import HERE, load, Portable, tensors, check, sha, SIZES, ordered, fused_entry
from restore import Sink, write_new, header, run


def rejected(fn, classes=(ValueError,)):
    try:
        fn()
    except classes:
        return True
    raise RuntimeError("expected failure")


def test():
    report = {}
    with tempfile.TemporaryDirectory(dir=HERE) as temp:
        root = Path(temp)
        for tier in SIZES:
            folder = root / tier
            folder.mkdir()
            s = Sink(folder)
            weights = load(tier)
            # Real lifted projection and synthetic duplicate in a private short archive.
            _, _, _, pages = next(tensors(weights, Portable()))
            v = np.ascontiguousarray(next(iter(pages)), dtype="<f4").ravel()
            a, b = s.append(v, 0), s.append(v, 0)
            f = folder / a["file"]
            check(f.samefile(folder / b["file"]) and s.unique_bytes == len(v)*4+128, "hard link")
            check(np.array_equal(np.load(f, allow_pickle=False), v), "numpy read")
            check(rejected(lambda: Sink(folder)), "nonempty")
            check(rejected(lambda: write_new(f, b""), (FileExistsError,)), "exclusive")
            check(rejected(lambda: run(tier, compare=root, output=folder)), "mode conflict")
            # Simulate a corrupted reference with an intact expected digest.
            bad = root / ("bad" + tier)
            bad.mkdir()
            raw = bytearray(f.read_bytes())
            raw[-1] ^= 1
            (bad / a["file"]).write_bytes(raw)
            check(rejected(lambda: Sink().append(v, 0, (bad, a))), "corrupt file")
            (bad / "SEEDS.json").write_bytes((HERE / "SEEDS.json").read_bytes())
            buf = bytearray((HERE / (tier + ".b64")).read_bytes())
            buf[0] ^= 1
            (bad / (tier + ".b64")).write_bytes(buf)
            check(rejected(lambda: load(tier, bad)), "corrupt seed")
            report[tier] = dict(first_chunk=a, hardlink=True, corrupt_file_rejected=True,
                                exclusive=True, corrupt_seed_rejected=True, mixed_mode_rejected=True)
    # Artificial exact and near ties, powers of two and signed tiny residuals.
    p = Portable()
    x = np.zeros((17, 32))
    x[:, 0] = 1
    x[:, 1] = 2.**-24
    x[:, 2] = np.arange(-8, 9) * 2.**-53
    y = np.ones((32, 5))
    y[:, 1] = -1
    y[:, 2] *= 2.**-5
    y[0, 3] = 0
    y[1, 4] = -0.5
    actual = p(x, y).astype("<f4")
    expected = np.array([[fused_entry(a, b) for b in y.T] for a in x], dtype="<f4")
    check(actual.tobytes() == expected.tobytes(), "midpoint")
    report["synthetic_midpoints"] = vars(p)
    return report


if __name__ == "__main__":
    print(json.dumps(test(), sort_keys=True, indent=2))
