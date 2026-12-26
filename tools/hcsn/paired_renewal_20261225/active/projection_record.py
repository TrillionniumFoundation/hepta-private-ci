"""Pack completed score interventions or matched gate decisions into tamper-evident panels."""

from pathlib import Path
import json, sys
from hashlib import sha256
import numpy as np
from soft_record import encode, decode
from relation_results import check, read

FIELDS = {
    "proj": ["data", "kkt", "orig", "fp32", "active", "n"],
    "matched": ["top", "gap", "kl", "n"],
}
SIZE = {"proj": 32, "matched": 16}


def serial(a):
    return json.dumps(a, separators=(",", ":"), allow_nan=False) + "\n"


def write(mode, src, out):
    out.mkdir(exist_ok=True)
    h = read(src / "header.json")
    check(h["fixed"]["sources"])
    spec = read("relation_ids.json")
    records = spec["dev"] + spec["test"]
    h["records"] = {}
    h["pack"] = sha256(Path("projection_record.py").read_bytes()).hexdigest()
    n = SIZE[mode]
    for i in range(0, 192, n):
        arrays = {k: [] for k in FIELDS[mode]}
        times = {}
        rate = []
        for j in range(i, i + n):
            p = src / f"row_{j:03d}.npz"
            if not p.exists():
                return
            with np.load(p, allow_pickle=False) as a:
                assert int(a["id"]) == records[j][0]
                for k, v in arrays.items():
                    z = a[k]
                    assert np.isfinite(z).all()
                    if mode == "matched" and z.ndim == 3:
                        z = z.transpose(2, 1, 0)
                    v.append(z)
                if mode == "matched":
                    rate.append(str(a["rate"]))
                for key, stat in json.loads(str(a["times"])).items():
                    for f, b in stat.items():
                        t = times.setdefault(key, {})
                        t[f] = t.get(f, 0.0) + b
        compressed = {k: encode(np.stack(v)) for k, v in arrays.items()}
        q = out / f"{mode}_{i:03d}.json"
        s = serial(dict(start=i, stop=i + n, clock=times, rate=rate, arrays=compressed))
        if q.exists():
            assert q.read_text() == s
        else:
            q.write_text(s)
        h["records"][q.name] = sha256(q.read_bytes()).hexdigest()
        print(q.name, len(s), flush=True)
    (out / f"{mode}_index.json").write_text(serial(h))


def packed(mode, out):
    h = read(out / f"{mode}_index.json")
    check(h["fixed"]["sources"])
    assert sha256(Path("projection_record.py").read_bytes()).hexdigest() == h["pack"]
    n = SIZE[mode]
    assert len(h["records"]) == 192 // n
    arrays = {k: [] for k in FIELDS[mode]}
    times = {}
    for i in range(0, 192, n):
        q = out / f"{mode}_{i:03d}.json"
        assert sha256(q.read_bytes()).hexdigest() == h["records"][q.name]
        part = read(q)
        assert (part["start"], part["stop"]) == (i, i + n)
        for key, stat in part["clock"].items():
            for k, x in stat.items():
                t = times.setdefault(key, {})
                t[k] = t.get(k, 0.0) + x
        for k, v in arrays.items():
            arr = decode(part["arrays"][k])
            if mode == "matched" and arr.ndim == 4:
                arr = arr.transpose(0, 3, 2, 1)
            assert np.isfinite(arr).all() and arr.shape[0] == n
            v.append(arr)
    return {k: np.concatenate(v) for k, v in arrays.items()}, h, times


if __name__ == "__main__":
    write(sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]))
