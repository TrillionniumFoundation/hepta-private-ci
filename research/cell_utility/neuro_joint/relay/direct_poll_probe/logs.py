from itertools import permutations
from fractions import Fraction as F
from prefix import root
from ..direct_repeated.study import check
from ..direct_poll_floor.receiver import (PRICE,SLOT,prepare,summarize,placement,feed,
                                           fixed,answer,certificate,deployment)
from ..direct_poll_floor.compact import step,advance,event
from .evidence import evidence


def observe(tape,limit=None,table=None,listen=False):
    check((limit is None)!=(table is None),"fixed or table")
    history = bytearray()
    cursor = 0
    for op,options,obs in tape:
        kind,j = event(op)
        if op[0]=="bridge" and listen:
            action = -1
        elif limit is not None:
            if limit<=j:
                action = 0
            elif obs is None or op[0]=="assign" and limit==j+1:
                action = len(options)-1
            else:
                action = -1
        else:
            action = step(table,cursor,op)
        history.extend([kind,j,action+1])
        if action>=0:
            gain,b,r,m = options[action]
            return bytes(history),b+1,r,gain
        check(obs is not None and len(obs)<256,"actual reply")
        history.extend([len(obs)])
        history.extend(obs)
        if table is not None and not (listen and op[0]=="bridge"):
            cursor = advance(table,cursor,obs)
            check(cursor is not None,"known branch")
    raise ValueError("incomplete transcript")


def diagnostic(streams,threshold,local,**kwargs):
    items = [[observe(t,**kwargs) for t in paths] for paths in streams]
    costs = [b+r for row in items for history,b,r,g in row]
    common = items[0]
    n = len(common)
    wire = F(sum(b for h,b,r,g in common),n)
    rounds = F(sum(r for h,b,r,g in common),n)
    net = [F(sum(g-PRICE*(b+r) for h,b,r,g in row),n)-local for row in items]
    info = {}
    for mode in ("log","bill","lag"):
        def key(i,record):
            history,b,r,g = record
            return history,0 if mode=="log" else b,0 if mode=="log" else r,i if mode=="lag" else 0
        logs = [[key(i,x) for i,x in enumerate(row)] for row in items]
        result = evidence(logs,threshold)
        result["costs"] = [None if k is None else dict(bytes=wire*k,rounds=rounds*k,
            prepaid=PRICE*max(costs)*k,gross=PRICE*(wire+rounds)*k,net=net[0]*k)
            for k in result["repetitions"]]
        info[mode] = result
    return dict(minimum=min(costs),maximum=max(costs),wire=wire,rounds=rounds,net=net,observation=info)


def study(groups,rates,previous,reverse):
    a,b = [prepare(g,rates) for g in groups]
    symbols = tuple(summarize(t,len(a["times"]))[0][SLOT][1] for _,t in a["grid"])
    cases = [symbols,*sorted(set(permutations(symbols))-{symbols})]
    check(root(cases)==previous["order"] and len(cases)==5,"patterns")
    target = [int(k>SLOT) for k in placement(a["times"],b["times"],0)]
    receiver = [t for _,t in b["grid"]]
    streams = [[feed((bytes([s]),),t,target) for s,t in zip(seq,receiver,strict=True)] for seq in cases]
    (local,),table,_ = answer([receiver],[F(1)],reverse)
    check(local==F(previous["local"]),"local value")
    old = previous["delays"]["0"]["live1"]
    def oracle(law):
        g,t,w = answer(streams,law,reverse)
        return [v-local-PRICE for v in g],t
    threshold,law,proof,steps = certificate(len(cases),oracle)
    check(F(old["bound"])==threshold and deployment(proof)==old["bundle"],"witness")
    rows = {}
    for k in (reversed(range(len(b["times"])+1)) if reverse else range(len(b["times"])+1)):
        result = rows[f"fixed/{k}"] = diagnostic(streams,threshold,local,limit=k,listen=True)
        baseline = F(sum(fixed(t,k) for t in receiver),len(receiver))
        check(set(result["net"])=={baseline-local-PRICE},"fixed and inactive signal")
    rows["local"] = diagnostic(streams,threshold,local,table=table,listen=True)
    check(set(rows["local"]["net"])=={-PRICE},"local control")
    for i,(w,values,policy) in enumerate(proof):
        rec = rows[f"policy/{i}"] = diagnostic(streams,threshold,local,table=policy)
        check(rec["net"]==values,"same chosen policy")
    return dict(threshold=threshold,classes=len(cases),base=local,records=rows)
