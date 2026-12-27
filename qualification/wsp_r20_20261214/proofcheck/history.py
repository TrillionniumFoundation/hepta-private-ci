"""Independent archived replay, including latency, feedback and leave-one-day-out scoring."""
import argparse
import json
from pathlib import Path
from tree import G, HERE, Q, fold, law, np
from construct import bracket, clip
from real import DAY

GRID = [(lag,fee) for lag in range(3) for fee in (0.,.1,.25,.5)]


def features(d,k):
    ids = d[k+"_ix"]
    time = d[k+"_t"]
    state = np.zeros(len(time),dtype=int)
    state[ids] = 1+d[k+"_code"]+4*(d[k+"_post"][:,0]>.5)
    logits = d[k+"_z"]
    exp = np.exp(logits-logits.max(1,keepdims=True))
    p = d["beta"]+d["alpha"]*exp/exp.sum(1,keepdims=True)
    v8 = np.zeros((len(time),3),dtype=int)
    for i,j in enumerate(ids):
        cost = d[k+"_cost"][i]+.1
        for b in (1,2):
            hold = 15*d["V"][j%4,b]/16
            tail = 15*d["V"][j%4,b-1]/16
            call = p[i]@np.clip(d["M"]-cost+tail,-4,4)
            put = p[i]@np.clip(-d["M"]-cost+tail,-4,4)
            v8[j,b] = max([(0,hold),(1,call),(-1,put)],key=lambda x:x[1])[0]
    return state, v8


def payment(a,row,fee):
    if not a:
        return Q(0)
    gross,cost = row
    if not np.isfinite(row).all():
        return None
    return a*Q(float(gross))-Q(float(cost))-Q(str(fee))


def action_path(state,v8,program,pay,lag,fee):
    n, T = program.n if program else 2, len(state)
    interval = Q(-4),Q(4)
    acts = np.zeros(T,dtype=int)
    for j,s in enumerate(state):
        b = 2-int(np.abs(acts[j-j%4:j]).sum())
        if program is None:
            acts[j]=v8[j,b]
            continue
        t = 40-T+j
        l,h = (int((x+4)*n/8) for x in interval)
        a = int(program.W[t,s,b,h*(h+1)//2+l])
        if a==2:
            break
        assert not a or (s>0 and b>0)
        acts[j]=a
        if j+1==T:
            break
        r = payment(a,pay[j,lag],fee)
        if r is None:
            break
        lo,hi=(clip((x-r)/G) for x in interval)
        budget = 2 if (j+1)%4==0 else b-abs(a)
        scores = program.L[t+1,state[j+1],budget]
        choices=[]
        for v in bracket(hi,n):
            for u in bracket(lo,n):
                if u>v:
                    continue
                i,k=int((u+4)*n/8),int((v+4)*n/8)
                val = Q(float(scores[k*(k+1)//2+i]))-max(0,u-lo,v-hi)
                choices.append((val,(u,v)))
        interval = max(choices,key=lambda x:x[0])[1]
    return acts


def score(acts,pay,lag,fee):
    assert np.abs(acts).reshape(-1,4).sum(1).max()<=2
    raw = [payment(int(a),r,fee) for a,r in zip(acts,pay[:,lag])]
    lo = [x if x is not None else Q(-8) for x in raw]
    hi = [x if x is not None else Q(8) for x in raw]
    total = sum(x for x in raw if x is not None)
    hour = sum(fold(lo[j:j+4]) for j in range(0,len(lo),4))
    return np.array([total,fold(lo),fold(hi),hour,raw.count(None),(acts==1).sum(),
                     (acts==-1).sum()],dtype=float)


def summary(table):
    summed=table.sum(0)
    deleted=np.stack([np.delete(table,j,axis=0).sum(0) for j in range(len(table))])
    def passed(x):
        return (x[...,4]==0)&(x[...,0]>0)&(x[...,1]>0)
    return dict(nominal=summed[5],minima=summed[:,:4].min(0),max_gaps=summed[:,4].max(),
                passes=passed(summed).sum(),delete_one_pass=passed(deleted).all(0).sum(),
                delete_min=deleted[:,:,:2].min((0,1)),
                active_days=(table[:,5,5:].sum(1)>0).sum())


def replay(d,reference,mode,program):
    checked = paths = feedback = totals = 0
    diff = 0.
    for k in "YWXZ":
        s,b = features(d,k)
        panel = law.panel(d,k)
        assert (s==panel.s).all() and (b==panel.base).all()
        dates = d[k+"_t"]//DAY
        fixed,closed=[],[]
        changes=[]
        for day in sorted(set(dates)):
            idx = np.flatnonzero(dates==day)
            pay = d[k+"_pay"][idx]
            assert not np.isinf(pay).any()
            actions = []
            for lag,fee in GRID:
                independent=action_path(s[idx],b[idx],program,pay,lag,fee)
                recorded=law.decide(panel,idx,program,mode,lag,fee)
                assert np.array_equal(independent,recorded)
                actions.append(independent)
                checked+=len(idx)
                paths+=1
            changes.append(sum(np.count_nonzero(a!=actions[5]) for a in actions))
            closed.append(np.stack([score(a,pay,l,f) for a,(l,f) in zip(actions,GRID)]))
            fixed.append(np.stack([score(actions[5],pay,l,f) for l,f in GRID]))
        feedback += sum(changes)
        for group,sl in (("all",slice(None)),("B",slice(3)),("C",slice(3,6)),("F",slice(6,9))):
            expected=reference[k+"_"+group]
            assert ("frozen" in expected)==bool(sum(changes[sl]))
            for table,ref in ((closed,expected),(fixed,expected.get("frozen",expected))):
                for key,val in summary(np.stack(table[sl])).items():
                    err = float(np.max(np.abs(np.asarray(val)-ref[key])))
                    diff=max(diff,err)
                    assert err < 1e-11
                    totals+=np.asarray(val).size
    assert feedback==reference["feedback_changes"]
    return dict(paths=paths,slots=checked,summary_values=totals,max_abs_error=diff,feedback=int(feedback))


def main(path):
    d=law.load(path)
    ref=json.loads((HERE.parent/"utility"/"results.json").read_text())
    p=law.program(law.compile_solver(),law.empirical(d,"joint")[0],32)
    assert p.sha==ref["joint_32"]["bounds"]["program"]
    out={"joint_32":replay(d,ref["joint_32"]["replay"],"joint",p),
         "v8":replay(d,ref["v8"]["replay"],"v8",None)}
    print(out)
    (HERE/"history.json").write_text(json.dumps(out,indent=2)+"\n")


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("input",type=Path)
    main(p.parse_args().input)
