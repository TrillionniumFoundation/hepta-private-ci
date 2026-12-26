"""Stable packed records for the continuous relation-gate comparisons."""

import base64
from pathlib import Path
import os, sys
from hashlib import sha256
import json, zlib
import numpy as np
from relation_results import check, read


def encode(a):
    raw = a.tobytes()
    return dict(
        shape=list(a.shape),
        dtype=a.dtype.str,
        sha256=sha256(raw).hexdigest(),
        data=base64.b64encode(zlib.compress(raw, 9)).decode("ascii"),
    )


def decode(d):
    raw = zlib.decompress(base64.b64decode(d["data"], validate=True))
    if sha256(raw).hexdigest() != d["sha256"]:
        raise ValueError("entry")
    return np.frombuffer(raw, dtype=np.dtype(d["dtype"])).reshape(d["shape"])


def pack(src, start, stop):
    spec = read("relation_ids.json")
    order = spec["dev"] + spec["test"]
    clock = []
    rows = []
    for i in range(start, stop):
        with np.load(src / f"row_{i:03d}.npz", allow_pickle=False) as row:
            assert int(row["id"]) == order[i][0]
            r = {
                k: row[k]
                for k in ["rate", "original", "amplitude", "report", "top", "kl", "gap"]
            }
            assert np.all(np.isfinite(r["rate"])) and r["top"].shape == (3, 42, 5, 16)
            rows.append(r)
            clock.append(json.loads(str(row["times"])))
    clocks = {
        t: {k: sum(q[t][k] for q in clock) for k in ("wall", "cpu")} for t in clock[0]
    }
    code = {}
    for k in rows[0]:
        x = np.stack([r[k] for r in rows])
        if k in ("gap", "kl", "top"):
            # Move the 42 models to the end to compress frequently shared endpoints.
            x = x.transpose(0, 1, 4, 3, 2)
        if k == "rate":
            x = x.transpose(0, 3, 2, 1)
        code[k] = encode(x)
        assert np.array_equal(decode(code[k]), x)
    return dict(start=start, stop=stop, clock=clocks, arrays=code)


def write(src, dest):
    header = read(src / "header.json")
    check(header["fixed"]["sources"])
    dest.mkdir(exist_ok=True)
    for start in range(0, 192, 16):
        if not (src / f"row_{start + 15:03d}.npz").exists():
            break
        path = dest / f"gate_{start:03d}.json"
        result = pack(src, start, start + 16)
        payload = json.dumps(result, separators=(",", ":"), allow_nan=False) + "\n"
        if path.exists():
            assert path.read_text() == payload
        else:
            temp = path.with_suffix(".tmp")
            temp.write_text(payload)
            os.replace(temp, path)
        print(path.name, len(payload), flush=True)
    else:
        header["records"] = {
            f.name: sha256(f.read_bytes()).hexdigest()
            for f in sorted(dest.glob("gate_???.json"))
        }
        assert len(header["records"]) == 12
        (dest / "gate_index.json").write_text(
            json.dumps(header, indent=1, allow_nan=False) + "\n"
        )


def read_all(folder):
    header = read(folder / "gate_index.json")
    check(header["fixed"]["sources"])
    blocks = []
    timing = {}
    for start in range(0, 192, 16):
        p = folder / f"gate_{start:03d}.json"
        assert sha256(p.read_bytes()).hexdigest() == header["records"][p.name]
        g = read(p)
        assert (g["start"], g["stop"]) == (start, start + 16)
        blocks.append({k: decode(t) for k, t in g["arrays"].items()})
        for k, s in g["clock"].items():
            r = timing.setdefault(k, {"wall": 0.0, "cpu": 0.0})
            for t in r:
                r[t] += s[t]
    z = {k: np.concatenate([r[k] for r in blocks]) for k in blocks[0]}
    for k in ("gap", "kl", "top"):
        z[k] = z[k].transpose(0, 1, 4, 3, 2)
    z["rate"] = z["rate"].transpose(0, 3, 2, 1)
    assert sha256(z["rate"].tobytes()).hexdigest() == header["fixed"]["rates"]
    return z, header["fixed"], timing


if __name__ == "__main__":
    write(*map(Path, sys.argv[1:]))
