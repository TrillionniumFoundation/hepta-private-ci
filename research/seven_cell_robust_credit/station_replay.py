"""Independent scalar features, unpacked tree traversal and exact reconstruction of held risk."""
from fractions import Fraction
import json
from pathlib import Path
import sys
import numpy as np

from sense_prepare import HERE,check,digest,pin
from station_data import COLS,CUT,PLAN,START,public
from station_fit import ARMS,MODELS
from station_online import ACTION,B,SEED
from year_clock import outcome,quant,snapshots
from year_replay import design,tree_vote

K = 8
Q = 4096
CAP = 4096


def reconstruct(values,start):
    n = len(values)
    matrix = np.zeros((n-1-start,7,39),dtype="<i2")
    gains = np.zeros((n-1-start,7),dtype=np.int64)
    for j,x in enumerate(zip(*values,strict=True)):
        s = max(1,sorted(abs(x[i+1]-x[i]) for i in range(167))[83])
        scores = [0]+[outcome(x[i-1],x[i],x[i+1],s)[2] for i in range(1,n-1)]
        changes = [0]+[quant(x[i]-x[i-1],s)*(1 if x[i]>=x[i-1] else -1) for i in range(1,n)]
        for t,d in snapshots(x[:-2],s):
            if t<start:
                continue
            slots = [t-h for h in (24,48,72,168)]
            seasonal = [scores[k]+1088 for k in slots]+[changes[k]+128 for k in slots]
            matrix[t-start,j] = [j,t,0,0]+d+seasonal
            gains[t-start,j] = scores[t]
    return matrix,gains


def evaluation(matrix,train):
    points = matrix.reshape(-1,39)
    x = design(points[:,:31])
    x["season"] = np.column_stack((x["instant"][:,:7],points[:,31:]))
    x["wide"] = np.column_stack((x["wide"],points[:,31:]))
    flags = [np.zeros(len(points),dtype=np.uint8),np.ones(len(points),dtype=np.uint8)]
    for name in MODELS:
        file = train/"fit"/name
        receipt = json.loads((HERE/("station_fit_"+name+".json")).read_bytes())
        check(digest(file)==receipt["checkpoint"],"model")
        forest = json.loads(file.read_bytes())["raw"]
        flags.append(tree_vote(forest,x[name]))
    return np.stack(flags,axis=1).reshape(-1,7,9)


def unpack(rows):
    return list(ACTION.iter_unpack(rows))


def layer(reference,observed,bits,coins,gains,parent):
    # Logical lag t-2. Use only the settled prefix to choose a vote and compute free balance.
    scores = [0]*K
    ledger = [[0]*K for _ in range(2)]
    issued = []
    free = CAP
    beyond = None
    limit = 1088 if ARMS[parent]=='skip' else 960
    act = []
    low_free = CAP
    for k,(vals,coin,gain,record) in enumerate(zip(bits,coins,gains,observed,strict=True)):
        base = vals[parent]
        w = ledger[k%2]
        if k>1:
            oldbits,p,b,a,g = issued[k-2]
            scores = [v+z*g for v,z in zip(scores,oldbits,strict=True)]
            free += (a-b)*g
            w[:] = [max(0,r+(x*Q-p)*g) for x,r in zip(oldbits,w,strict=True)]
        due = 0
        if k:
            _,_,b,a,_ = issued[-1]
            due = 1088 if a>b else 960 if a<b else 0
        check(free>=due,"risk already covered")
        if beyond is None and free<limit and due==0:
            beyond = k
        if sum(w):
            num = sum(q*v for q,v in zip(w,vals[:K],strict=True))*Q
            u,r = divmod(num,sum(w))
            p = u+int(2*r>=sum(w))
        else:
            p = Q*base
        proposed = int(coin<p)
        cost = 1088 if proposed>base else 960 if proposed<base else 0
        action = base if due+cost>free else proposed
        remaining = free-due-(cost if action==proposed else 0)
        leader = vals[scores.index(max(scores))]
        expected = sum(x<<t for t,x in enumerate(vals[:K])),p,coin,base,proposed,action,leader,remaining
        check(record==expected,"order, float sign, cash or history")
        check(beyond is None or action==base,"absorbing floor")
        issued.append((vals[:K],p,base,action,gain))
        low_free = min(low_free,remaining)
        act.append([base,leader,proposed,action])
    # Check both terminal settlements, per-expert gains and integer bound.
    for k in (len(issued)-2,len(issued)-1):
        recent,p,b,a,g = issued[k]
        w = ledger[k%2]
        w[:] = [max(0,r+(x*Q-p)*g) for x,r in zip(recent,w,strict=True)]
    for lane,report in enumerate(reference["lanes"]):
        s = issued[lane::2]
        w = ledger[lane]
        v = sum(g*g for _,_,_,_,g in s)
        G = sum(abs(g) for _,_,_,_,g in s)
        virtual = sum(p*g for _,p,_,_,g in s)
        paid = [sum(g*x[j] for x,_,_,_,g in s) for j in range(K)]
        norm = sum(r*r for r in w)
        check(report==dict(G=G,V=v,virtual=virtual,weights=w,scores=paid,norm2=norm,n=len(s)),"lane")
        check(max(Q*u-virtual-r for u,r in zip(paid,w,strict=True))<=0,"potential")
        # Exact equivalent after isolating the radical with norm on one side.
        z = 4*norm+K*G*G-4*Q*Q*K*v
        check(4*norm<=K*G*G or z<=0 or z*z<=16*K*G*G*norm,"bound")
    values = np.asarray(act,dtype=np.int64)
    g = np.asarray(gains,dtype=np.int64)
    exchange = (values[:,3]-values[:,0])*g
    budget = CAP+exchange.cumsum()
    min_gap = min(0,int(budget.min())-CAP)
    check(min_gap>=-CAP and min_gap==reference["worst_prefix"] and low_free==reference["min_available"],"floor")
    check(int(budget[-1])==reference["cash"] and int(exchange.sum())==reference["relative"],"balance")
    check(np.array_equal(values.T@g,[reference[k] for k in ("parent","leader","proposal","actual")]),"pay")
    check(reference["interceptions"]==int((values[:,2]!=values[:,3]).sum()),"blocks")
    diff = np.flatnonzero(values[:,3]!=values[:,0])
    note = dict(threshold=limit,locked_at=beyond,remaining=0 if beyond is None else len(issued)-beyond,
                last_changed=int(diff[-1]) if len(diff) else None,changes=len(diff),settled=int(budget[-1]))
    return values,note


