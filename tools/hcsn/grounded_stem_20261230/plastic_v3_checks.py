"""Standard-library positive and rejection tests. Sessions are optional, never exported."""
import argparse
from copy import deepcopy
from pathlib import Path
if __package__:
    from . import plastic_v3_frames as frames
else:
    import plastic_v3_frames as frames
v=frames.v
need=v.need


def reject(fn,label):
    try:
        fn()
    except ValueError:
        return 1
    raise AssertionError("accepted changed "+label)


def check(mode,session=None):
    d,s=frames.load(mode)
    frames.verify(d,s)
    rt=d["runtime"]
    need(v.digest([rt[k] for k in ("binary","extension","hia","python","numpy")])
         ==d["spec"]["runtime"],"runtime")
    failures=0
    mutations=[
        (("rows",3,"full",1),"0"*64),
        (("rows",7,"artifact","hidden",0),"1"*64),
        (("rows",12,"replayed"),"2"*64),
        (("rows",0,"cost","transient"),0),
        (("rows",4,"flat",1),"0"*64),
        (("rows",6,"receipt","metric_values",4),0),
        (("rows",9,"artifact","frame","slot"),8),
        (("code","plastic_v3_meter.c"),"0"*64),
        (("limits","write_amplification_measured"),True),
        (("native","cold_replayed"),31),
        (("admission",),True),
    ]
    if mode=="paired":
        mutations.append((("controls","swapped"),False))
    for path,value in mutations:
        copy=deepcopy(d)
        q=copy
        for k in path[:-1]:
            q=q[k]
        q[path[-1]]=value
        failures+=reject(lambda:v.verify(copy),str(path))
    edited=deepcopy(s)
    edited["summary"]["byte_counts"][0][0]-=1
    failures+=reject(lambda:frames.verify(d,edited),"increment")
    extra=None
    if session is not None:
        j,w=[(session/f).read_bytes() for f in frames.NAMES]
        need(frames.derive(d,session)==s,"session mismatch")
        extra=0
        for name,x,y in [("cut",j[:-1],w),("extra",j+b"a",w),("wrong witness",j,w[:-1]),
                         ("changed",j[:79]+bytes([j[79]^1])+j[80:],w),
                         ("old witness",j,w[:224]+w[112:224]+w[336:])]:
            extra+=reject(lambda:frames.inspect(d,x,y),name)
    print(mode,"rejected",failures,"published-record changes, local rejections",extra)
    return [(row["metric"],row["full"],row["flat"]) for row in d["rows"]]


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--sessions",type=Path,nargs=2,metavar=("SEQUENTIAL","PAIRED"))
    args=parser.parse_args()
    sequential,paired=[check(m,s) for m,s in zip(frames.MODES,args.sessions or (None,None),strict=True)]
    need(sequential==paired and len(paired)==32, "paired/sequential mismatch")
    print("32 matching metric rows, 64 matching terminal arrays by SHA, 64 matching model seals")
