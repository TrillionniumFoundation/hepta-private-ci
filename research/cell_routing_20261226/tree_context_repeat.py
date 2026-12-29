"""Reconcile a repeat against the first dev trial without rewriting either measurement."""
from pathlib import Path
import json
import sys
from suffix_inputs import sha,body,check
from tree_context_uncertainty import PIN


def stable(v):
    for row in v["stages"]:
        for key in ("fit_ns","score_ns"):
            t = row.pop(key)
            check(type(t) is int and t>0,"duration")
    return body(v)


def check_repeat(first,repeat,out):
    root,target = Path(repeat),Path(out)
    raw = Path(first).read_bytes()
    replica = (root/"tree_context.json").read_bytes()
    check(sha(raw)==PIN and body(json.loads(replica))==replica,"manifest")
    check(stable(json.loads(raw))==stable(json.loads(replica)),"repeat")
    files = {}
    for r in json.loads(raw)["stages"]:
        for name,(digest,_) in r["outputs"].items():
            label = f"{r['size']}-{name}.bin"
            b = (root/label).read_bytes()
            check(sha(b)==digest and label not in files,"score")
            files[label] = b
    target.mkdir()
    for label,b in files.items():
        (target/label).write_bytes(b)
    (target/"tree_context.json").write_bytes(raw)
    (target/"replication.json").write_bytes(replica)
    print(PIN,sha(replica),len(files))


if __name__=="__main__":
    check_repeat(*sys.argv[1:])
