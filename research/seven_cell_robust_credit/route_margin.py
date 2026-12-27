"""Compare input-dependent choices at the last position in a fixed daily allowance."""
import subprocess
from tempfile import TemporaryDirectory
import json
from pathlib import Path
import sys

import numpy as np

from hour_numeric import Kernel
from january_exact import prepare
from january_margin import SITES,one,OPTIONS,check,digest
from margin_pairs import sample,contrasts,grade,FEATURES,PAIR
from mix_margin_cpu import HERE


def workload(root,january,hour):
    api = Kernel(hour)
    try:
        packed,entries = sample(root,api)
        prior = json.loads((HERE/"margin_pack.json").read_bytes())
        check(entries==prior["rows"] and digest(packed)==prior["input"])
        data = bytearray(packed)
        indices = [5*city+(int(name[-4:])-2016)//2 for city,name,*_ in entries]
        sizes = [count for _,_,count,*_ in entries]
        rows = json.loads((HERE/"january_margin.json").read_bytes())["entries"]
        for key in sorted(SITES):
            if rows[key]["days"]<10:
                continue
            _,(pin,points) = one((january,key))
            check(pin==rows[key]["raw"])
            base,steps = contrasts([[t,k] for t,k,y in points],api)
            score,part = grade(base,steps,[abs(k-y) for t,k,y in points])
            check([2*x for x in score]==rows[key]["scores"]["M8"])
            data.extend(part)
            sizes.append(len(steps))
            indices.append(10+len(indices)-len(entries))
    finally:
        api.close()
    check(len(data)==(10833+255)*PAIR.size and set(indices)==set(range(23)))
    parsed = np.array(list(PAIR.iter_unpack(data)),dtype=np.int32)
    check(int(np.abs(parsed[:,7:]).sum())<2**29 and min(sizes)>0)
    return parsed,np.repeat(indices,sizes),bytes(data)


def reference(january,hour,table):
    x,c,v = prepare(january,hour,table)
    return np.c_[v[:,2:],x.sum(1),x[:,:,0]].astype(np.int32),c


def compute(raw,group,pick):
    n = len(OPTIONS)
    order = np.argsort(group,kind="stable")
    z = raw[order]
    start = np.r_[0,np.flatnonzero(np.diff(group[order]))+1]
    check(len(start)==23)
    cut = pick[order]
    x = z[:,:6].astype(np.int16)
    gap = z[:,6].astype(np.int16)
    values = np.zeros((n,35),np.int32)
    for i in range(0,n,256):
        w = np.array(OPTIONS[i:i+256],np.int16)
        ok = (w@x.T>gap)&cut
        out = np.stack([np.add.reduceat(ok*z[:,k],start,axis=1,dtype=np.int32) for k in (7,8)],axis=2)
        values[i:i+len(w)] = np.c_[out[:,:10].reshape(len(w),20),out[:,10:].sum(1),out[:,10:,0]]
    return values


def reduce(a,b,floor):
    # A vector can be removed if even the best remaining complement in
    # some coordinate cannot meet the requirement. Repeat until stable.
    i,j = np.arange(len(a)),np.arange(len(b))
    while len(i) and len(j):
        prior = len(i)+len(j)
        for x,y in ((a,b),(b,a)):
            lower = floor-y[j,:22].max(0)
            i = i[(x[i,:22]>=lower).all(1)]
            if not len(i):
                return np.array([],dtype=int),np.array([],dtype=int)
            i,j = j,i
        if len(i)+len(j)==prior:
            break
    return i,j


def split(raw,k,b):
    return raw[:,k]>b


GATES = [(k,0) for k in range(6)]+[(6,16)]


def compare(exe,a,z,floor,cost):
    i,j = reduce(a,z,floor)
    left,right = a[i],z[j]
    data = b"".join(np.asarray(v,dtype="<i4").tobytes() for v in ([len(i),len(j)],floor,cost,left,right))
    result = subprocess.run([exe],input=data,stdout=subprocess.PIPE,check=True,timeout=160)
    fields = np.frombuffer(result.stdout,dtype="<i8").tolist()
    check(len(fields)==21)
    hist = fields[:14]
    wins,loss,hits,total,u,v,n = fields[14:]
    check(sum(hist[9:])==n and sum(hist)<=len(i)*len(j))
    best = None
    if sum(hist):
        x,y = int(i[-u]),int(j[-v])
        point = a[x]+z[y]
        score = point[:22]-floor
        gains = score[::2]+1
        sites = (point[22:]>cost).sum(1)
        check(score.min()>=0 and wins==sites.min() and loss==gains.min())
        check(hits==score[1::2].min() and total==gains.sum() and hist[wins]>0 and sum(hist[wins+1:])==0)
        best = dict(indices=[x,y],wins=sites.tolist(),minimum=[wins,loss,hits],total=total)
    return dict(kept=[len(i),len(j)],input=digest(data),hist=hist,pass_count=n,top=best)


def small(exe):
    rng = np.random.default_rng(261227)
    tested = positives = 0
    for size in (1,7,29,70):
        for bias in (-2,0,3,6):
            c = rng.integers(-5,6,(4,13))
            a,b = rng.integers(-8,10,(2,size,35),dtype=np.int32)+bias
            floor = rng.integers(-4,6,22)
            h = [0]*14
            now = compare(exe,a,b,floor,c)
            best = None
            for i,s in enumerate(a):
                for j,t in enumerate(b):
                    r = s+t
                    tested += 1
                    vec = r[:22]-floor
                    if (vec>=0).all():
                        wins = int((r[22:]>c).sum(1).min())
                        h[wins] += 1
                        trial = (wins,int(vec[::2].min()+1),int(vec[1::2].min()),int(vec[::2].sum()+11),-i,-j)
                        if best is None or trial>best:
                            best = trial
            check(h==now["hist"])
            if best:
                check(now["top"]["indices"]==[-best[-2],-best[-1]])
            positives += sum(h[9:])
    check(positives>0)
    return [tested,positives]


def assess(root,january,hour,table):
    raw,group,data = workload(root,january,hour)
    total,c = reference(january,hour,table)
    check(np.array_equal(total,compute(raw,group,np.ones(len(group),bool))))
    floor = np.tile([1,0],11)
    floor[20:] += c.sum(1).max(0)
    results = []
    with TemporaryDirectory() as folder:
        exe = Path(folder)/"scan"
        subprocess.run(["g++","-std=c++17","-O3","-Wall","-Wextra","-Werror",
                        HERE/"route_margin.cpp","-o",exe],check=True)
        control = small(exe)
        for k,b in GATES:
            side = split(raw,k,b)
            high = compute(raw,group,side)
            low = total-high
            item = compare(exe,low,high,floor,c[:,:,0])
            matrices = [digest(m.astype("<i4").tobytes()) for m in (low,high)]
            results.append(dict(feature=(FEATURES+("gap",))[k],split=[k,b],matrices=matrices,
                                high_positions=int(side.sum()),**item))
    return dict(registered=False,source=digest(data),controls=control,ordered=len(total)**2,
                positions=len(raw),results=results)


if __name__=="__main__":
    print(json.dumps(assess(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
