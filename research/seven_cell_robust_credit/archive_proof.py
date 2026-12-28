"""Archive the unmasked learner's maps and verify against cold HIA decoding. No C inputs."""
from hashlib import sha256
import json
from math import prod
from pathlib import Path
from random import Random
import subprocess
import sys
from tempfile import TemporaryDirectory

from archive_cell import FRAME,INVALID,K,SUPPORT,build_code,digit,load,packet,unpack
from lineage_rule import GRID,distance,predict
from lineage_source import GEN,check,digest,wire
import lineage_source as seattle
import nyc_source as nyc
from nyc_update import Learner,session


def test(push,read):
    top=K**3
    bad_push=[(0,0,1,0),(1,1,1,0),(0,1,0,0),(0,1,K+1,0),(0,1,2,2),
              (0,top+1,1,0),(INVALID,1,1,0),(0,1,K,INVALID)]
    bad_read=[(0,0,1,1),(1,1,1,1),(0,2,0,1),(0,2,1,0),(0,3,2,1),
              (0,7,1,2),(0,K+1,1,K+1),(0,top*K+1,1,1),(0,top+1,top+1,1),
              (0,1,INVALID,INVALID),(INVALID,1,1,1)]
    check(all(push(*a)==INVALID for a in bad_push))
    check(all(read(*a)==INVALID for a in bad_read))
    rng=Random(7723)
    iterations=0
    for j in range(8192):
        dims=[rng.randint(1,K) for _ in range(4)]
        if j in (0,1):
            dims=[(1,K)[j]]*4
        entries=[rng.randrange(n) if j>1 else n-1 for n in dims]
        code,space=build_code(dims,entries,push)
        check(space==prod(dims))
        check([digit(code,dims,i,read) for i in range(4)]==entries)
        iterations+=1
    return dict(rejected=len(bad_push)+len(bad_read),random=iterations)


def frame(model,groups):
    def stats(b):
        scores=[sum((p[i]-1024*y)**2 for p,y in b) for i in range(6)]
        return scores+list(distance([p for p,_ in b]))
    body=stats(sum(groups[:6],[]))+stats(sum(groups[6:],[])) if all(groups) else [0]*42
    return FRAME.pack(int(not all(groups)),*(a for k in SUPPORT for a in predict(model,k)),*body)


def cover(acceptable):
    # Exact set cover on four tasks, with the centers restricted to the original grid.
    classes={}
    for j in range(K):
        bits=sum(1<<i for i,a in enumerate(acceptable) if j in a)
        classes.setdefault(bits,j)
    dp={0:()}
    for bits,j in classes.items():
        for old,ids in list(dp.items()):
            key=old|bits
            offer=ids+(j,)
            if key not in dp or (len(offer),offer)<(len(dp[key]),dp[key]):
                dp[key]=offer
    picked=dp[15]
    check(all(a.intersection(picked) for a in acceptable))
    return picked


def archive(folder,source,site,api,push,read):
    arch=Learner(retain=False)
    frames=[]
    old=[]
    selected=[]
    accepts=[]
    slots=[]
    checked=[]
    misses=[]
    versions=[]
    for g in GEN:
        phase=api.events(source,site,g)
        model,groups,case=session(phase)
        live=arch.step(case)
        raw=frame(model,groups)
        frames.append(raw)
        values,labels,ids=unpack(raw)
        check(ids==case["used"].tolist())
        tag=labels[live["center"]]
        option=values[tag]
        choice=GRID[live["selected"]]
        expected=tuple(sum(x*y for x,y in zip(predict(model,k),choice,strict=True)) for k in SUPPORT)
        check(expected==option)
        slots.append(len(values))
        selected.append(tag)
        checked.append(expected)
        versions.append(digest(["archive-v1",api.__name__,site,g,phase]))
        accepts.append({i for i,m in enumerate(labels) if m==tag})
        # Replacing the old center with the center that enters the next batch.
        old.append((values,labels))
        misses.append([sum(x!=y for x,y in zip(ref,options[table[live["next"]]],strict=True))
                       for ref,(options,table) in zip(checked,old,strict=True)])
    code,space=build_code(slots,selected,push)
    check([digit(code,slots,g,read) for g in range(4)]==selected)
    buf=packet(frames,code,slots)
    name=site+".bin"
    with (folder/name).open("xb") as f:
        f.write(buf)
    rec=dict(versions=versions,packet=sha256(buf).hexdigest(),catalog=slots)
    conflicts=sum(len(set(row))>1 for row in zip(*checked,strict=True))
    bank=cover(accepts)
    report=dict(catalog=slots,volume=space,bits=(space-1).bit_length(),digits=selected,code=code,
                conflicting_inputs=conflicts,distinct_maps=len(set(checked)),
                centers=bank,admissible=list(map(len,accepts)),new_center_changes=misses)
    return name,rec,report,[digest(item) for item in checked]


def run(sea,ny,native):
    keep,push,read=load(native)
    check(keep)
    limits=test(push,read)
    root={}
    results={}
    wanted={}
    with TemporaryDirectory() as tmp:
        work=Path(tmp)
        for src,api in ((sea,seattle),(ny,nyc)):
            for key in api.SITES:
                name,r,report,answers=archive(work,src,key,api,push,read)
                check(name not in root)
                root[name]=r
                results[key]=report
                wanted[name]=answers
        index=work/"index.json"
        with index.open("xb") as f:
            f.write(wire(root))
        result=subprocess.check_output([sys.executable,"-B",str(Path(__file__).with_name("archive_cell.py")),
                                       str(work),str(native.resolve()),digest(root)],cwd=work,timeout=60)
        cold=json.loads(result)
        check(cold["answers"]==wanted)
    return dict(cold=cold,sites=results,boundary=limits,total_bits=sum(t["bits"] for t in results.values()),
                changed=sum(r>0 for a in results.values() for row in a["new_center_changes"] for r in row),
                tests=sum(len(row) for a in results.values() for row in a["new_center_changes"]))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
