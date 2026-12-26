"""Spot-check the transfer tests on a fixed rational lattice and repeat center decisions."""
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

from quarter_bare import mapped
from retention_bound import LOCK,reference
from scale_audit import HERE,best_cut,check,source
from sensor_routes import LOCK as SENSOR


def lattice(src,name,p,judge,bit):
    data = json.loads((HERE/"band_support.json").read_bytes())[name]
    (a,b,c),_ = source(src,name)
    count = Counter()
    transcript = sha256()
    def test(history,left,right):
        items = [abs(x-y) for _,x,y in history if left<x<=right]
        count["support"] += 1
        if not items:
            return False,False
        maximum = max(sum(d-p for i,d in enumerate(items) if i!=j) for j in range(-1,len(items)))
        measured = reference(items,[p]*len(items),1,judge)
        count["native_delete"] += 1
        check(maximum==measured)
        return sum(items)<len(items)*p,maximum<0
    def draw(group,phase,k):
        return [group[(j*16+phase)*len(group)//(k*16)] for j in range(k)]
    for u in range(16):
        for v in range(16):
            samples = [draw(x,u,3)+draw(y,v,5) for x,y in zip(a,b,strict=True)]
            lo = [best_cut(g,p)[1] for g in samples]
            center = {k:[0,0,0] for k in data["center"]}
            for i,g in enumerate(samples):
                j = i^4
                start = lo[i]
                end = min([x for _,x,y in g if x>start]+[1000000])-1
                dest = sorted((start,end,lo[j]))[1]
                ok,safe = test(samples[j],start,dest)
                _,local = test(g,-1,start)
                clean = max(abs(x-y) for _,x,y in g)<=p
                tail = max(x for _,x,y in g)<=start
                gates = dict(coverage=ok,delete_one=safe,both=local and safe,
                             open_tail=tail,tail_and_support=tail and ok,tail_and_stable=tail and safe,
                             clean=clean,clean_supported=clean and ok,clean_stable=clean and safe,
                             peer=True)
                check(set(gates)==set(center))
                for arm in sorted(gates):
                    t = dest if gates[arm] else start
                    transcript.update(t.to_bytes(4,"big",signed=True))
                    for _,x,y in g:
                        check(bit(x+1,t+1,0)==int(x>start))
                        count["native_history"] += 1
                    if (u,v)!=(8,8):
                        continue
                    for _,x,y in c[i]:
                        move = bit(x+1,t+1,0)
                        old = int(x>start)
                        check(move==int(x>t))
                        count["native_center"] += 1
                        row = center[arm]
                        row[0] += (move-old)*(p-abs(x-y))
                        row[1] += int(move==(abs(x-y)>p))-int(old==(abs(x-y)>p))
                        row[2] += move-old
            if (u,v)==(8,8):
                check(center==data["center"])
    return dict(lattice=256,calls=count,thresholds=transcript.hexdigest())


def verify(dc,seoul,retention,sensor):
    fds = []
    try:
        judge = mapped(retention,LOCK,"retention",fds)["retention_score"]
        bit = mapped(sensor,SENSOR,"sensor",fds)["sensor_bit"]
        return {k:lattice(src,k,p,judge,bit) for k,src,p in
                (("washington",dc,20),("seoul",seoul,100))}
    finally:
        while fds:
            os.close(fds.pop())


if __name__=="__main__":
    print(json.dumps(verify(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
