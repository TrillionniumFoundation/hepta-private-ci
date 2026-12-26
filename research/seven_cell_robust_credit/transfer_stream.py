"""A pre-disclosure barrier with distinct control and differentiation records."""
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys

from sense_prepare import HERE,check,digest,pin
from station_data import START
from traffic_policy import OFFER,WIRE
from traffic_stream import TREES,sources
from transfer_policy import DETAIL,MODES,PLAN

NEW = {"realAWSCloudwatch":("81aa28b45b05a0161f6fe85bb19ecc580cb0a6ce",17),
       "realTweets":("a47ffa3f6185d5811661a5aee1a6c2f34c5c3d71",10)}
DEV = ("realTraffic","realAdExchange")


def members(mode,repo):
    # Reuse the same Git blob checks, decimal conversion and timestamp audit.
    check(mode in (*NEW,*DEV,"warm"),"source")
    if mode in NEW:
        check(TREES.setdefault(mode,NEW[mode])==NEW[mode],"pinned tree")
    yield from sources(mode,repo)


def supervise(x,file,paths):
    source = b"".join(OFFER.pack(v) for v in x)
    extra = file.with_suffix(".choices")
    cmd = [sys.executable,"-B","-E","-s",HERE/"transfer_policy.py",*paths,str(len(x))]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as child:
        try:
            child.stdin.write(source[:OFFER.size*START])
            child.stdin.flush()
            with file.open("xb",buffering=0) as g,extra.open("xb",buffering=0) as h:
                for t in range(START,len(x)-1):
                    action = child.stdout.read(WIRE.size+DETAIL.size)
                    check(len(action)==WIRE.size+DETAIL.size,"all orders before disclosure")
                    check(g.write(action[:WIRE.size])==WIRE.size and
                          h.write(action[WIRE.size:])==DETAIL.size,"two records")
                    child.stdin.write(OFFER.pack(x[t]))
                    child.stdin.flush()
            child.stdin.write(OFFER.pack(x[-1]))
            child.stdin.close()
            result = json.loads(child.stdout.read())
            check(child.wait()==0,"child")
        except BaseException:
            if child.poll() is None:
                child.kill()
            raise
    check(pin(source)==result["source"] and result["issued"]==digest(file)
          and result["detail"]==digest(extra),"transcript")
    return result


def code():
    names = ("transfer_stream.py","transfer_policy.py","transfer_judge.py","transfer_tree.py",
             "traffic_stream.py","traffic_policy.py","traffic_judge.py","station_data.py",
             "station_controller.py","station_validate.py","station_online.py","station_kernel.json",
             "evidence_kernel.json","station_validate.json","station_fit.py","year_data.py","year_kernel.json",
             "branch_menu.py","branch_parent.py","branching.py","branch_kernel.json","pending.py",
             "pending_kernel.json","overlap.py","overlap_kernel.json","year_clock.py","station_replay.py")
    return {k:digest(HERE/k) for k in names}


def run(mode,repo,out,paths):
    check(digest(HERE/"BRANCH_TRANSFER_PLAN.md")==PLAN,"plan")
    out.mkdir(mode=0o700)
    rows = []
    if mode in (*DEV,"warm"):
        old = json.loads((HERE/f"traffic_stream_{mode}.json").read_bytes())["rows"]
    sums = {k:Counter() for k in MODES}
    for i,(meta,x) in enumerate(members(mode,repo)):
        trial = supervise(x,out/str(i),paths)
        if mode in (*DEV,"warm"):
            check(old[i]["meta"]==meta and all(trial[k]==v for k,v in old[i]["trial"].items()),"old control")
        if mode=="warm" and i%2:
            prev = rows[-1]["trial"]
            check(all(trial[k]==prev[k] for k in ("issued","detail","states","init","parent")) and
                  trial["source"]!=prev["source"] and trial["arms"]!=prev["arms"],"future perturbation")
        if mode in DEV:
            earlier = json.loads((HERE/f"branch_{mode}.json").read_bytes())
            for k,v in trial["decisions"].items():
                sums[k].update(v)
                check(all(v[a]-v["parent"]==s for a,s in earlier["rows"][i]["differences"][k].items()),
                      "old actions")
        rows.append(dict(meta=meta,trial=trial))
    if mode in DEV:
        check(all(sums[k]==earlier["totals"][k] for k in MODES),"old totals")
    return dict(mode=mode,plan=PLAN,code=code(),rows=rows)


if __name__=="__main__":
    print(json.dumps(run(sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3]),list(map(Path,sys.argv[4:]))),
                     sort_keys=True,indent=2))
