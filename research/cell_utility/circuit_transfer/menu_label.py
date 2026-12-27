"""Label budgets on public translations with exact owner-local integer statistics."""
from pathlib import Path
import sys
import os
import numpy as np
import menu as m
import menu_value as v

check = m.check
L = range(4)
D = 64
TRI = np.triu_indices(D)
T = len(TRI[0])
LEVELS = ("none","pick","four","quarter")
TEACH = ("none","whole","all","selected")
EXITS = (-1,0,1,2,3)


def block(x,y,cat,a,b,weight):
    check(np.all(~b|a))
    y1 = np.eye(18,dtype=np.int64)[cat[y[a]]]
    y2 = np.eye(60,dtype=np.int64)[y[b]]
    u1,u2 = x[a],x[b]
    g1 = u1.T@(u1*weight[a,None])
    g2 = u2.T@(u2*weight[b,None])
    h1 = u1.T@(y1*weight[a,None])
    h2 = u2.T@(y2*weight[b,None])
    same = np.array_equal(g1,g2)
    parts = [g1[TRI],h1.ravel(),h2.ravel()]
    if not same:
        parts.append(g2[TRI])
    payload = np.concatenate(parts)
    check(abs(payload).max()<2**31)
    return bytes([int(same)])+payload.astype("<i4").tobytes()


def decode(packet):
    check(len(packet)>=1 and packet[0] in [0,1])
    check(len(packet)==1+4*((2-packet[0])*T+D*78))
    data = np.frombuffer(packet,dtype="<i4",offset=1).astype(np.int64)
    def sym(p):
        g = np.zeros((D,D),dtype=np.int64)
        g[TRI] = p
        g[(TRI[1],TRI[0])] = p
        return g
    return (sym(data[:T]),data[T:T+D*18].reshape(D,18),
            sym(data[:T] if packet[0] else data[-T:]),data[T+D*18:T+D*78].reshape(D,60))


def solve(blocks,case):
    combined = [sum(z[k] for j,z in enumerate(blocks) if (case>>j)&1) for k in range(4)]
    return [np.linalg.solve(gram/(4*31**2)+4*np.eye(D),right/(4*31))
            for gram,right in [combined[:2],combined[2:]]]


def refit(x,y,cat,first,second,weight):
    def rows(mask,labels,n):
        u = x[mask]/31
        w = weight[mask,None]/4
        return np.linalg.solve(4*np.eye(D)+u.T@(w*u),u.T@(w*np.eye(n)[labels[mask]]))
    return [rows(first,cat[y],18),rows(second,y,60)]


def setup(data):
    p = data["massive_panel"]
    ids,langs,y = m.layout(p)
    cat = np.array(p["owners"])
    groups,_,_,_,_,_,_,ok,_,domains,_ = v.b.prepare(data)
    xfull,prop = m.teacher(data,"m",[np.flatnonzero(cat==d) for d in range(18)])
    _,prop2 = m.teacher(data,"s",[np.flatnonzero(cat==d) for d in range(18)])
    extra = (cat[prop[1][:m.N]]==domains)|(cat[prop2[1][:m.N]]==domains)
    queries = [(i,g) for rows in groups for i,g,*_ in rows]
    saved = y[:m.DEV].copy()
    saved[np.flatnonzero(~ok)] = 0
    scores,_ = v.estimate(xfull[:m.DEV],saved,cat,ok,queries,False)
    allow = ok.copy()
    for rows in groups:
        calls = v.received(rows,32,"dev",scores["dev"],lambda i,g:bool(domains[i]==g))
        for i,g,hit in calls:
            allow[i] |= bool(hit)
    check(ok.sum()==55 and extra.sum()==108 and allow.sum()==67 and np.all(~allow|extra))
    check(np.array_equal(ids[m.N:m.DEV].reshape(-1,4),np.tile(ids[m.N:m.DEV:4,None],(1,4))))
    return ids,langs,y,cat,xfull,ok,extra,allow


def design(ids,lang,ok,extra,allow,level,arm,teach_intent):
    n = m.DEV
    first,final = np.zeros(n,dtype=bool),np.zeros(n,dtype=bool)
    weight = np.full(n,4,dtype=np.int64)
    if arm!="none":
        first[:m.N] = dict(whole=ok,all=extra,selected=allow)[arm]
        final[:m.N] = ok
    if level!="none":
        first[m.N:] = True
        if level=="pick":
            first[m.N:] &= (ids[m.N:n]%4==lang[m.N:n])
        if teach_intent:
            final[m.N:] = first[m.N:]
        if level=="quarter":
            weight[m.N:] = 1
    return first,final,weight


