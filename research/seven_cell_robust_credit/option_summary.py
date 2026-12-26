"""Check native and tensor results at every grid point and reconstruct the value witnesses."""
import json
from pathlib import Path
import sys

import numpy as np

from option_device import PRICES
from option_law import draws
from option_policy import LEVELS,Machine,audit,estimate,train
from sense_prepare import HERE,check,digest


LATENT = [(a,b,h) for a in range(9) for b in range(a+1,9) for h in range(1,8)]


def price_summary(sl):
    v,w,x,r,s,u = np.moveaxis(sl,-1,0)
    check(np.all((v<=w)&(w<=x)&(v<=r)&(r<=s)&(s<=u)&(x<=u)&(w<=s)),"nested policies")
    def count(m):
        return int(np.count_nonzero(m))
    return dict(points=v.size,table_vs_none=count(x>v),table_vs_fixed=count(x>w),
                free_vs_none=count(u>r),free_vs_fixed=count(u>s),free_fixed_vs_none=count(s>r),
                no_data_beats_table=count(r>x),no_data_loses_table=count(r<x),free_vs_table=count(u>x))


def trace(mach,rows,price):
    stats = estimate(mach,rows)
    out = []
    for free in (False,True):
        trial,values = train(mach,stats,price,free)
        counts = audit(mach,trial,rows,price)
        check(counts["net"]==sum(values),"episode replay")
        roots = []
        for key,actual in zip(LEVELS[0],values,strict=True):
            n,v,w = stats[key]
            base = (v,w)[trial[key][0]]-1088*n
            check(actual>=base,"fallback")
            roots.append(dict(prefix="".join(map(str,key)),mass=n,optional=trial[key][1],
                              premium=actual-base,base=base))
        counts["roots"] = roots
        out.append(counts)
    return out


def review(mach,path,gpu=None):
    layout = (len(PRICES),541,255,6)
    check(path.stat().st_size==int(np.prod(layout))*8,"extent")
    a = np.memmap(path,"<i8","r",shape=layout)
    grid = {}
    rows = []
    for i,p in enumerate(PRICES):
        left,right = price_summary(a[i,:289]),price_summary(a[i,289:])
        check(left["free_vs_none"]==0,"observed")
        grid[p] = dict(observed=left,latent=right)
        rows.append([p]+[left[k]+right[k] for k in ("table_vs_none","table_vs_fixed","free_vs_none",
                                                    "free_vs_fixed","no_data_beats_table")])
    for i in (1,2,4,5):
        check(np.all(np.diff(a[:,:,:,i],axis=0)<=0),"price order")
    for i in (0,3):
        check(np.all(a[:,:,:,i]==a[0,:,:,i]),"fixed")
    ref = dict(digest=digest(path),integers=a.size,settings=a.size//6,counts=rows)
    if gpu is not None:
        cuda = json.loads(gpu.read_bytes())
        check("T4" in cuda.pop("device") and cuda==ref,"independent tensor reference")
    price = 64
    value = a[PRICES.index(price),289:,:,:]
    premiums = value[:,:,5]-value[:,:,3]
    witnesses = []
    for j,k in np.argwhere(premiums>0):
        i,h,mix = LATENT[int(j)]
        up,down = 64*(int(k)//17+1),64*(int(k)%17+1)
        detail = trace(mach,list(draws("latent",i,h,mix,up,down)),price)
        check([r["net"] for r in detail]==[int(v) for v in value[j,k,[2,5]]],"maximizer")
        check(sum(r["premium"] for r in detail[-1]["roots"])==int(premiums[j,k]),"difference")
        witnesses.append(dict(parameters=[i,h,mix,up,down],gain=int(premiums[j,k]),trials=detail))
    return dict(reference=ref,grid=grid,witnesses=witnesses,
                code={k:digest(HERE/k) for k in ("option_device.py","option_scan.cpp","option_summary.py",
                                                "option_kernel.json","option_verify.json")})


if __name__=="__main__":
    mach = Machine(Path(sys.argv[1]))
    try:
        print(json.dumps(review(mach,*map(Path,sys.argv[2:])),sort_keys=True,indent=2))
    finally:
        mach.close()
