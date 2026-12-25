"""Six new source-level holdouts for asymmetric action composition."""
import csv
import ctypes
from fractions import Fraction
from hashlib import sha1, sha256
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np

from circuit import Circuit, digest, encode
from evaluate import require
from factorial import stats
from paid import neighbors, vote, write
import transfer

HERE = Path(__file__).resolve().parent
FILES = (
    ("modeldata/concrete","37d879085ea2aded83190026d937796729c21b63","compressive_strength",range(1,9),35),
    ("modeldata/biomass","fc4fbfd66d3a6d7287620945f155c77699751a26","HHV",range(3,8),20),
    ("openintro/fastfood","d2ce54c825396a288fa4410e5f07b66d94408c3b","restaurant",range(3,11),None),
    ("Stat2Data/GrinnellHouses","1c3e1d95880de46c66c4177726c294d54cfdce28","SalePrice",range(3,10),150000),
    ("openintro/mlbbat10","190e686ffcecf96aed7d65475d762bc6ef818b6a","position",range(4,17),None),
    ("Stat2Data/BirdNest","4c44cdff22bd7b49d358e6e0b84a21bf3e79892f","Closed.",(4,7,9,10),None),
)
ARMS = ("never","combined","pool","outer","veto","union","veto_tuned","triple")
FULL = (1<<32)-1


