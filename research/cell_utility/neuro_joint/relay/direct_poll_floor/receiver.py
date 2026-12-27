from fractions import Fraction as F
from itertools import permutations
from prefix import root
from ..direct_poll_joint.coupling import PRICE,SLOT,prepare,summarize,placement,feed,build,solve,DELAYS
from ..direct_repeated.study import check
from .compact import encode,evaluate,deployment
from .simplex import certificate,dot


def fixed(tape,limit):
    for op,options,reply in tape:
        if limit<=op[1]:
            gain,b,r,m = options[0]
            break
        if reply is None or op[0]=="assign" and limit==op[1]+1:
            gain,b,r,m = options[-1]
            break
    else:
        raise ValueError("unclosed")
    check(m<=limit,"fixed cut")
    return gain-PRICE*(b+r)


def answer(streams,law,reverse=False):
    worlds = [(w,t) for w,paths in zip(law,streams,strict=True) for t in paths]
    start,nodes,_ = build(worlds[::-1] if reverse else worlds)
    amount = solve(start,nodes,PRICE,None)
    table = encode(start)
    gains,walks = [],[]
    for traces in streams:
        outcomes = [evaluate(table,t,PRICE) for t in traces]
        gains.append(F(sum(v for v,c,r in outcomes),len(traces)))
        walks += [(c,r) for v,c,r in outcomes]
    check(dot(gains,law)*len(streams[0])==amount,"decoded value")
    return gains,table,dict(calls=sum(c for c,r in walks),observations=sum(r for c,r in walks),
                            longest=max(c for c,r in walks),paths=len(walks))


def endpoints(streams,table,cost):
    return [F(sum(evaluate(table,t,PRICE)[0] for t in traces),len(traces))-cost
            for traces in streams]


def sufficient(margin,packet):
    # Strictly recover the distribution cost in expected comparison, not a cash-flow test.
    return None if margin<=0 else max(1,int(PRICE*packet//margin)+1)


def robust(streams,cost,local,constant,source,control,reverse):
    count = len(streams)
    calls = {}
    def oracle(law):
        gains,table,stats = answer(streams,law,reverse)
        calls[table] = stats
        return [g-local-cost for g in gains],table
    bound,law,proof,steps = certificate(count,oracle)
    best = steps[0][1]
    out = dict(bound=bound,law=law,history=steps,shared=best,shared_fixed=best+local-constant,
               shared_start=best+source,independent=-cost,independent_fixed=local-constant-cost,
               independent_start=source-cost)
    if not proof:
        check(bound==1 and best<=0,"no positive shared law")
        return out
    total = sum(c for c,a,t in proof)
    bundle = deployment(proof)
    costs = bundle["size"],bundle["size"]-control
    check(sum(bundle["weights"])>0 and all(F(w,sum(bundle["weights"]))==c/total for w,(c,a,t)
          in zip(bundle["weights"],proof,strict=True)),"probabilities")
    cert = []
    for u,a,t in proof:
        check(a==endpoints(streams,t,cost+local),"policy vector")
        cert.append(dict(multiplier=u,net=a,walks=calls[t]))
    policy = [sum(c*a[j] for c,a,t in proof)/total for j in range(count)]
    check(dot(policy,law)==0 and policy[0]>0,"tight witness")
    probes = {}
    other = min(policy[1:],default=policy[0])
    for label,q in (("middle",(1+bound)/2),("shared",F(1))):
        gain = q*policy[0]+(1-q)*min(policy[0],other)
        check(gain>0 and gain>=(q-bound)/total,"strict guarantee")
        probes[label] = dict(q=q,local=gain,fixed=gain+local-constant,start=gain+source,
            takes_preloaded=sufficient(gain,costs[0]),takes_both=sufficient(gain,costs[1]))
    out.update(bundle=bundle,proof=cert,policy=policy,probes=probes)
    return out


def experiment(pair,rates,before,reverse):
    a,b = [prepare(g,rates) for g in pair]
    raw = [summarize(tape,len(a["times"])) for w,tape in a["grid"]]
    symbols = tuple(x[SLOT][1] for x,v in raw)
    patterns = [symbols,*sorted(set(permutations(symbols))-{symbols})]
    size = len(symbols)
    source = F(sum(g-PRICE*(b+r) for x,(g,b,r,j) in raw),size)
    tapes = [tape for w,tape in b["grid"]]
    curves = [F(sum(fixed(t,k) for t in tapes),size) for k in range(len(b["times"])+1)]
    constant = max(curves)
    (local,),table,walks = answer([tapes],[F(1)],reverse)
    control = deployment([(F(1),[local],table)])
    check(curves[0]==0 and local>=constant,"local optimum")
    report = dict(classes=len(patterns),order=root(patterns),source=source,fixed=constant,
                  stop=curves.index(constant),fixed_curve=root([str(v) for v in curves]),
                  local=local,control=control,walks=walks,delays={})
    cache = {}
    for d in (DELAYS[::-1] if reverse else DELAYS):
        target = tuple(int(pos>SLOT) for pos in placement(a["times"],b["times"],d))
        prior = before[str(d)]
        check(F(prior["local"])==local and F(prior["source_change"])==source and
              prior["distinct"]==len(patterns),"same classes and local comparison")
        if target not in cache:
            streams = [[feed((bytes([k]),),tape,target) for k,tape in zip(pattern,tapes,strict=True)]
                       for pattern in patterns]
            cache[target] = {f"live{fee}":robust(streams,PRICE*fee,local,constant,source,
                control["size"],reverse) for fee in (1,7)}
        item = report["delays"][d] = cache[target]
        for label,output in item.items():
            old = prior["shared"]["fees"][label]
            check(output["shared"]==F(old["best"]) and output["independent"]==F(old["worst"]),
                  "matched endpoints")
            if old["threshold"] is not None:
                check(output["bound"]>=F(old["threshold"]),"independence included")
    return report
