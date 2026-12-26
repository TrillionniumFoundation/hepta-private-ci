"""Read the pinned later main and run three small reviewed rational reference checks."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from dec26_audit import AFTER,AREA,AT_HEADS,HERE,digest,inspect,require,tree

END = "f36123c1ea558187fd893dab88b332d9dec0e718"
PROGRAMS = [
    (AT_HEADS,"verify_safe_improvement.py","4b3873513d13847fa805c57f2773b81ffde0ebf4d52e165a6935ceb1b3c4e06b","EXACT_QUALIFICATION.json"),
    (AFTER,"verify_hinge_dual.py","94a54808d6969ad5ac5ecffa1322bb3690dccd516ba5b5d667d5c885e6067cb7","HINGE_DUAL_QUALIFICATION.json"),
    (END,"qualify_recursive_ndu_safe.py","7233dac2fe4906c30c9bead8d60845a1911d4da3e2f7cadc2704d824ef8d936e","RECURSIVE_NDU_QUALIFICATION.json"),
]
OMIT = ("python","cpu_seconds","wall_seconds","max_rss_kib")


def git(repo,*args):
    return subprocess.check_output(["git","-C",repo,"--no-lazy-fetch",*args])


def evidence(repo,rev,program,expected,result):
    root = rev+":"+AREA+"root_theory/"
    source = git(repo,"cat-file","blob",root+program)
    require(sha256(source).hexdigest()==expected)
    reference = git(repo,"cat-file","blob",root+result)
    with TemporaryDirectory() as folder:
        dst = Path(folder)
        (dst/program).write_bytes(source)
        if rev==END:
            proto = "RECURSIVE_NDU_PROTOCOL.json"
            content = git(repo,"cat-file","blob",root+proto)
            meta = json.loads(content)
            require(meta["source_sha256"]==expected)
            for row in meta["source_bindings"]:
                require(row["commit"]==AT_HEADS and
                        git(repo,"rev-parse",AT_HEADS+":"+row["path"]).decode().strip()==row["git_blob"])
            (dst/proto).write_bytes(content)
        actual = subprocess.check_output([sys.executable,"-B","-I","-S",program],cwd=dst,timeout=25)
        if rev==END:
            require(json.loads(actual)==json.loads((dst/result).read_bytes()))
    if rev==AT_HEADS:
        require(actual==reference)
    old,new = json.loads(reference),json.loads(actual)
    skip = [] if rev==AT_HEADS else list(OMIT)
    for key in skip:
        del old[key],new[key]
    require(old==new)
    reduced = json.dumps(new,sort_keys=True,separators=(",",":")).encode()
    record = dict(rev=rev,source=expected,output=sha256(reference).hexdigest(),
                  omit=skip,matching=sha256(reduced).hexdigest())
    if rev==END:
        record["policies"] = new["finite_policy_comparisons"]
        record["grid"] = new["q32_reference"]
        record["euler"] = sum(r["ordered_binary_value_pairs"] for r in
                               new["finite_euler"]["two_driver_nonstandard_scale_cases"])
    return record


def run(repo):
    last = json.loads((HERE/"dec26_main.json").read_bytes())["reports"][-1]
    require(git(repo,"rev-parse",END+"~3").decode().strip()==last["main"]==AFTER)
    old,p = tree(repo,AFTER)
    new,h = tree(repo,END)
    require(p==last["manifest"] and old.items()<=new.items() and len(new)==len(old)+63)
    members = {k.decode():[v[1].decode()] for k,v in new.items()}
    added = {k:v for k,v in members.items() if k.encode() not in old}
    require(all(k.startswith(AREA) for k in added))
    summary = inspect(repo,members,True)
    delta = inspect(repo,added)
    require(summary["path_bytes"]==last["all_main"]["path_bytes"]+delta["path_bytes"])
    return dict(source=digest(Path(__file__)),main=END,previous=AFTER,all_main=summary,added=delta,
                manifest=h,rust=sum(k.endswith(".rs") for k in members),
                hia=sum(k.endswith((".hia",".hepta")) for k in members),
                references={p[1]:evidence(repo,*p) for p in PROGRAMS})


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),indent=2,sort_keys=True))
