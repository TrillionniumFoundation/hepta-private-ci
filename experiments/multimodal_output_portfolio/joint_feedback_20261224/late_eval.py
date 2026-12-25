"""Transfer frozen gates, evaluate unchanged actors and matched exchanges."""
from pathlib import Path
import time
import resource

def usage(where):
    print(where, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, flush=True)
import os

import demand_eval as old
import demand_plans as legacy
from late_plans import (FITS, ACTS, PRICES, prepare, outcomes, check_sources, read, digest,
                        dump, require, np, encode, both_prices)
from demand_eval import (root, lookup, scores, Price, weights, panels, NAMES, person,
                         reduce_prices, FIELDS)

M = len(FITS)
INDEX = np.arange(M).reshape(3,2,2,2)
MOTION = INDEX[:,:,1].ravel()
ALL = INDEX[:,:,0].ravel()
BALANCED = INDEX[:,:,0].ravel()
HIGH = np.arange(24,36)


def apply(record, s, table):
    links, missing = lookup(record["codes"],s.codes)
    def transfer(code,k,fill):
        n = len(record["codes"][k])
        x = np.unpackbits(np.frombuffer(bytes.fromhex(code),np.uint8).reshape(M,-1),axis=1,count=n).astype(bool)
        require(encode(x)==code,"gate")
        ids = [-1 if i is None else i for i in links[k]]
        return np.column_stack((x,np.full(M,fill)))[:,ids]
    yes = np.ones((M,len(links[0])),bool)
    use = np.ones((M,len(links[1])),bool)
    rules = []
    for price in PRICES:
        row = record[table][str(price)]
        static = np.unpackbits(np.frombuffer(bytes.fromhex(row["static"]["pay"]),np.uint8).reshape(M,-1),
                               axis=1,count=len(record["codes"][0])).astype(bool)
        require(np.all(static == static[:,:1]),"fixed")
        pay = lambda key: transfer(row[key]["pay"],0,False)
        rules.append(dict(decline=(~yes,~use),send=(yes,use),static=(yes&static[:,:1],use),
                          buy=(pay("buy"),use),optional=(pay("optional"),transfer(row["optional"]["send"],1,True))))
    return rules,list(map(len,missing))


def initialize():
    policies = read("late-plans.json")
    prev = read("demand-plans.json")
    check_sources(policies)
    check_sources(prev)
    require([list(x) for x in FITS] == policies["fits"] and policies["codes"] == prev["codes"],"freeze")
    import base64
    import hashlib
    import lzma
    import runpy
    from late import torch, DIGEST
    torch.set_num_threads(1)
    folder = Path(os.environ["GRID_ROOT"])
    programs, states = [], []
    for name in ("late","demand","motion"):
        model = read(name+"-training.json")
        version = read(name+"-source.json")
        check_sources(version)
        code = folder/(name+"_public.py")
        path = folder/(name+"-weights.pt")
        require(digest(code) == version["program"] and digest(path) == model["checkpoint"],"bound")
        body = runpy.run_path(str(code))
        data = lzma.decompress(base64.b64decode(body["PUBLIC_NUMBERS"], validate=True))
        require(hashlib.sha256(data).hexdigest() == DIGEST == version["array"],"same data")
        programs.append(body)
        states.append(torch.load(path, weights_only=True, map_location="cpu"))
    train = np.frombuffer(data,np.uint8).reshape(22,-1).T[:7680].copy()
    net,arch = programs[:2]
    state,previous = states[0],tuple(states[1:])
    return net,train,state,arch,previous,policies,prev


def arrays(units,raw):
    net,train,state,arch,previous,policies,prev = units
    s,y,b,e,c,d = outcomes(net,train,state,raw)
    x,p,*_ = legacy.outcomes(arch,train,previous,raw)
    require(s.codes == x.codes and np.array_equal(s.bit,x.bit) and
            all(np.array_equal(q,v) for q,v in zip(s.g+s.r,x.g+x.r)),"same histories")
    on,missing = apply(policies,s,"plans")
    off,lost = apply(policies,s,"matched")
    others,m0 = old.apply(prev,s)
    require(missing == lost == m0,"same fallback set")
    return s,y,b,p,e,c,d,on,off,others,missing


def optional(price, rules):
    return np.stack([price.reprice("gate",*r["optional"],price.choices(f/256.))
                     for f,r in zip(PRICES,rules)])


