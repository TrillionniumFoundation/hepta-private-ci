"""One bit per scheduled item, serialized as positions in the complete issue roster."""
from hashlib import sha256
from pathlib import Path
import json,sys
from lineage_source import check,wire,digest
from reg84_calendar import make,read
from reg84_fetch import inventory,verify


def unique(pairs):
    check(len(pairs)==len(dict(pairs)))
    return dict(pairs)


def parse(raw,frame,keep):
    obj=json.loads(raw,object_pairs_hook=unique)
    keys=[k for k in ("resolved","resolved_ids") if k in obj]
    if not keys or not all(isinstance(obj[k],list) for k in keys):
        return dict(status="no_list")
    ids=obj[keys[0]]
    check(all(isinstance(x,str) for x in ids))
    ok=set(ids)
    issues=[]
    if len(ids)!=len(ok):
        issues.append("repeat")
    if not ok<=set(frame):
        issues.append("unknown")
    for k in keys[1:]:
        if ok!=set(obj[k]) or len(obj[k])!=len(ok):
            issues.append("lists_disagree")
    for k in ("no_generation","no_logs","no_apply","install_fail","reset_failed","test_errored","test_timeout"):
        if ok.intersection(obj.get(k,[])):
            issues.append(k+"_overlap")
    if issues:
        return dict(status="conflict",issues=issues)
    return dict(status="complete",positive=sorted(i for i in keep if frame[i] in ok))


def run(folder):
    calendar=make()
    check(calendar==read("84_calendar"))
    keep={i for batch in calendar["stages"] for item in batch for i in item}
    frame=read("84_frame")
    rows=[]
    hashes=[]
    for j,(_,h,n) in enumerate(inventory()):
        raw=(folder/h).read_bytes()
        hashes.append(verify(raw,h,n))
        rows.append(dict(index=j,**parse(raw,frame,keep)))
    check(digest(hashes)==read("84_fetch")["source"])
    return dict(schedule=digest(calendar),records=rows)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]))))
