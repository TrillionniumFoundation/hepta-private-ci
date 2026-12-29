"""Single- and multi-visible transfer at a fixed, identical ridge objective."""
from hashlib import sha256
import inspect
import json
from pathlib import Path
import sys
import tarfile
from time import perf_counter_ns as tick

import numpy as np
import torch
import joint_transfer as jt
import e2_cache as base

PLAN = "5940b72f997559f6e504a053b4cd88d3aba1624c"
HOLD = {"calendar","music","transport","weather"}
LAMBDA = .001
EPS = 1e-10
SEEDS = (2801,2802,2803)
SIZES = (16,64,256)
need = jt.require


def sha(raw):
    return sha256(raw).hexdigest()


def digest(x):
    return sha(x.detach().contiguous().numpy().astype("<f8").tobytes())


def package(obj):
    return (json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def inputs(archive):
    need(jt.digest(jt.__file__)=="dac7afe166edcbcfe47307e5d9f2da4c6c14926a7145df70fd0401e6a766d6ee","joint")
    need(jt.digest(base.__file__)=="f16f31e0a43c5135cd422dcf5a92374ea5f71346574db48bf7d681015621d4c0","loader")
    jt.verify(json.loads(Path(jt.__file__).with_name("QUALIFICATION.json").read_bytes()))
    for obj,pin in base.PINS.items():
        need(jt.digest(inspect.getfile(obj))==pin,"pinned dependencies")
    need(jt.digest(archive)==base.ARCHIVE,"archive")
    rows = {}
    with tarfile.open(archive,"r:gz") as source:
        for j,locale in enumerate(base.LANG):
            selected = set()
            for line in source.extractfile("1.0/data/"+locale+".jsonl"):
                v = json.loads(line)
                part = v["partition"]
                if part not in ("train","dev"):
                    continue
                i = int(v["id"])
                need(v["locale"]==locale and i not in selected,"row")
                selected.add(i)
                a,b,z = rows.setdefault(i,(part,v["scenario"],[]))
                need((a,b,len(z))==(part,v["scenario"],j),"alignment")
                z.append(base.normalize(v["utt"]))
            need(selected==set(rows),"all locales")
    old = set(sum(base.choose(rows),[]))
    used = {s for i in old for s in rows[i][2]}
    occupied = set(old)
    order = sorted(rows,key=lambda i:(sha(f"joint-readout-match-528c/{i}".encode()),i))
    lists,meta = [],[]
    for part,shift,n in [("train",False,256),("dev",False,128),("dev",True,128)]:
        ids = []
        for i in order:
            p,c,seq = rows[i]
            if p!=part or (c in HOLD)!=shift or min(map(len,seq))<16:
                continue
            if i in occupied or used.intersection(seq):
                continue
            occupied.add(i)
            used.update(seq)
            ids.append(i)
            if len(ids)==n:
                break
        need(len(ids)==n,"scenario size")
        x = torch.tensor(np.array([[base.vector(s) for s in rows[i][2]] for i in ids]),dtype=torch.double)
        need(x.shape==(n,4,30),"columns")
        lists.append(x)
        meta.append(dict(part=part,shift=shift,count=n,ids=sha(package(ids)),features=digest(x),
                         scenarios={c:sum(rows[i][1]==c for i in ids)
                                    for c in sorted({rows[i][1] for i in ids})}))
    need(len(occupied)==608 and len(old)==96,"ID overlap")
    return lists,meta


def standardize(groups,n):
    raw = groups[0][:n]
    center = raw.mean(0,keepdim=True)
    scale = ((raw-center)**2).mean((0,2),keepdim=True).sqrt()
    need(bool((scale>0).all()),"scale")
    return [(x-center)/scale for x in [raw,*groups[1:]]]


def dot(a,b):
    return (a*b).sum()


def value(x,y,w):
    return ((x.bmm(w)-y).square().sum()/x.shape[1]+LAMBDA*w.square().sum())/2


def normal(x,y):
    n = x.shape[1]
    return x.transpose(1,2).bmm(y)/n


def residual(x,y,w):
    return normal(x,x.bmm(w)-y)+LAMBDA*w


def direct(x,y,limit):
    gram = normal(x,x)
    gram.diagonal(dim1=1,dim2=2).add_(LAMBDA)
    w = torch.linalg.solve(gram,normal(x,y))
    error = float(residual(x,y,w).norm())
    return w,dict(updates=1,error=error,converged=error<=limit)


def reverse(x,y,limit):
    # The only gradient used to choose each direction comes from autograd.
    # The exact quadratic line search uses X times the direction.
    w = x.new_zeros((x.size(0),x.size(2),y.size(2)))
    prev = direction = None
    for j in range(161):
        w.requires_grad_(True)
        grad, = torch.autograd.grad(value(x,y,w),w)
        w = w.detach()
        gg = dot(grad,grad)
        error = float(gg.sqrt())
        if j==160 or error<=limit:
            return w,dict(updates=j,error=error,converged=error<=limit)
        direction = -grad if j==0 else -grad+(gg/prev)*direction
        curvature = x.bmm(direction).square().sum()/x.shape[1]+LAMBDA*dot(direction,direction)
        need(float(curvature)>0,"positive direction curvature")
        w = w-direction*(dot(grad,direction)/curvature)
        prev = gg


def reduce_qr(x,y,carry):
    q,r = torch.linalg.qr(x,mode="reduced")
    g = q.transpose(1,2).bmm(y)
    return r,g,carry+(y-q.bmm(g)).square().sum()


def aggregate(parts):
    while len(parts)>1:
        pending = []
        for j in range(0,len(parts),2):
            if j+1<len(parts):
                (a,b,c),(u,v,w) = parts[j:j+2]
                pending.append(reduce_qr(torch.cat((a,u),1),torch.cat((b,v),1),c+w))
            else:
                pending.append(parts[j])
        parts = pending
    return parts[0]


def qr_check(x,y,n):
    # Shard by original input identifier, never by its visible locale.
    shard = (torch.arange(x.size(1))//4)%4
    leaves = [reduce_qr(x[:,shard==i],y[:,shard==i],0.) for i in range(4)]
    def evaluate(order):
        r,g,c = aggregate([leaves[i] for i in order])
        mask = sum((shard==i).int() for i in order)>0
        xx,yy = x[:,mask],y[:,mask]
        count = xx.size(1)
        eye = torch.eye(x.size(2),dtype=x.dtype).expand(x.size(0),-1,-1)
        rr,gg,_ = reduce_qr(torch.cat((r,eye*(count*LAMBDA)**.5),1),
                            torch.cat((g,g.new_zeros((*r.shape[:1],eye.size(1),g.size(2)))),1),0.)
        w = torch.linalg.solve_triangular(rr,gg,upper=True)
        ref = jt.ridge(xx,yy)
        delta = float((w-ref).abs().max())
        fit = float((xx.bmm(w)-xx.bmm(ref)).abs().max())
        errors = []
        for v in (w,ref,torch.zeros_like(w),torch.ones_like(w)):
            reduced = (((r.bmm(v)-g)**2).sum()+c)/count+LAMBDA*v.square().sum()
            errors.append(float((value(xx,yy,v)-reduced/2).abs()))
        grad = float(residual(xx,yy,w).norm())
        need(delta<1e-8 and fit<1e-8 and max(errors)<1e-9 and
             grad<=EPS*max(1.,float(normal(xx,yy).norm())),"QR")
        return w,dict(rows=count,residual=float(c),weight_error=delta,fit_error=fit,
                      objective_error=max(errors),gradient=grad)
    need(x.size(1)==4*n,"shape")
    w,a = evaluate([0,1,2,3])
    _,b = evaluate([1,2,3])
    z,c = evaluate([1,2,3,0])
    need(float((w-z).abs().max())<1e-8,"rejoin")
    return dict(full=a,removed=b,rejoined=c,max_rejoin_difference=float((w-z).abs().max()))


@torch.no_grad()
def features(model,train):
    return jt.extend(model(*train).states[:,-1].flatten(2)).transpose(0,1)


def training(model,train):
    y = train[0].transpose(0,1)
    records = {"direct":[],"reverse":[]}
    data = {}
    # Both routes start with exactly the same frozen graph. Readout assignment
    # cannot feed into the feature graph; check its replay deterministically.
    original = features(model,train)
    for repeat in range(-1,6):
        order = (("direct",direct),("reverse",reverse))
        if repeat%2:
            order = order[::-1]
        for name,fn in order:
            before = tick()
            x = features(model,train)
            ready = tick()
            limit = EPS*max(1.,float(normal(x,y).norm()))
            w,summary = fn(x,y,limit)
            solved = tick()
            base.assign(model,w)
            end = tick()
            need(torch.equal(x,original),"frozen design")
            err = float(residual(x,y,w).norm())
            need(abs(err-summary["error"])<limit/100,"gradient observation")
            if name in data:
                need(torch.equal(data[name][0],w),"repeat solution")
            data[name] = (w,dict(**summary,limit=limit,gradient=err,
                                objective=float(value(x,y,w)),digest=digest(w)))
            if repeat>=0:
                records[name].append([ready-before,solved-ready,end-solved,end-before])
    a,b = (data[k][0] for k in ("direct","reverse"))
    base.assign(model,a)
    with torch.no_grad():
        pred = model(*train).predictions
        need(float((pred-x.bmm(a).transpose(0,1)).abs().max())<1e-10,"assignment")
    diff = dict(weight=float((a-b).abs().max()),pred=float(x.bmm(a-b).abs().max()),
                objective=abs(float(value(x,y,a)-value(x,y,b))))
    return dict(direct=data["direct"][1],reverse=data["reverse"][1],diff=diff,ns=records,
                qr=qr_check(x,y,len(y[0])//4),design=digest(x)),a,b


def raw_columns(z,key):
    if key=="length":
        return z[...,-1:]
    if key=="no_length":
        return z[...,:-1]
    need(key=="pair","feature key")
    return z


def controls(a,train):
    # Four separate visible-source fits, each mapping to all four outputs.
    target = a.flatten(1)[None].expand(4,-1,-1)
    raw = {k:jt.ridge(jt.extend(raw_columns(a.transpose(0,1),k)),target)
           for k in ("length","no_length","pair")}
    linear = jt.ridge(jt.linear_inputs(*train),train[0].transpose(0,1))
    return raw,linear


def masks():
    return torch.tensor([[bool(i>>j&1) for j in range(4)] for i in range(1,15)],
                        dtype=torch.bool)


@torch.no_grad()
def predict(model,ab,raw,linear,visible,mask):
    a,b = ab
    x = features(model,(visible,mask))
    direct = x.bmm(a).transpose(0,1)
    reverse = x.bmm(b).transpose(0,1)
    features0 = torch.where(mask[...,None],visible,0)
    weights = mask.double()/mask.sum(1,keepdim=True)
    # Only execute a single-source pass for each actually observed source.
    case,source = torch.where(mask)
    single = torch.eye(4,dtype=torch.bool)[source]
    one = model(features0[case],single).predictions
    pooled = torch.zeros_like(visible)
    pooled.index_add_(0,case,one*weights[case,source,None,None])
    out = dict(edit=direct,reverse=reverse,composed=pooled,zero=torch.zeros_like(direct),
               linear=jt.linear_inputs(visible,mask).bmm(linear).transpose(0,1))
    for key,w in raw.items():
        v = jt.extend(raw_columns(features0.transpose(0,1),key)).bmm(w).transpose(0,1)
        out[key] = (weights[...,None]*v).sum(1).view_as(visible)
    return out


@torch.no_grad()
def evaluate(model,ab,raw,linear,z):
    # Concatenate predictions for a fixed mask order. Chunk by original ID.
    visible = masks()
    totals,entries = {},[]
    for rows in z.split(16):
        data = rows.repeat_interleave(14,0)
        mask = visible.repeat(len(rows),1)
        normal_prediction = predict(model,ab,raw,linear,data,mask)
        mirror = predict(model,ab,raw,linear,torch.where(mask[...,None],data,-data),mask)
        hidden = ~mask
        for name,p in normal_prediction.items():
            need(torch.equal(p,mirror[name]) and torch.isfinite(p).all(),"observable "+name)
            loss = ((p-data).square().mean(-1)*hidden).sum(1)/hidden.sum(1)
            totals.setdefault(name,[]).append(loss.reshape(-1,14))
        entries.append((normal_prediction["edit"]-normal_prediction["reverse"]).abs().max())
    result = {}
    for name,v in totals.items():
        loss = torch.cat(v)
        need(loss.shape==(len(z),14),"mask panel")
        per = loss.mean(0)
        result[name] = [float(y) for y in per]
    return dict(mse=result,cases=len(z),mask_ids=list(range(1,15)),
                max_prediction_delta=float(torch.stack(entries).max()))


def run(archive):
    groups,meta = inputs(archive)
    rows = []
    for n in SIZES:
        a,same,held = standardize(groups,n)
        train = jt.expand(a,(1,))
        raw,linear = controls(a,train)
        for seed in SEEDS:
            model = jt.net.JointClockPortfolio(30,width=6,horizon=4,seed=seed).double()
            fit,w,v = training(model,train)
            test = {k:evaluate(model,(w,v),raw,linear,t) for k,t in (("shared",same),("excluded",held))}
            rows.append(dict(n=n,seed=seed,fit=fit,dev=test))
            print("completed",n,seed,fit["reverse"]["updates"],fit["reverse"]["converged"],flush=True)
    return dict(schema="hepta.clock.readout.matched.v1",plan=PLAN,
                source=jt.digest(__file__),torch=str(torch.__version__),numpy=np.__version__,
                archive=base.ARCHIVE,meta=meta,runs=rows,active=False,settlement=False)


if __name__=="__main__":
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    archive,dest = map(Path,sys.argv[1:])
    output = run(archive)
    with dest.open("xb") as f:
        f.write(package(output))