def source(root,i):
    name,oid,field,indices,threshold = FILES[i]
    data = (root/(name+".csv")).read_bytes()
    require(sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()==oid,"source")
    header,*rows = csv.reader(data.decode().splitlines())
    j = header.index(field)
    require(j not in indices, "target included")
    addresses = set()
    kept = {}
    missing = duplicate = 0
    for row in rows:
        if any(row[h] in ("","NA") for h in (*indices,j)):
            missing += 1
            continue
        x = tuple(float(row[h]) for h in indices)
        if name.endswith("GrinnellHouses"):
            if row[2] in addresses:
                duplicate += 1
                continue
            addresses.add(row[2])
        if x in kept:
            duplicate += 1
            continue
        kept[x] = row[j] if threshold is None else str(int(float(row[j])>threshold))
    x,y = np.asarray(list(kept)), np.asarray(list(kept.values()))
    require(len(x)>40 and np.isfinite(x).all(), "domain")
    order=np.random.default_rng(1258450+100*i).permutation(len(y))
    r,a,b=[p*len(y)//100 for p in (35,55,75)]
    return x[order],y[order],(r,a,b),dict(raw=sha256(data).hexdigest(),missing=missing,
        duplicate=duplicate,rows=[r,a-r,b-a,len(y)-b],order=sha256(order.astype("<i8").tobytes()).hexdigest())


def pair(lib):
    fn = ctypes.CDLL(str(lib.resolve())).paired_gate
    fn.argtypes = [ctypes.c_uint64]*2
    fn.restype = ctypes.c_uint64
    for a,b in product((0,1,2,3,0x55555555,0xaaaaaaaa,FULL-1,FULL,FULL+1,2**64-1),repeat=2):
        value=fn(a,b)
        require(value==(1 if max(a,b)>FULL else ((a|b)<<32)+(a&b)), "native pair")
    return fn


def view(x,y,sizes,i,seed):
    # transfer.view uses 1000000+100*i+seed. Shift the seed by exactly 300000.
    return transfer.view(x,y,sizes,i,seed+300000)


def fit(root, replay, pool, paired, out):
    prior = json.loads((HERE/"transfer_lock.json").read_bytes())
    require(digest(HERE/"transfer.py")==prior["code"] and digest(pool)==prior["artifact"], "parent")
    api=transfer.load_api(replay,pool)
    require(api.libs==prior["libraries"],"ABI")
    fn=pair(paired)
    data,decisions={},[]
    for i,(name,*_) in enumerate(FILES):
        x,y,sizes,data[name]=source(root,i)
        b=sizes[-1]
        for seed in range(32):
            known=view(x[:b],y[:b],sizes,i,seed)
            for metric in (0,1):
                packed,counts,_=stats(api,known,metric)
                require(not counts[2].any(),"future row")
                masks,_=transfer.policies(api,packed[:2],counts[:2])
                p,q,u=[masks[transfer.ARMS.index(a)] for a in ("combined","pool","outer")]
                value=fn(p,q)
                both,either=value&FULL,value>>32
                tuned=fn(p,u)&FULL
                triple=fn(both,u)&FULL
                require((both,either,tuned,triple)==(p&q,p|q,p&u,p&q&u),"pair")
                decisions.append([0,p,q,u,both,either,tuned,triple])
    write(out,encode(decisions))
    return dict(sha=digest(out),code=digest(Path(__file__)),plan=digest(HERE/"VETO_PLAN.md"),
                source=data,parent=prior["code"],libs=api.libs,policy=ARMS,paired=digest(paired),
                assembly=digest(HERE/"paired_gate.hepta"),calls=api.calls,model_pairs=len(decisions)*3)


def score(api,raw,metric,masks):
    z,y,r,a,b=raw
    width=z.shape[1]//2
    ref=z[:r,:width]
    _,dist=neighbors(z[r:a,:width],ref,metric)
    center=int(np.sort(dist)[(a-r-1)//2])
    ix,radius=neighbors(z[b:,:width],ref,metric)
    cheap,number=vote(y[:r],ix)
    groups=[api.call("perceive",int(v),int(y[j]==p),int(d),center)
            for v,j,p,d in zip(number,ix[:,0],cheap,radius,strict=True)]
    suffix=z.shape[1]-width
    outcomes=[]
    for mask in masks:
        available=len(groups)*suffix
        orders=[]
        for j,g in enumerate(groups):
            size=api.call("read_gate",mask,g,suffix,available)
            require(size==suffix*(mask>>g&1),"grant")
            if size:
                orders.append(b+j)
                available-=size
        pred=cheap.copy()
        if orders:
            extra,_=neighbors(z[orders],z[:r],metric)
            pred[np.asarray(orders)-b]=vote(y[:r],extra)[0]
        hits=int((pred==y[b:]).sum())
        outcomes.append([hits,len(orders),16*hits-len(orders)])
    values=np.asarray(outcomes)
    require(np.array_equal(values[1]+values[2],values[4]+values[5]),"conservation")
    require(values[7,1]<=min(values[4,1],values[6,1])<=values[1,1]<=values[5,1],"inclusion")
    return values


def test(root,replay,masks,lock):
    api=Circuit(replay)
    frozen=json.loads(lock.read_bytes())
    require(frozen["sha"]==digest(masks) and frozen["libs"]==api.libs and
            frozen["parent"]==digest(HERE/"transfer.py") and frozen["code"]==digest(Path(__file__))
            and frozen["plan"]==digest(HERE/"VETO_PLAN.md"), "lock")
    choices=iter(json.loads(masks.read_bytes()))
    panels={}
    count=0
    for i,(name,*_) in enumerate(FILES):
        x,y,sizes,check=source(root,i)
        require(frozen["source"][name]==check,"partition")
        values=np.zeros((len(ARMS),3),dtype=np.int64)
        for seed in range(32):
            raw=view(x,y,sizes,i,seed)
            for metric in (0,1):
                values+=score(api,raw,metric,next(choices))
                count+=1
        panels[name]=dict(raw=dict(zip(ARMS,values.tolist(),strict=True)),rows=check["rows"][-1]*64)
    require(next(choices,None) is None,"mask count")
    result={}
    for arm in ARMS:
        record={}
        for base in ("combined","never"):
            deltas=[Fraction(m["raw"][arm][2]-m["raw"][base][2],m["rows"]) for m in panels.values()]
            wins=sum(d>0 for d in deltas)
            record[base]=dict(mean=float(sum(deltas)/len(deltas)),minimum=float(min(deltas)),
                              wins=wins,losses=sum(d<0 for d in deltas),
                              passes=wins>=5 and sum(deltas)>0 and min(deltas)>=Fraction(-1,50))
        record["total"]=[sum(m["raw"][arm][i] for m in panels.values()) for i in range(3)]
        result[arm]=record
    return dict(panels=panels,result=result,lock=digest(lock),tasks=count,calls=api.calls)


if __name__=="__main__":
    result={"fit":fit,"test":test}[sys.argv[1]](*map(Path,sys.argv[2:]))
    print(json.dumps(result,sort_keys=True,indent=2))
