"""Offline equality checks for the isolated Rust projection and frozen HIA evidence."""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
INPUT = "dadbf9f43f0a20f8ed9b17ca31badd26cb8aa8e0e145e44692c86c7ea9a7c8fb"
LOCK = "34ab09926ec9727da0d5f93da3ede6e151abe9168c48497d140c34ef4515330d"
CRATES = ["codex-hepta-infer-core","codex-hepta-neuron","codex-hepta-types"]


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


def verify(row,expected):
    require(row["outer_code"]==0 and row["complete"] is True,"launcher")
    return verify_worker(row["worker"],expected)


def verify_worker(w,expected):
    require(w["input"]==INPUT and w["files"]==180 and w["lock"]==LOCK,"inputs")
    require(w["different"]==[] and w["pinned"] is True and w["third_party"]==24 and
            w["packages"]==CRATES and not w["example_codes"],"closure")
    for key in ("compiler","target","metadata","format","replay","example_lint"):
        require(w[key]["code"]==0 and w[key]["ns"]>0,key)
    require(json.dumps(w["result"],sort_keys=True)==json.dumps(expected,sort_keys=True),"numerics")
    return w["replay"]["ns"]


def audit(rows,truth,base):
    ref=truth["expected"]
    sha=lambda data:sha256(data).hexdigest()
    require(sha(base)==truth["native"],"native")
    native=json.loads(base)
    require(truth["order"]==sorted(native["manifest"]) and
            len(truth["order"])==60 and len(truth["panels"])==20,"cases")
    require(ref["calls"]==ref["rows"]==native["summary"]["rows"]==430080 and
            ref["evaluations"]==2*ref["rows"] and ref["new_rows"]==native["summary"]["new"],"work")
    require(ref["duplicate_checks"]==20 and ref["case_merges"]==240 and
            0<ref["peak"]<=ref["cube"]<=8*(1<<24) and ref["heads_outside_cube"]==0,"range")
    require(0<truth["min_rounding_gap_q24"]<=0.5 and
            ref["train_rows"]==sum(v[2] for v in truth["panels"]) and
            ref["test_rows"]==sum(v[3] for v in truth["panels"]) and
            truth["bytes"]==4+20*9+7*ref["train_rows"]+3*ref["test_rows"]+360,"format")
    require([r["role"] for r in rows]==[0,1,3],"roles")
    durations=[verify(row,ref) for row in rows]
    return dict(roles=[r["role"] for r in rows],replay_including_build_ns=durations,
                checks_per_run=ref,non_production=True)


if __name__=="__main__":
    records,truth,base=map(Path,sys.argv[1:])
    print(json.dumps(audit(json.loads(records.read_bytes()),json.loads(truth.read_bytes()),
                           base.read_bytes()),indent=2,sort_keys=True))
