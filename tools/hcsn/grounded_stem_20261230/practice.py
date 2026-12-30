"""Self-generated rehearsal for a hand-programmed pen reader. No human samples during edits."""
import argparse
from hashlib import sha256
import itertools
import json
from pathlib import Path
import sys

import numpy as np
from . import pen_motion as motion
from .pen_motion_reader import normalize as quantize

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import pen_cell as pen
from pen_eval import verify_lock,metrics
from pen_shapes import bank,normalize


def digest(data):
    return sha256(data).hexdigest()


def compile_bank(extra):
    orig,start=bank()
    rows=[]
    offsets=[]
    for d,e in enumerate(extra):
        offsets.append(len(rows))
        stop=start[d+1] if d<9 else len(orig)
        rows.extend(orig[start[d]:stop])
        if e:
            xy=np.frombuffer(b"".join(e),dtype="u1").reshape(-1,8,2)
            rows.extend(normalize(xy))
    values=np.asarray(rows,dtype=np.float64)
    return pen.observe(values)[:4],np.asarray(offsets),digest(values.astype("<f8").tobytes())


def predict(a,compiled,dtw=False):
    b,start,_=compiled
    def nearest(v):
        return np.rint(np.minimum.reduceat(v,start,axis=1)).astype("i8")
    f=np.stack([nearest(pen.mse(x,y)*s) for x,y,s in zip(a[:4],b,pen.SCALES,strict=True)],axis=-1)
    methods=dict(renewal=pen.decide(pen.score(f,pen.READOUT)))
    if dtw:
        methods["dtw"]=pen.decide(-nearest(pen.dtw(a[0],b[0])*pen.SCALES[0]))
    return methods


def generate(g):
    angle,bend=((.045,.04),(.105,.08),(.175,.12))[g]
    rows=[]
    for d,i,j in itertools.product(range(10),(-1,0,1),(-1,0,1)):
        m=motion.Motion(100.,i*angle,80.,(0.,0.),j*bend)
        xy=motion.render(d,m,count=8)[1]
        rows.append((d,quantize(xy)))
    return rows


def blank():
    return [[] for _ in range(10)]


def propose():
    verify_lock()
    edit,random,all_rows=blank(),blank(),blank()
    versions={"g0":compile_bank(edit)}
    root=versions["g0"][2]
    log=[]
    for g in range(3):
        rows=generate(g)
        a=pen.observe(normalize(np.frombuffer(b"".join(x for _,x in rows),dtype="u1").reshape(-1,8,2)))
        old=predict(a,versions["g"+str(g)])["renewal"]
        n=[0]*10
        patch=[]
        for (digit,x),choice in zip(rows,old,strict=True):
            if choice!=digit and x not in edit[digit]:
                edit[digit].append(x)
                patch.append([digit,x.hex()])
                n[digit]+=1
            if x not in all_rows[digit]:
                all_rows[digit].append(x)
        for d,num in enumerate(n):
            options=sorted({x for c,x in rows if c==d and x not in random[d]})
            rng=np.random.default_rng(497700+g*10+d)
            if len(options)<num:
                raise ValueError("matched-control budget")
            random[d].extend(options[i] for i in rng.permutation(len(options))[:num])
        cur=compile_bank(edit)
        versions["g"+str(g+1)]=cur
        after=predict(a,cur)["renewal"]
        correct=np.array([d for d,_ in rows])
        log.append(dict(before=int((old==correct).sum()),after=int((after==correct).sum()),
                        exercised=len(rows),writes=len(patch),new_rows=patch,sha256=cur[2]))
    versions.update(random=compile_bank(random),everything=compile_bank(all_rows))
    if compile_bank(blank())[2]!=root:
        raise ValueError("parent mutation")
    return versions,dict(parent=root,edits=log,
                         counts={k:len(v[0][0]) for k,v in versions.items()},
                         roots={k:v[2] for k,v in versions.items()})


def measure(path,versions,receipt):
    raw=path.read_bytes()
    lines=raw.splitlines()
    if len(lines)!=7494:
        raise ValueError("wrong confirmation cohort")
    pixels=[]
    for line in lines:
        v=list(map(int,line.rsplit(b",",1)[0].split(b",")))
        if len(v)!=16 or min(v)<0 or max(v)>100:
            raise ValueError("input")
        pixels.append(v)
    x=np.asarray(pixels,dtype="u1").reshape(-1,8,2)
    answers={}
    for i in range(0,len(x),64):
        a=pen.observe(normalize(x[i:i+64]))
        for k,v in versions.items():
            for mode,p in predict(a,v,k in ("g0","g3")).items():
                answers.setdefault(k+"_"+mode,[]).extend(p.tolist())
    out={k:np.array(v,dtype="i1") for k,v in answers.items()}
    pins={k:digest(v.tobytes()) for k,v in out.items()}
    y=np.array([int(line.rsplit(b",",1)[1]) for line in lines])
    if not np.all((0<=y)&(y<10)):
        raise ValueError("class")
    old=out["g0_renewal"]
    latest=out["g3_renewal"]
    stages={k:metrics(y,v,old) for k,v in out.items()}
    pairs={k:dict(only_g3=int(((latest==y)&(v!=y)).sum()),
                  only_other=int(((latest!=y)&(v==y)).sum())) for k,v in out.items()}
    return dict(sha256=digest(raw),predictions=pins,cohort=len(y),compared_to_g0=stages,
                paired_g3=pairs,practice=receipt)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("file",type=Path,nargs="?")
    args=parser.parse_args()
    versions,receipt=propose()
    report=receipt if args.file is None else measure(args.file,versions,receipt)
    print(json.dumps(report,indent=2,sort_keys=True,allow_nan=False))
