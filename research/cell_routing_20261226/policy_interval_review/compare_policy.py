"""Preserve bitwise comparisons separately from elapsed-time comparisons."""
from hashlib import sha256
import json
from pathlib import Path
import sys


def check(x):
    if not x:
        raise ValueError("policy replay mismatch")


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def summary(path):
    rows=[r.split("\t") for r in (path/"RUST_OUTPUT.tsv").read_text().splitlines()]
    records=json.loads((path/"DECISIONS.json").read_bytes())
    seal=json.loads((path/"SEAL.json").read_bytes())
    check(len(rows)==len(records)==54)
    times=[]
    for v,r in zip(rows,records,strict=True):
        duration=int(v.pop(5))
        check(duration>0 and duration==r.pop("elapsed_ns"))
        times.append(duration)
    report=json.loads((path/"QUALIFICATION.json").read_bytes())
    check(report["passed"] is True and report["source_and_inputs_unchanged"] is True)
    elapsed=report.pop("elapsed_seconds")
    names=["QUALIFICATION.json","DECISIONS.json","RUST_OUTPUT.tsv","PROBE_INPUT.tsv",
           "BACKUP_REFERENCES.partial.jsonl","COMPARISONS.partial.jsonl"]
    hashes={k:digest(path/k) for k in names}
    for key,name in [("decisions","DECISIONS.json"),("probe_output","RUST_OUTPUT.tsv"),("probe_input","PROBE_INPUT.tsv")]:
        check(seal[key]["sha256"]==hashes[name])
    return dict(times=times,elapsed=elapsed,sha256=hashes),[rows,records,report]


def compare(original,replay):
    a,x=summary(original)
    b,y=summary(replay)
    check(a["sha256"]["QUALIFICATION.json"]=="152297408992587ec81dde6fca68d4085425575057911b052e311c07bdd60057")
    check(a["sha256"]["DECISIONS.json"]=="fe12ceb6dfbec486d925e155593ba3593121078995f7cd15eb633c46f9acf17d")
    check(a["sha256"]["RUST_OUTPUT.tsv"]=="bbd846ed29de3374f1ec35d7fd15b944350b6c38db8a4bb04460cf72a999f454")
    check(x==y)
    identical={k:(h==b["sha256"][k]) for k,h in a["sha256"].items()}
    check(all(identical[k] for k in ("PROBE_INPUT.tsv","BACKUP_REFERENCES.partial.jsonl","COMPARISONS.partial.jsonl")))
    canonical=sha256(json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
    return dict(saved=a,repeat=b,same_bytes=identical,without_timing=canonical,
                verdict={k:v for k,v in y[2].items() if k!="comparisons"})


if __name__=="__main__":
    print(json.dumps(compare(*map(Path,sys.argv[1:])),allow_nan=False,sort_keys=True,separators=(",",":")))
