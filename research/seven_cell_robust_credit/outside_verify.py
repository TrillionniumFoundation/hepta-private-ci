"""Standalone replay from source CSVs. Does not import the trainer, HIA or model files."""
from collections import Counter
import csv
from fractions import Fraction as R
from hashlib import sha256
import json
from pathlib import Path
import sys

U=16777216
P=2**32
ARMS=("last","smooth","ridge","season")
DISTRIBUTION={"Hourly":(414,48,24),"Weekly":(359,13,52)}
CANDIDATE="8ff2de916a557f1d848ec0c2d3b87e67a456ed523af4120d2674efc678c966e0"
HERE=Path(__file__).resolve().parent


def ensure(ok):
    if not ok:
        raise ArithmeticError("independent comparison failed")


def load(path,h):
    b=path.read_bytes()
    ensure(sha256(b).hexdigest()==h)
    return b


def read(path,h):
    data=csv.reader(load(path,h).decode("utf-8-sig").splitlines())
    next(data)
    return {s:[R(k) for k in v if k] for s,*v in data}


def clip(v,limit):
    return min(limit,max(v,-limit))


def halves(v):
    return int(R(v,2))


def limit_test(ols,base,n):
    """Prove a 5 percent reduction impossible, even allowing favorable truncation."""
    bound=R(19*base,20)
    gap=ols-bound-n
    return base==0 or gap>0 and gap*gap>4*n*bound


def capacity(pairs,d,base):
    xx=xz=zz=xy=zy=yy=gg=gy=0
    n=len(pairs)
    for x,z,y in pairs:
        xx+=x*x
        xz+=x*z
        zz+=z*z
        xy+=x*y
        zy+=z*y
        yy+=y*y
        g=x*d[0]+z*d[1]
        gg+=g*g
        gy+=g*y
    k=min(4096,max(0,R(P*gy,gg))) if gg else 0
    ray=yy+gg*R(k,P)**2-2*gy*R(k,P)
    det=xx*zz-xz*xz
    if det:
        plane=yy-R(zz*xy**2-2*xz*xy*zy+xx*zy**2,det)
    elif xx or zz:
        plane=yy-(R(xy*xy,xx) if xx else R(zy*zy,zz))
    else:
        plane=yy
    ensure(0<=plane<=ray<=yy)
    return limit_test(ray,base,n),limit_test(plane,base,n)


