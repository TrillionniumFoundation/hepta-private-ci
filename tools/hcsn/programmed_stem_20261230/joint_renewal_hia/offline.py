"""Consistency check of the seal and the three recorded consumers, no private tapes needed."""
from pathlib import Path
import hashlib
import json
from fractions import Fraction as F
import math


D = Path(__file__).resolve().parent
Q,K = 1<<48,10**21


def must(v):
    if not v:
        raise ValueError("receipt")


def report():
    controls,run,times = [json.loads((D/(name+".json")).read_bytes()) for name in ("CONTROLS","REPLAY","TIMES")]
    must(run["build"]==times["build"]==controls["build"])
    must(hashlib.sha256((D/"age_transfer.hia").read_bytes()).hexdigest()==run["build"]["source"])
    tests = controls["tests"]
    must(tests["basis"]==1062 and len(set(tests["rejected"]))==38)
    must(len(tests["specials"])==2 and all(a["tie_first"] and a["carry"] for a in tests["specials"]))
    must(run["integer_scale"]==Q and run["display_scale"]==K)
    must(len(times["records"])==12 and times["start"]["threads"]==times["end"]["threads"]==1)
    result = {}
    for mode in ("original","half","moment"):
        panels = [p for p in run["panels"] if p["mode"]==mode]
        must(len(panels)==6 and len({p["field"] for p in panels})==6)
        steps = words = 0
        failed = []
        for p in panels:
            m,L = p["m"],p["L"]
            must(m==9*L+5 and L in (4,8) and len(p["runs"])==2)
            for r in p["runs"]:
                must(r["steps"]==6*L and r["words"]==6*L*(4*m+5))
                must([z["k"] for z in r["metrics"]]==[L,3*L,6*L])
                steps += r["steps"]
                words += r["words"]
                maximum = r["maximum"]
                must(maximum["tv"]<=maximum["accumulated_tv_bound"])
                must(maximum["reward_error"]<=maximum["reward_bound"])
                must(maximum["field_bits"]<=97 and maximum["spare"]<m)
                for z in r["metrics"]:
                    cut = K//(50 if L==4 else 100)
                    k = z["k"]
                    must(0<=z["native_count_q96"]<=k*Q**2)
                    must(z["tv"]<=z["accumulated_tv_bound"]<=math.ceil(F(K*m*k,4*Q)))
                    must(z["reward_error"]<=z["reward_bound"]<=math.ceil(F(K*m*k*(k-1),8*Q)))
                    must(max(map(abs,z["actual_minus_stored"]))==z["reward_error"])
                    must(z["native_deviation"]<=z["native_bound"])
                    diff = z["stored_bound"]+z["reward_bound"]-z["native_bound"]
                    must(diff in (0,1))
                    must((z["native_bound"]<=cut)==z["native_bound_within_cap"]==z["original_inside"])
                    if not z["native_bound_within_cap"]:
                        failed.append((p["key"],r["initial"],k))
        must(steps==432 and words==114480)
        must(failed==([("m0_8",0,48)] if mode=="original" else []))
        result[mode] = dict(steps=steps,words=words,failed=failed)
    return result


if __name__=="__main__":
    print(json.dumps(report(),sort_keys=True))
