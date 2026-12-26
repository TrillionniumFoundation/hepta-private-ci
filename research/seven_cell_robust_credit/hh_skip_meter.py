"""Measure full and sparse deployments for each arm. Verify all outputs outside timing."""
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

from household_meter import measure
from meter_source import HERE,check,packed

ARMS = "GHQJFL"


def sequence(w,arm,host):
    check(host in ("rog","pocket"),"machine")
    return "ABBA" if (w+ARMS.index(arm)+(host=="pocket"))%2==0 else "BAAB"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def inspect(root,trial,key,mode,stage):
    previous = root/(key+".serve")
    current = trial/(key+"."+stage)
    ref = json.loads((root/(key+".serve.json")).read_bytes())
    obs = json.loads((trial/(key+"."+stage+".json")).read_bytes())
    check(all(obs[k]==ref[k] for k in ("training","arm","wave","reads","bytes","requests")),"run")
    for name in ("inputs","actions","paid"):
        check(ref["digests"][name]==digest(previous/name) and
              obs["digests"][name]==digest(current/name),"delivery record")
        if name!="actions" or mode=="A":
            check((previous/name).read_bytes()==(current/name).read_bytes(),"request, charge or dense outputs")
    check((previous/"private").read_bytes()==(current/"private").read_bytes(),"charged source")
    a,b = [(path/"actions").read_bytes().splitlines() for path in (previous,current)]
    check(len(a)==len(b)==50,"coverage")
    count = Counter()
    seen = set()
    for i,(x,y) in enumerate(zip(a,b,strict=True)):
        before,now = json.loads(x),json.loads(y)
        check(before["sequence"]==i==now["sequence"] and before["bits"]==now["bits"],"actions")
        check(len(now["bits"])==37,"batches")
        for j,(vec,v,u) in enumerate(zip(before["bits"],before["rank"],now["rank"],strict=True)):
            check(len(vec)==len(v)==28 and all(z in (0,1) for z in vec),"width")
            q = sum(vec)
            account = (i%10,j)
            fixed = q in (0,28)
            if fixed:
                seen.add(account)
                count["unique"] += 1
                count["full" if q else "empty"] += 1
            else:
                count["after_unique"] += int(account in seen)
                count["active"] += 1
            count["reads"] += q
            check(u is None if mode=="B" and fixed else u==v,"omitted or scored")
            count["scored"] += 28*int(u is not None)
    check(count["reads"]==obs["reads"] and count["active"]+count["unique"]==1850,"all rows")
    return dict(counts=count,actions=obs["digests"]["actions"],charged=obs["digests"]["paid"],
                inputs=obs["digests"]["inputs"],report=digest(trial/(key+"."+stage+".json")))


def run(root,parts,weekly,weights,work,host,wave):
    check(len(os.sched_getaffinity(0))==1 and wave in range(3),"resources")
    path = work/str(wave)
    path.mkdir()
    for arm in ARMS:
        key = str(wave)+arm
        reports = {}
        results = []
        for i,mode in enumerate(sequence(wave,arm,host)):
            with TemporaryDirectory(dir=path,prefix="unit-") as temp:
                trial = Path(temp)
                # The same byte copies are prepared for each arm, outside service time.
                shutil.copyfile(root/(key+".train.json"),trial/(key+".train.json"))
                shutil.copytree(root/key,trial/key)
                stage = "serve" if i<2 else "cold"
                args = ["hh_transfer_service.py" if mode=="A" else "hh_skip_service.py",
                        trial,parts,weekly,key,stage]
                if mode=="B":
                    args.append(weights)
                measure(trial,key,stage,args)
                receipt = inspect(root,trial,key,mode,stage)
                check(reports.setdefault(mode,receipt)==receipt,"cold receipt")
                times = json.loads((trial/(key+"."+stage+".time")).read_bytes())
                check(times["report"]==receipt["report"],"measured output")
                results.append(dict(mode=mode,cpu_us=times["cpu_us"],wall_ns=times["wall_ns"]))
        with (path/arm).open("xb") as out:
            out.write(packed(dict(key=key,host=host,records=reports,results=results)))


def export(work,host):
    rows = [json.loads((work/str(w)/a).read_bytes()) for w in range(3) for a in ARMS]
    check(all(r["host"]==host for r in rows),"hosts")
    return dict(host=host,rows=rows)


if __name__=="__main__":
    os.umask(0o077)
    if len(sys.argv)==3:
        print(json.dumps(export(Path(sys.argv[1]),sys.argv[2]),sort_keys=True,separators=(",",":")))
    else:
        run(*map(Path,sys.argv[1:6]),sys.argv[6],int(sys.argv[7]))
