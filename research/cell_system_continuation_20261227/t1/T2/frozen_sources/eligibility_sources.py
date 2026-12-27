"""Frozen public time-series inputs from the Rdatasets mirror."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys

from swap import clip, Q

REV = "1dcc2bf5f955cc1224a3e1307256e1fe86b68dae"
NAMES = ("LakeHuron", "lynx", "Nile", "UKgas", "USAccDeaths", "WWWusage",
         "austres", "discoveries", "lh", "CO2")


def read(root, name):
    from fractions import Fraction
    raw = (root/(name+".csv")).read_bytes()
    rows = list(csv.reader(raw.decode().splitlines()))
    if rows[0] != ["rownames", "time", "value"]:
        raise ValueError(name)
    values = [Fraction(row[-1]) for row in rows[1:]]
    a, b = 2*len(values)//5, 7*len(values)//10
    lo, hi = min(values[:a]), max(values[:a])
    scaled = [((z-lo)*2*Q+(hi-lo))//(2*(hi-lo)) for z in values]
    info = dict(sha256=sha256(raw).hexdigest(), n=len(values), a=a, b=b,
                units_per_q24_unit=str(hi-lo), clipped=sum(clip(v) != v for v in scaled))
    return list(map(clip, scaled)), info


def generate(root, path):
    seqs = {}
    source = Path(__file__).with_name("eligibility_cuda.py").read_text()
    rows = {}
    for name in NAMES:
        data, info = read(root, name)
        rows[name] = info
        seqs[name] = data[:info["a"]]
    raw = ("TRAIN = "+json.dumps(seqs, sort_keys=True, separators=(",", ":"))+"\n"+source).encode()
    with path.open("xb") as out:
        out.write(raw)
    print(json.dumps(dict(files=rows, revision=REV, cuda_source_sha256=sha256(raw).hexdigest(),
                          upper_case_filename="CO2.csv equals timeSeriesDataSets/co2_ts.csv byte-for-byte"),
                     sort_keys=True, indent=2))


if __name__ == "__main__":
    generate(*map(Path, sys.argv[1:]))