def assess(mode,repo,train,dest):
    path = HERE/("station_stream_"+mode+".json")
    run = json.loads(path.read_bytes())
    check(run["mode"]==mode and mode in ("B","C"),"trial")
    report = run["trial"]
    check(report["B"]==B==digest(HERE/"station_validate.json") and report["plan"]==PLAN,"receipts")
    check(run["code"]==digest(HERE/"station_stream.py") and
          report["code"]==digest(HERE/"station_online.py"),"version")
    b = json.loads((HERE/"station_validate.json").read_bytes())
    start = CUT if mode=="B" else START
    values = public(repo,int(mode=="C"))
    check(report["source"]==pin(np.asarray(values,dtype="<i8").tobytes()),"source")
    matrix,gain = reconstruct(values,start)
    check(report["states"]==pin(matrix.tobytes()),"prefix")
    votes = evaluation(matrix,train)
    if mode=="B":
        check(pin(votes.tobytes())==b["actions"]==digest(train/"orders"),"B election")
        alt = json.loads((HERE/"station_stream_perturb.json").read_bytes())["trial"]
        check(report["source"]!=alt["source"] and report["states"]==alt["states"] and
              report["actions"]==alt["actions"] and report["reports"]!=alt["reports"],"future change")
    raw = (dest/"issued").read_bytes()
    check(pin(raw)==report["actions"],"order")
    actual = unpack(raw)
    n = len(values)-1-start
    check(len(actual)==n*7,"volume")
    draws = (np.random.PCG64(SEED).random_raw(n*7)&4095).reshape(n,7)
    actions = []
    notes = []
    for j,p in enumerate(b["decisions"]):
        observed = actual[j::7]
        col,note = layer(report["reports"][j],observed,votes[:,j].tolist(),draws[:,j].tolist(),
                         gain[:,j].tolist(),ARMS.index(p["parent"]))
        actions.append(col)
        notes.append(note)
    matrix = np.concatenate((votes,np.stack(actions,axis=1)),axis=2)
    keys = ARMS+("wide","parent","leader","proposal","actual")
    def summarize(selected,g):
        base = selected[:,:,keys.index("parent")]
        scoring = {}
        for i,k in enumerate(keys):
            chosen = selected[:,:,i]
            score = int((chosen*g).sum())
            scoring[k] = dict(net=score,buys=int(chosen.sum()),different=int((chosen!=base).sum()))
        return scoring
    total = summarize(matrix,gain)
    by = [summarize(matrix[:,j:j+1],gain[:,j:j+1]) for j in range(7)]
    exact = sum(Fraction(v["actual"]["buys"]*v["all"]["net"],n) for v in by)
    better = sum(v["actual"]["net"]>v["parent"]["net"] for v in by)
    y = total["actual"]["net"]
    tests = {k:y>total[k]["net"] for k in ARMS+("wide","parent","leader")}
    tests.update(uniform=y>exact,columns=better>=4,changed=total["actual"]["different"]>0)
    return dict(trial=digest(path),code=digest(Path(__file__)),split=mode,decisions=n*7,sign_errors=0,
                total=total,series=by,wins=better,checks=tests,saturation=notes,points=n,
                uniform=[exact.numerator,exact.denominator],oracle=int(gain.clip(min=0).sum()),
                pass_C=all(tests.values()) if mode=="C" else None)


if __name__=="__main__":
    print(json.dumps(assess(sys.argv[1],*map(Path,sys.argv[2:])),indent=2,sort_keys=True))