def replay(name,train,test,item,period,exact):
    train=train[-80:]
    mu=sum(train[:16])/16
    scale=max(abs(q-mu) for q in train[:16]) or R(1)
    raw=[round((q-mu)*4*U/scale) for q in train+test]
    v=[clip(x,8*U) for x in raw]
    z=4*U
    feats=[]
    for j in range(16,len(raw)-1):
        x=v[j]
        feat=(int(R(x,8)),int(R(z,8)))
        z=halves(x+z)
        feats.append((j,feat,z))
    d=[0,0]
    a,c=U**2//64,U**2//64
    b=e=f=0
    for j,(x,t),_ in feats[:31]:
        residual=v[j+1]-v[j]
        delta=int(R(residual,16))
        for h,w in enumerate([x,t]):
            d[h]+=round(R(round(R(w,2))*delta,U))
        a+=x*x
        c+=t*t
        b+=x*t
        e+=x*residual
        f+=t*residual
    d=[clip(y,U) for y in d]
    def g(x,t):
        return d[0]*x+d[1]*t
    sy=sum((v[j+1]-v[j])*g(*phi) for j,phi,_ in feats[:31])
    ss=sum(g(*phi)**2 for _,phi,_ in feats[:31])
    k=max(0,min(4096,round(R(P*sy,ss)))) if ss else 0
    def estimate(j,x,t,z):
        factor=g(x,t)
        ridge=int(R((e*c-f*b)*x+(f*a-e*b)*t,a*c-b*b))
        return dict(last=raw[j],smooth=z,ridge=raw[j]+ridge,season=raw[j+1-period] if j+1>=period else raw[j],
                    routed=raw[j]+int(R(k*factor,P)),full=raw[j]+int(R(4096*factor,P)),
                    precise=raw[j]+int(R(exact[0]*factor,P)))
    loss=Counter()
    common=Counter()
    pairs=[]
    for j,(x,t),z in feats[31:63]:
        pairs.append((x,t,raw[j+1]-raw[j]))
        for m,p in estimate(j,x,t,z).items():
            err=(p-raw[j+1])**2
            loss[m]+=err
            if j+1>=period:
                common[m]+=err
    def select(record):
        best=min(ARMS,key=lambda m:record[m])
        adopt=record[best]>0 and record["routed"]<=R(19*record[best],20)
        return best,adopt
    base,use=select(loss)
    alt,sw=select(common)
    ensure((base,use,sw)==(item["base"],item["adopt"],item["common_adopt"]))
    ensure(exact[1]==(loss[base]>0 and 20*loss["precise"]<=19*loss[base]))
    bank=loss[base]
    revenue=Counter()
    digest=sha256()
    nclip=changes=0
    for j,(x,t),z in feats[63:]:
        preds=estimate(j,x,t,z)
        preds.update(bank=preds[base],policy=preds["routed" if use else base],
                     common_bank=preds[alt],common=preds["routed" if sw else alt],
                     exact=preds["precise" if exact[1] else base])
        del preds["precise"]
        digest.update((json.dumps(preds,separators=(",",":"),sort_keys=True)+"\n").encode())
        nclip+=int(raw[j+1]!=v[j+1])
        changes+=int(preds["bank"]!=preds["policy"])
        for m,p in preds.items():
            revenue[m]+=(p-raw[j+1])**2
    norm=sum((raw[j+1]-raw[j])**2 for j in range(79)) or 79*(4*U)**2
    ensure((dict(revenue),digest.hexdigest(),norm,nclip,changes,len(test))==
           (item["sums"],item["forecast"],item["denom"],item["clipped"],item["changed"],item["targets"]))
    cannot_ray,cannot_plane=capacity(pairs,d,bank)
    ensure(not use or not cannot_ray)
    return dict(adopt=use,ray_excluded=cannot_ray,plane_excluded=cannot_plane,
                strict_win=loss["routed"]<bank,exact_moved=k!=exact[0],adopted_moved=use and k!=exact[0],
                b_too_small=0<bank-loss["routed"]<R(bank,20),
                via_precise=loss["precise"]<bank,
                better_test=revenue["routed"]<revenue["bank"],
                missed_better=not use and revenue["routed"]<revenue["bank"],
                adopted_loser=use and revenue["routed"]>revenue["bank"])


def verify(training,testing,detail,alternative):
    record=json.loads(load(HERE/"outside_score.json",CANDIDATE))
    table=json.loads(load(detail,record["details"]))
    lock=json.loads(load(HERE/"outside_lock.json",record["fit"]))
    exact=json.loads(load(alternative,json.loads((HERE/"outside_radius.json").read_bytes())["selection"]))
    totals={}
    for g,(count,horizon,period) in DISTRIBUTION.items():
        originals=read(training/(g+".csv"),lock["groups"][g]["raw"])
        withheld=read(testing/(g+".csv"),record["inputs"][g])
        ensure(len(originals)==len(withheld)==count and set(originals)==set(withheld))
        hits=Counter()
        for name,series in originals.items():
            ensure(len(series)>=80 and len(withheld[name])==horizon)
            hits.update(replay(name,series,withheld[name],table[name],period,exact[name]))
        totals[g]={k:int(v) for k,v in hits.items()}
    ensure(len(table)==len(exact)==773)
    return dict(sources=773,predictions=24539,checked_arms=11,matched=True,capacity=totals,
                primary=CANDIDATE,third_party=False,code=sha256(Path(__file__).read_bytes()).hexdigest())


if __name__=="__main__":
    print(json.dumps(verify(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