def values(a,w,detail=False):
    s,y,b,p,e,c,d,on,off,others,_ = a
    actual = scores(Price(s,y,w,"recursive"),on)
    blank = Price(s,b,w,"recursive")
    avg = {k:root(v) for k,v in actual.items()}
    avg.update(same=root(optional(blank,on)),matched=root(optional(blank,off)),
               previous=root(optional(Price(s,p,w,"recursive"),others)))
    if not detail:
        return avg
    report = {k:[] for k in ACTS}
    for j,(f,row) in enumerate(zip(PRICES,on)):
        for k,(buy,send) in row.items():
            pay = buy[:,s.g[2]]
            use = pay&send[:,s.r[2]]
            errors = np.einsum("mij,i->mj",np.where(use[:,:,None],e[1],e[0]),w)
            due = pay@w
            report[k].append(np.column_stack((actual[k][j],due,use@w,(use&d)@w,due*f/512.,c@w,errors)))
    full = {k:np.stack(v) for k,v in report.items()}
    pooled = {k:reduce_prices(x) for k,x in full.items()}
    require(all(np.array_equal(avg[k],v[:,0]) for k,v in pooled.items()),"price averaging")
    return avg,full,pooled


def deltas(r):
    y = r["optional"]
    z = y[...,MOTION].reshape(*y.shape[:-1],3,2,2)
    q = y[...,ALL].reshape(z.shape)
    a = r["previous"]
    select = lambda x:x[...,MOTION].reshape(z.shape)
    flat = lambda x:x.mean(axis=(-3,-2,-1))
    delta = z-q
    return dict(motion_all=flat(delta), motion_balanced=flat(z-a[...,BALANCED].reshape(z.shape)),
                motion_always=flat(z-a[...,HIGH].reshape(z.shape)), paired_motion=(z[...,1,:]-z[...,0,:]).mean((-2,-1)),
                recursive_motion=(z[...,1]-z[...,0]).mean((-2,-1)),
                interaction=(delta[...,1,:]-delta[...,0,:]).mean((-2,-1)),
                **{"motion_"+k:flat(z-select(r[k])) for k in ("same","matched","static","buy","decline","send")})


def panel(units,raw,ids,key):
    w,individual = weights(ids)
    a = arrays(units,raw)
    usage("paired")
    avg,full,pooled = values(a,w,True)
    usage("aggregate")
    ref = read("demand-"+key+".json")
    error = float(np.max(abs(avg["previous"]-np.asarray(ref["pooled"]["optional"])[:,0])))
    require(error < 2.e-12 and ref["missing"]==a[-1],"legacy replay")
    if key=="train":
        for j,f in enumerate(PRICES):
            for k in ACTS:
                h = units[-2]["plans"][str(f)][k]["ce"]
                require(np.max(abs(full[k][j,1::2,0]-h[1::2]))<2.e-12,"original price")
    people = [values(a,q) for q in individual]
    usage("within person")
    grouped = {k:np.stack([v[k] for v in people]) for k in avg}
    cov = deltas(grouped)
    return dict(n=len(ids), groups=len(people), panel=key, missing=a[-1], fields=FIELDS,
                check=error, values={k:v.tolist() for k,v in full.items()},
                pooled={k:v.tolist() for k,v in pooled.items()}, prices={k:v.tolist() for k,v in avg.items()},
                contrasts=deltas(avg), individual={k:person(v) for k,v in cov.items()})


def run():
    start = time.monotonic()
    files = ("late_eval.py","late_plans.py","late-plans.json","demand-plans.json","demand_eval.py",
             "grid_stream.py","tree_policy_eval.py","tree_exit_eval.py","optional_motion.py",
             *["demand-"+k+".json" for k in NAMES])
    sources = {k:digest(k) for k in files}
    units = initialize()
    usage("weights")
    split = panels(Path(os.environ["GRID_ROOT"]))
    usage("split")
    require(np.array_equal(units[1],split["train"][0]),"public numbers")
    for k in NAMES:
        dest = Path("late-"+k+".json")
        require(not dest.exists(),"new")
        result = panel(units,*split[k],k)
        require(all(digest(f)==v for f,v in sources.items()),"frozen")
        dump(dest,dict(sources=sources,**result))
        print(k,result["check"],result["contrasts"],round(time.monotonic()-start,2),flush=True)


if __name__ == "__main__":
    run()
