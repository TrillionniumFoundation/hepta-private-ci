"""Seal candidate geometry for all rows, then release labels for aggregate scoring."""
import argparse
from collections import Counter
import hashlib
import json
import tempfile
from basis import HERE,collect,marked,TRACKS,within
from partition import episodes,pack,digest,check
from run import action,field


def diagnose(test):
    den=Counter()
    counts={key:Counter() for key in TRACKS}
    extra=Counter()
    draws=hashlib.sha256()
    with tempfile.TemporaryFile(dir=HERE) as f:
        for group in episodes(test):
            for step,row in group:
                view,items,labels=collect(row)
                geometry=[(b,s,k) for b,s,k,t in items]
                data=pack((step,view.bounds,geometry))+b"\n"
                draws.update(data)
                f.write(data)
        f.seek(0)
        for group in episodes(test):
            for step,row in group:
                t,frame,obs=json.loads(f.readline())
                check(t==step,"order")
                _,point,_=action(field(row,"assistant"))
                den["rows"]+=1
                den["positive"]+=int(point is not None)
                if point:
                    targets=[(b,s,k) for b,s,k in obs if within(b,point)]
                    if not any(s==0 for _,s,_ in targets):
                        den["missed_old"]+=1
                        if targets:
                            s=min(v[1] for v in targets)
                            typ=next(k for b,z,k in targets if z==s)
                            extra[TRACKS[s]+"/"+typ]+=1
                        else:
                            extra["absent"]+=1
                for tier,key in enumerate(TRACKS):
                    boxes=[b for b,s,k in obs if s<=tier]
                    c=counts[key]
                    c["candidates"]+=len(boxes)
                    c["empty_rows"]+=int(not boxes)
                    c["excess64"]+=int(len(boxes)>64)
                    if point:
                        for prefix,bb in (("all",boxes),("cap64",boxes[:64])):
                            c[prefix+"_hit"]+=int(any(within(b,point) for b in bb))
                            for eps in (5,2):
                                c[prefix+"_near"+str(eps)]+=int(any(marked(b,point,frame,eps) for b in bb))
        check(not f.read(1),"candidate count")
    check((den["rows"],den["positive"],den["missed_old"])==(8417,4536,1892),"previous coverage")
    return dict(counts=dict(den),geometry_sha256=draws.hexdigest(),by_stage=counts,
                first_recovered_stage=dict(extra))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("test")
    print(json.dumps(diagnose(p.parse_args().test),indent=2))
