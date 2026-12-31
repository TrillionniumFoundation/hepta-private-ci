"""Replay only the three independently generated evidence tapes."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from reset_scope import build,decide,contract,tape,save,SERIES_REVIEW,check
from reset_gate import forward
from reset_check import compare_all


def verify_one(fn,receipt,name,freeze):
    sha,(lm,m,h) = tape(name,freeze)
    base = decide(fn,lm,m,h,contract)
    run,seal = forward(lm,m,h,base)
    lock = dict(seal=seal,series=SERIES_REVIEW,freeze=freeze,tape=sha,build=receipt)
    save(name+"_LOCK.json",lock)
    report = compare_all(lm,m,h,base,run,seal)
    save(name+"_REVIEW.json",report)
    print(name,report["passed"],report["original"]["units"]["nonzero"],
          report["flags"]["selected_uncertain"]["count"],flush=True)
    return report["passed"]


if __name__=="__main__":
    with build() as (fn,receipt):
        results = [verify_one(fn,receipt,name,sys.argv[1]) for name in "ABD"]
    check(all(results),"arithmetic check failed")
