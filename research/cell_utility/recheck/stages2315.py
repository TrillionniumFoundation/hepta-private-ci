"""Verify pinned diagnostic inputs without running any producer or candidate."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess as sp
import sys
from .verify import require

ROOT = "research/ndu_completion_20261219/english384_reference_training_20261222/conditioned_exposed_diagnostic_v1"
SNAPSHOTS = {
    "20":"e3c4ad29545ca665957047fdfeaf7cdc4ca699ed",
    "32":"ad4a719c593bf1853c9e65ded82a013175e76ae6",
    "37":"eebd468b838ed4548952fc32c4caeae9eb8fd3fe",
}


def scan(repo):
    def run(*args):
        return sp.check_output(["git","--no-lazy-fetch","-C",repo,*args])
    def tree(ref):
        rows = run("ls-tree","-r","-z",ref+":"+ROOT).split(b"\0")
        require(rows.pop()==b"","tree")
        v = {}
        for row in rows:
            head,name = row.split(b"\t",1)
            mode,kind,oid = head.split()
            require(kind==b"blob" and mode in (b"100644",b"100755"),"unexpected entry")
            v[name.decode()] = oid.decode()
        return v

    tables = {k:tree(r) for k,r in SNAPSHOTS.items()}
    identity = {v["MANIFEST.json"] for v in tables.values()}
    require(len(identity)==1,"manifest drift")
    oid, = identity
    manifest = json.loads(run("cat-file","blob",oid))
    target = {r["name"]:r for r in manifest["files"]}
    require(len(target)==len(manifest["files"])==manifest["count"]==43,"manifest")
    result = {}
    for k,m in tables.items():
        missing = sum(name not in m for name in target)
        partial = [name for name,r in target.items() if name in m and m[name]!=r["blob_sha"]]
        size = 0
        parsed = 0
        for name,item in target.items():
            if name not in m or name in partial:
                continue
            v = run("cat-file","blob",m[name])
            require(len(v)==item["bytes"] and sha256(v).hexdigest()==item["sha256"],"content")
            size += len(v)
            if name.endswith(".json"):
                json.loads(v)
                parsed += 1
        result[k] = dict(commit=SNAPSHOTS[k],missing=missing,partial=partial,
                         matched=len(target)-missing-len(partial),other=len(m.keys()-target.keys()),
                         bytes_matched=size,json_matched=parsed)
    require(result["37"]["matched"]==43 and result["37"]["bytes_matched"]==manifest["total_bytes"],"incomplete")
    name = "SAVED_INPUTS.json"
    part = run("cat-file","blob",tables["20"][name])
    full = run("cat-file","blob",target[name]["blob_sha"])
    require(part!=full and full.startswith(part),"not prefix")
    try:
        json.loads(part)
    except json.JSONDecodeError as e:
        require(e.pos==len(part),"not end")
    else:
        raise ValueError("unexpected complete prefix")
    return dict(manifest=oid,stages=result,saved_bytes=[len(part),len(full)],
                candidate_executed=False,authority=False)


if __name__=="__main__":
    print(json.dumps(scan(Path(sys.argv[1])),indent=2,sort_keys=True))
