"""Reconstruct the integer evidence from the original compressed float arrays.
Use only the standard library and the already frozen shape and file hash.
"""
import ast
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
import zipfile

HERE = Path(__file__).resolve().parent
UNIT = [1,2,3,12,24,255,65535,4294967295]


def ensure(condition):
    if not condition:
        raise ValueError("carry screen mismatch")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fingerprint(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True,separators=(",",":")).encode()).hexdigest()


def grid(z, name):
    data = z.read(name+".npy")
    ensure(data[:8] == b"\x93NUMPY\x01\x00")
    offset = 10+int.from_bytes(data[8:10],"little")
    info = ast.literal_eval(data[10:offset].decode("ascii"))
    ensure(info == {"descr":"<f8","shape":(736,5,4),"fortran_order":False})
    for i,values in enumerate(struct.iter_unpack("<20d",data[offset:])):
        k = UNIT[i%8]
        ensure(all(math.isfinite(x) and 0 <= x <= 1 for x in values))
        nums = [round(k*x) for x in values]
        ensure(all(a/k == b for a,b in zip(nums,values,strict=True)))
        yield [nums[j:j+4] for j in range(0,20,4)]


def event(total, parts):
    value = total
    for p in parts:
        value -= p
        ensure(value >= 0)
    return [total, *parts, value]


def sign(items):
    return dict(larger=sum(a>0 for a in items), smaller=sum(a<0 for a in items),
                equal=items.count(0),min=min(items),max=max(items))


def replay(source):
    stored = json.loads((HERE/"carry_screen.json").read_bytes())
    archive = json.loads((HERE/"carry_archive.json").read_bytes())
    first_run = json.loads((HERE/"carry_results.json").read_bytes())
    ensure(stored["plan"] == archive["plan"] == "ae49418227129bce358f5086a5481a498543a76b")
    ensure(stored["images"] == [first_run["compiled"]["images"][0], first_run["retained"]["image"]])
    ensure(stored["full_comparison"] == digest(HERE/"carry_archive.json"))
    ensure(stored["archive"] == digest(source) ==
           "0293b29d6c18af2d3768cb755eccd7c08dd899606e759a0f3b2b7f5d161ba485")
    for n in ("carry_book.py","carry_plans.py","carry_screen.py","carry_host.py"):
        ensure(digest(HERE/n) == stored["scripts"][n])
    ensure(not stored["settlement"] and not stored["trajectories"])
    full, saved, rows, overlap = [], [], [], []
    equal = match_debits = matched_parent = 0
    with zipfile.ZipFile(source) as z:
        for i,(down,prior) in enumerate(zip(grid(z,"floor"),grid(z,"baseline"),strict=True)):
            ix,j = divmod(i,8)
            k = UNIT[j]
            t = (ix+j)%4
            rows.append(dict(policy=ix,level=j,units=k,floor=down,baseline=prior))
            for name,counts in (("floor",down),("baseline",prior)):
                first = event(k,counts[0])
                chain = [first]+[event(first[-1],v) for v in counts[1:]]
                ref = ".".join(map(str,(ix,j,name)))
                full.append([ref,chain])
                saved.append([ref,first,t,chain[1+t]])
                if name == "floor" and ix in [0,4,32,55,59] and k in (1,12,24,4294967295):
                    overlap.append(dict(policy=ix,units=k,events=chain))
            equal += down == prior
            matched_parent += down[0] == prior[0]
            match_debits += down[0] == prior[0] and down[1+t] == prior[1+t]
    ensure(overlap == first_run["records"] and len(overlap) == 20)
    ensure(len(rows) == archive["plans"] == 736 and fingerprint(rows) == archive["rows"])
    expected = stored["per_image"]
    ensure(fingerprint(full) == expected["full"] and fingerprint(saved) == expected["selected"])
    ensure(expected["choices"] == [[r[2] for r in saved].count(j) for j in range(4)] == [368]*4)
    ensure(expected["first"] == {"count":1472, "first":fingerprint([r[1] for r in saved])})
    ensure(expected["contingencies"] == 5888 and expected["post_restart_rows"] == 1472)
    ensure(expected["selected_returns"] == sign([r[3][-1] for r in saved]))
    ensure(expected["first_minus_original"] == sign([r[1][-1]-r[1][0] for r in saved]))
    gap = [[a[-1]-b[-1] for a,b in zip(x[1],y[1],strict=True)]
           for x,y in zip(full[::2], full[1::2],strict=True)]
    ensure(expected["floor_minus_baseline_first"] == sign([v[0] for v in gap]))
    ensure(expected["floor_minus_baseline_late"] == sign([n for v in gap for n in v[1:]]))
    ensure(expected["race"] == dict(races=32,single_winner=32,precommit_exit_recovered=1,controls=7))
    return {"result":digest(HERE/"carry_screen.json"),"rows":fingerprint(rows),
            "same_integer_plan":equal,"same_early_debit":matched_parent,
            "same_selected_debits":match_debits,"original_events":5*len(overlap),
            "full_calls_per_image":len(full)*5,"selected_calls_per_image":2*len(saved),
            "observed_late_divergences":sum(n != 0 for v in gap for n in v[1:]),
            "dynamic_rerun":False,"market":False}


if __name__ == "__main__":
    print(json.dumps(replay(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
