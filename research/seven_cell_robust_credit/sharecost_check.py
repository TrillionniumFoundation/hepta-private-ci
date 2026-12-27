"""Test measured dispatch margins against a conservative u64 HIA predicate."""
from fractions import Fraction as F
from hashlib import sha1
from itertools import product
import json
import os
from pathlib import Path
import random
import sys

from quarter_bare import mapped
from scale_audit import check

HERE = Path(__file__).resolve().parent
ROOT = "research/wsp_continuation_20261226_29b5/shared_root_forward/"
PIN = "b1908d5ccf477917b308c45be540cbd51cd8d898b36c0c4ffb9c246d04da6437"
B,U,BAD = 6*10**12,10**6,2**64-1


def read(path,stem):
    idx = json.loads((HERE/"eleven_index.json").read_bytes())
    check(idx["main"]=="c56c787266bb3f56fc28bab0330014bd4688e9c8")
    name = ROOT+stem+".public.json"
    raw = (path/name).read_bytes()
    h = sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    check(idx["changed"][name]==dict(bytes=len(raw),blob=h))
    return json.loads(raw)


def studies(root):
    full,cost,review,models = [read(root,k) for k in
        ("FULL_RESULT","MEASURED_COSTS","independent_review/REVIEW","SHARED_IDENTITIES")]
    check(full["completed"] and full["all_models_unchanged"] and full["original_methods_unmodified"])
    check(not full["universal_float_equivalence_proved"] and full["new_worlds"]==0)
    c,g,v = full["checks"],full["full_shared_source_counts"],review["comparisons"]
    n,active = v["worlds"],v["parent_SUBMIT"]
    check((n,active)==(32768,23374) and n-active==c["parent_non_SUBMIT_queries"])
    check(len(models)==4 and all(m["representation_identity_checked"] for m in models.values()))
    own = [name for name,m in models.items() if not m["encoder_words_identical"]]
    check(own==["full_mlp_adam"])
    total = n+active*len(models)
    check(n==g["representation_invocations_source_bound"] and n+active==g["encoder_invocations_source_bound"])
    check(total==c["full_output_pairs_exact"]==v["prediction_pairs"]==g["original_4x48_head_invocations_source_bound"])
    check(50*total==c["F64_word_pairs_exact"]==v["F64_word_pairs"]==cost["full_verified_F64_words"])
    check(v["gain_pairs"]+len(models)*v["tail_pairs"]==c["paired_G_tail_equalities"])
    check(len(cost["ABBA"])==len(review["ABBA_cost"])==5)
    workloads = {}
    for a,b in zip(cost["ABBA"],review["ABBA_cost"],strict=True):
        key = a["workload"]
        check(key==b["workload"] and key not in workloads and b["queries_per_mode"]==512)
        values = []
        for lane in ("unshared","shared"):
            x,y = a[lane],b["timings"][lane]
            check(x["queries"]==512)
            cpu,wall,block = [round(x[f]*10**9) for f in ("graph_CPU","graph_wall","block_CPU_including_validation")]
            check([cpu,wall,block]==[y["graph_CPU_ns"],y["graph_wall_ns"],round(y["block_CPU"]*10**9)])
            values.append([cpu,wall,block])
        workloads[key] = list(zip(*values))
    check(set(workloads)==set(models)|{"all_four"})
    return workloads


def evaluate(root,fn):
    count = bad = 0
    def test(x,y,r,h):
        nonlocal count,bad
        count += 1
        got = fn(x,y,r,h)
        if max(x,y,h)>B or r>U:
            check(got==BAD)
            bad += 1
        else:
            check(got==int(F(x-y-h)>F(r,U)*(x+y)))
        return got
    edge = (0,1,U,B-1,B,B+1,BAD)
    for x,y,h in product(edge,repeat=3):
        for e in (0,1,50000,U-1,U,U+1,BAD):
            test(x,y,e,h)
    rng = random.Random(261227)
    for _ in range(20000):
        test(rng.randrange(B+1),rng.randrange(B+1),rng.randrange(U+1),rng.randrange(B+1))
    out = {}
    for key,pairs in studies(root).items():
        radii,charges = [],[]
        for x,y in pairs:
            # Integer strict comparison. Reject ties, including zero overhead.
            limit = ((x-y)*U-1)//(x+y)
            radii.append(limit)
            for r in (max(0,limit),max(0,limit+1),0,50000):
                check(test(x,y,r,0)==int(r<=limit))
            fee = ((x-y)*U-50000*(x+y)-1)//U
            charges.append(fee)
            check(test(x,y,50000,max(0,fee))==int(fee>=0))
            check(not test(x,y,50000,max(0,fee+1)))
        out[key] = dict(saved_ns=[a-b for a,b in pairs],signed_ppm=radii,all_ppm=min(radii),
                        per_call_ns_at_5pct=max(-1,min(charges)//512),pass_no_cost=min(radii)>=0)
    return dict(axes=["graph_cpu","graph_wall","block_cpu"],rows=out,invocations=count,invalid=bad,
                qualification_only=True,production=False,extra_worlds=0)


if __name__=="__main__":
    opened = []
    try:
        f = mapped(Path(sys.argv[1]),PIN,"sharecost",opened)["benefit"]
        print(json.dumps(evaluate(Path(sys.argv[2]),f),sort_keys=True,indent=2))
    finally:
        while opened:
            os.close(opened.pop())