def run_case(feat,targets,cat,peers,at,first,final,weight,cases):
    q = np.rint(feat[:m.DEV]*31).astype(np.int64)
    check(abs(q).max()<=124 and np.allclose(q/31,feat[:m.DEV]))
    packs = [block(q,targets,cat,first&(peers==k),final&(peers==k),weight) for k in L]
    tables = [decode(p) for p in packs]
    result = {}
    maxerr = 0.
    for c in cases:
        use = ((1<<peers)&c)>0
        w = solve(tables,c)
        verify = refit(q,targets,cat,first&use,final&use,weight)
        maxerr = max(maxerr,max(float(np.abs(a-b).max()) for a,b in zip(w,verify,strict=True)))
        check(maxerr<1e-10)
        def infer(params):
            t,u = (feat[at]@j for j in params)
            return np.stack([m.compose(t,u,cat),m.top(u)])
        a = infer(w)
        check(np.array_equal(a,infer(verify)))
        result[c] = a
    return result,maxerr,list(map(len,packs))


def report(root,seal=None):
    ids,lang,y,cat,feat,ok,extra,allow = setup(m.documents(root))
    train = slice(0,m.DEV)
    test = slice(m.DEV,None)
    loc = np.where(lang[test]<4,lang[test],ids[test]%4)
    inputs,actions = {},{}
    checks = 0
    err = 0.
    for level in LEVELS:
        for arm in TEACH:
            if level=="none" and arm=="none":
                continue
            for include in [True,False]:
                if not include and (arm=="none" or level=="none"):
                    continue
                name = level+"_"+arm+("" if include else "_domain")
                a,b,wt = design(ids,lang,ok,extra,allow,level,arm,include)
                cases = (1,2,4,8,7,11,13,14,15) if name=="four_whole" else (15,)
                fits,loss,packs = run_case(feat,y[train],cat,lang[train],test,a,b,wt,cases)
                checks += len(cases)
                err = max(err,loss)
                inputs[name] = dict(domain=int(sum(a)),intent=int(sum(b)),bytes=packs)
                actions[name],actions[name+"_flat"] = fits[15]
                if name=="four_whole":
                    for drop in EXITS:
                        z = np.empty_like(loc)
                        for k in L:
                            keep = 15 if drop<0 or k==drop else 15^(1<<drop)
                            z[loc==k] = fits[keep][0,loc==k]
                        actions["out"+str(drop)] = z
                    actions["local"] = np.choose(loc,[fits[1<<k][0] for k in L])
    payload = {k:r.tolist() for k,r in actions.items()}
    stamp = m.digest(payload)
    if seal:
        with seal.open("xb") as file:
            file.write(m.encode(payload))
            file.flush()
            os.fsync(file.fileno())
    truth = y[test]
    local = actions["local"]==truth
    new = lang[test]>=4
    result = {}
    principal = actions["four_whole"]==truth
    for name,action in actions.items():
        hit = action==truth
        diff = hit.astype(int)-local
        by_language = [int(hit[lang[test]==k].sum()) for k in range(10)]
        result[name] = dict(new=int(hit[new].sum()),seen=int(hit[~new].sum()),total=int(hit.sum()),each=by_language,
            receivers=[int(diff[loc==k].sum()) for k in L],new_receivers=[int(diff[new&(loc==k)].sum()) for k in L],
            gained=int((principal&~hit&new).sum()),lost=int((~principal&hit&new).sum()))
    check(result["none_selected"]["new"]==254 and result["none_whole"]["new"]==211)
    check(result["none_all"]["new"]==248 and result["out-1"]==result["four_whole"])
    baseline = result["none_selected"]
    system = result["four_whole"]
    passes = system["new"]>baseline["new"] and all(a>=b for a,b in zip(system["each"][4:],baseline["each"][4:],strict=True))
    robust = all(min(result["out"+str(d)]["receivers"])>=0 and
                 result["out"+str(d)]["total"]>result["local"]["total"] for d in EXITS)
    return dict(receipt=stamp,inputs=inputs,results=result,checks=checks,
        compared=checks*2*len(truth),max_error=err,beats_screen=passes,robust=robust,
        teacher=system["new"]>result["four_none"]["new"],production=False,settlement=False)


if __name__=="__main__":
    print(m.encode(report(*map(Path,sys.argv[1:]))).decode())
