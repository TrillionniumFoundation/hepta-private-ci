"""Post-hoc strict separation under all endpoint values in the frozen intervals."""
from pathlib import Path
from fractions import Fraction as F
import hashlib
import json
import math
import sys
import zlib

D = Path(__file__).resolve().parent
OLD = D.parent/"joint_renewal_hia"
ORIGINAL = D.parent.parent/"work"/"renewal31"
PARENT = "842a7e9d7f150384586e08054b1c8e06d765ce8f082726cb6ab140ae75a7bbd6"
K = 10**21


def check(v):
    if not v:
        raise ValueError("separation")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def calculation():
    manifest = (ORIGINAL/"RESULTS.json").read_bytes()
    check(sha(manifest)==PARENT)
    reference = {}
    for meta in json.loads(manifest)["cases"]:
        raw = zlib.decompress((ORIGINAL/(meta["key"]+".proof.z")).read_bytes())
        check(sha(raw)==meta["proof"])
        table = json.loads(raw)
        # The published projected intervals are already rounded OUT to 10^-21.
        for row in table["runs"]:
            for z in row["rows"]:
                if z["metric"]:
                    key = meta["key"],row["initial"],z["k"]
                    reference[key] = tuple(F(j,K) for j in z["reference"])
    check(len(reference)==36)
    records = {}
    for path in [D/"SPACE_REPLAY.json",OLD/"REPLAY.json"]:
        content = json.loads(path.read_bytes())
        for panel in content["panels"]:
            by_id = records.setdefault(panel["mode"],{})
            for row in panel["runs"]:
                for z in row["metrics"]:
                    key = panel["key"][-4:],row["initial"],z["k"]
                    a,b = reference[key]
                    actual = F(z["native_count_q96"],1<<96)
                    lower = max(F(),a-actual,actual-b)
                    upper = max(b-actual,actual-a)
                    check(z["native_deviation"]<=math.ceil(upper*K)<=z["native_deviation"]+1)
                    by_id[key] = (lower,upper)
            check(len(by_id)<=36)
    check(all(v.keys()==reference.keys() for v in records.values()))
    result = {}
    for mode,table in records.items():
        if mode=="quadratic":
            continue
        rows = []
        for key in sorted(reference):
            q = records["quadratic"][key][1]
            floor_other = math.floor(K*table[key][0])
            ceil_quad = math.ceil(K*q)
            rows.append([*key,floor_other,ceil_quad,floor_other-ceil_quad])
        result[mode] = dict(strict=sum(z[-1]>0 for z in rows),minimum_gap=min(z[-1] for z in rows),
                            sum_gap=sum(z[-1] for z in rows),rows=rows)
    return result


if __name__=="__main__":
    result = calculation()
    print(json.dumps({mode:[x["strict"],x["minimum_gap"],x["sum_gap"]] for mode,x in result.items()}))
    dest = D/"SEPARATION.json"
    raw = (json.dumps(dict(parent=PARENT,post_hoc=True,scale=K,comparisons=result),
                      indent=1,sort_keys=True)+"\n").encode()
    if dest.exists():
        check(dest.read_bytes()==raw)
    else:
        with dest.open("xb") as fp:
            fp.write(raw)
