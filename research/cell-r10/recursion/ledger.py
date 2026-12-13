"""Build or verify a compact six-action history from R9 aggregate counts."""
from collections import defaultdict
from pathlib import Path
import csv
import gzip
import hashlib
import io
import sys

HOME = Path(__file__).resolve().parent
ACTIONS = (71, 70, 50, 49, 53, 69)
COLUMNS = ["panel", "cluster", "project", "rep", "n_fit", "n_gate", "n_audit", "seed"]
COLUMNS += [p+str(j) for p in ("g", "a") for j in ACTIONS]
HEADER = "panel cluster project path sha256 target kind rows unique features".split()


def sha(buf):
    return hashlib.sha256(buf).hexdigest()


def save(path, fields, rows):
    fh = io.StringIO()
    w = csv.writer(fh, lineterminator="\n")
    w.writerow(fields)
    w.writerows(rows)
    raw = fh.getvalue().encode()
    path.write_bytes(gzip.compress(raw, mtime=0) if path.suffix == ".gz" else raw)


def read(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", newline="") as f:
        return list(csv.DictReader(f))


def check(index, scores):
    assert len(index) == len({v["sha256"] for v in index}) == len({v["project"] for v in index})
    assert len(scores) == 4 * len(index)
    for i, entry in enumerate(index):
        for rep in range(4):
            x = scores[4*i + rep]
            assert (x["panel"], x["project"], int(x["rep"]), x["cluster"]) == (
                entry["panel"], entry["project"], rep, entry["cluster"])
            f, g, h = [int(x["n_" + name]) for name in ("fit", "gate", "audit")]
            assert f + g + h == min(960, int(entry["unique"]))
            assert f == (f+g+h)//2 and g == (g+h)//2
            for j in ACTIONS:
                assert 0 <= int(x[f"g{j}"]) <= g and 0 <= int(x[f"a{j}"]) <= h


def history(r9):
    data, idx = [], []
    raw = []
    for family in ("prior", "learn", "dev", "open", "sealed", "fresh", "v5", "v6", "v7", "readout"):
        src = r9/"inherit"
        if family.startswith("v"):
            src = src/family
        elif family == "readout":
            src = r9/family
        pre = family + "-" if src == r9/"inherit" else ""
        records = defaultdict(dict)
        for r in read(src/(pre+"scores.csv.gz")):
            key = r["project"], int(r["fold"])
            j = int(r["action"])
            assert j not in records[key]
            records[key][j] = r
        for m in read(src/(pre+"index.csv")):
            name = m["project"]
            cluster = name.split("/")[0]
            for t in range(4):
                d = records[name, t]
                if family in ("prior", "learn"):
                    raw.append([int(d[j]["audit"])/int(d[j]["n_audit"]) for j in range(48, 72)])
                t0 = [d[j] for j in ACTIONS]
                values = [[int(r[f]) for f in ("n_fit", "n_gate", "n_audit", "seed")] for r in t0]
                assert all(s == values[0] for s in values)
                data.append([family, cluster, name, t, *values[0],
                             *(int(r[k]) for k in ("gate", "audit") for r in t0)])
            idx.append([family, cluster, name, m.get("path", m.get("file")), m["sha256"],
                        m["target"], m.get("type", "R9"), m.get("raw", m.get("rows")), m["unique"], m["features"]])
    # Derive the R9 top-six selection only from prior + learn.
    order = sorted(range(24), key=lambda j: -sum(v[j] for v in raw))
    assert len(raw) == 80 and tuple(48+j for j in order[:6]) == ACTIONS
    assert len(idx) == 209
    save(HOME/"history.csv.gz", COLUMNS, data)
    save(HOME/"history-index.csv", HEADER, idx)
    check(read(HOME/"history-index.csv"), read(HOME/"history.csv.gz"))


if __name__ == "__main__":
    history(Path(sys.argv[1]))
