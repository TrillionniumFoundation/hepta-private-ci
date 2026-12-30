"""Known mixed panel, delayed observation controls and partial identification."""
import hashlib
from itertools import combinations
import json
import math
from pathlib import Path
import sys

sys.dont_write_bytecode=True
from editor import NAMES, ROUTES, ETA, ZERO, Editor, Receipt, check, digest, loss, votes, weights

HERE=Path(__file__).resolve().parent
PIN="27a3029f897a6d89cf105ae8cb5ac14d6490334cf1b7ed28f24b8976063871b6"


def read_panel():
    data=(HERE/"PANEL.json").read_bytes()
    check(hashlib.sha256(data).hexdigest()==PIN)
    obj=json.loads(data)
    check(hashlib.sha256((HERE/"PROTOCOL_ZH.md").read_bytes()).hexdigest()==obj["protocol"])
    check(hashlib.sha256((HERE/"extract.py").read_bytes()).hexdigest()==obj["source"])
    return obj["scenarios"]


def unpack(record):
    code=tuple(int(c,16) for c in record["votes"])
    y=tuple(int(c) for c in record["reward"])
    check(len(code)==len(y)==250 and set(y)<={0,1})
    return code,y


def audited(speaker,i,seed):
    key=f"credit-audit-v1/{speaker}/{i}/{seed}".encode()
    return hashlib.sha256(key).digest()[0]<64


class Reveal:
    """The only source of replay labels available during an update."""
    def __init__(self,y,speaker,mode):
        check(mode in ROUTES)
        self.y=y
        self.speaker=speaker
        self.mode=mode
        self.read=[]
        self.used=[]

    def receive(self, step, ticket):
        check(step==ticket.step+2)
        rows=[]
        for j,a in enumerate(ticket.hard):
            pos=ticket.step*10+j
            if self.mode=="none":
                continue
            if self.mode=="pseudo":
                rows.append((j,a,1))
                continue
            if not a and (self.mode=="accepted" or (self.mode=="audit" and not audited(self.speaker,pos,0))):
                continue
            self.read.append(pos)
            rows.append((j,self.y[pos],4 if (self.mode=="audit" and not a) else 1))
        if self.mode=="shuffle":
            # Permute only the just-revealed block; no reading a later batch.
            perm=sorted(range(len(rows)),key=lambda j:digest(["permutation",self.speaker,ticket.step,j]))
            rows=[(j,rows[k][1],1) for j,k in enumerate(perm)]
        self.used.extend(rows)
        return Receipt(ticket.step,ticket.key,step,tuple(rows))


def rollout(code,y,speaker,mode):
    source=Reveal(y,speaker,mode)
    editor=Editor()
    log=[]
    for step in range(27):
        if step>=2:
            t=editor.pending[step-2]
            receipt=source.receive(step,t)
            editor.apply(step,receipt)
        if step<25:
            batch=code[step*10:(step+1)*10]
            log.append(editor.issue(step,batch))
    final=editor.close()
    hard=tuple(x for ticket in log for x in ticket.hard)
    observed=set(source.read)
    check(len(observed)==len(source.read) and len(log)==25)
    if mode in ("truth","shuffle"):
        check(len(observed)==250)
    if mode in ("pseudo","none"):
        check(not observed)
    if mode=="accepted":
        check(observed=={i for i,h in enumerate(hard) if h})
    final.update(real_feedback=len(observed),used_rows=len(source.used),
                 observed_rejections=sum(not hard[i] for i in observed),
                 active_weight_snapshots=digest([t.state for t in log]),
                 choices=digest(hard), action_state_changes=sum(a.state!=b.state for a,b in zip(log,log[1:])))
    return hard,log,final


def evaluate(decisions,y):
    fp=sum(a and not b for a,b in zip(decisions,y,strict=True))
    misses=sum(not a and b for a,b in zip(decisions,y,strict=True))
    n=sum(decisions)
    return dict(accepted=n,correct=n-fp,false_accepts=fp,missed=misses,
                loss=9*fp+misses,precision=(n-fp)/n if n else None)


def paired(matrix,y,observed):
    result={}
    for j,k in combinations(range(4),2):
        diff=[r[j]-r[k] for r in matrix]
        delta=[d*(9-10*v) for d,v in zip(diff,y)]
        observed_part=sum(v for v,seen in zip(delta,observed) if seen)
        absent=[d for d,seen in zip(diff,observed) if not seen]
        low=observed_part+sum(min(9*d,-d) for d in absent)
        high=observed_part+sum(max(9*d,-d) for d in absent)
        check(low<=sum(delta)<=high)
        hidden=sum(d!=0 for d in absent)
        check(high-low==10*hidden)
        result[NAMES[j]+"_minus_"+NAMES[k]]=dict(
            observed_contribution=observed_part, missing_disagreements=hidden,
            exact_if_complete=sum(delta), lower=low, upper=high,
            hidden_all_zero=observed_part+9*sum(absent),hidden_all_one=observed_part-sum(absent),
            opposite_signs_possible=low<0<high)
    return result


def audit_sensitivity(matrix,y,observed,speaker):
    # Fixed policy, not a changed trajectory. Random auditing is emulated by fixed hashes.
    d=[(r[3]-r[0])*(9-10*v) for r,v in zip(matrix,y)]
    accepted=sum(value for value,seen in zip(d,observed) if seen)
    hidden=[i for i,ok in enumerate(observed) if not ok]
    estimates=[accepted+sum(4*d[i] for i in hidden if audited(speaker,i,seed)) for seed in range(1,129)]
    var=3*sum(d[i]**2 for i in hidden)
    return dict(target="11_minus_00",full_difference=sum(d),accepted_term_only=accepted,
                probability="1/4", ideal_independent_design_variance=var, draws=len(estimates),
                simulated_mean=sum(estimates)/128, simulated_min=min(estimates),simulated_max=max(estimates),
                simulated_rmse=math.sqrt(sum((e-sum(d))**2 for e in estimates)/128),
                estimates_digest=digest(estimates))


def mixture(log,y,reference):
    # Virtual nondelayed Hedge has update after every whole 10-row batch.
    virtual=ZERO
    realized=gap=stale=0.
    for t in log:
        current=weights(t.state)
        counter=weights(virtual)
        truth=y[10*t.step:10*t.step+10]
        cost=tuple(sum(loss(votes(q)[i],b) for q,b in zip(t.patterns,truth,strict=True)) for i in range(4))
        width=max(cost)-min(cost)
        tv=.5*sum(abs(u-v) for u,v in zip(current,counter))
        realized+=sum(u*c for u,c in zip(current,cost))
        gap+=ETA*width**2/8
        stale+=tv*width
        virtual=tuple(a+b-cost[0] for a,b in zip(virtual,cost))
    bound=math.log(4)/ETA+gap+stale
    check(realized-reference<=bound+1e-10)
    return dict(expected_linear_loss=realized, best_static=reference, regret=realized-reference,
                complexity=math.log(4)/ETA, range_penalty=gap, delayed_discrepancy=stale,bound=bound)


def evaluate_speaker(data,speaker):
    code,y=unpack(data)
    matrix=[votes(c) for c in code]
    static={name:evaluate([r[i] for r in matrix],y) for i,name in enumerate(NAMES)}
    costs=[v["loss"] for v in static.values()]
    best=min(costs)
    a,b,c,d=costs
    contributions=dict(image_only_gain=a-b,voice_only_gain=a-c,both_gain=a-d,
                       interaction=b+c-a-d,image_shapley=(a-b+c-d)/2,voice_shapley=(a-c+b-d)/2)
    check(contributions["image_shapley"]+contributions["voice_shapley"]==a-d)
    variants={}
    for mode in ROUTES:
        hard,log,record=rollout(code,y,speaker,mode)
        variants[mode]=dict(**record,**evaluate(hard,y))
        if mode=="truth":
            variants[mode]["soft_bound"]=mixture(log,y,best)
            variants[mode]["states_for_predictions"]=[t.state for t in log]
        if mode=="accepted":
            identified=paired(matrix,y,hard)
            stress=audit_sensitivity(matrix,y,hard,speaker)
    value=variants["truth"]["loss"]
    gates={"single_optical":value<b, "single_voice":value<c,"best_static":value<best}
    gates.update({k:value<variants[k]["loss"] for k in ("none","pseudo","shuffle")})
    return dict(n=len(y), aligned=data["aligned"],true_opportunities=sum(y),unreachable=sum(bool(v) and not any(z) for v,z in zip(y,matrix)),
                static=static, best_static_names=[k for k,v in static.items() if v["loss"]==best],
                attribution=contributions, feedback=variants, partial_identification=identified,
                rejection_audit=stress,gates=gates,passed=all(gates.values()))


def main():
    results={}
    for name,groups in read_panel().items():
        rows={s:evaluate_speaker(g,s) for s,g in groups.items()}
        total={k:sum(a["static"][k]["loss"] for a in rows.values()) for k in NAMES}
        total.update({k:sum(a["feedback"][k]["loss"] for a in rows.values()) for k in ROUTES})
        results[name]=dict(speakers=rows,total_loss=total,
                           best_shared_static=min(total[n] for n in NAMES),
                           sum_speaker_best_static=sum(min(v["loss"] for v in r["static"].values()) for r in rows.values()),
                           passed_both_speakers=all(v["passed"] for v in rows.values()))
    return dict(scope="Known aligned and rearranged panel. No actions.", authority="DENY_ALL",
                executed=False,primary="mixed",passed=results["mixed"]["passed_both_speakers"],
                panel=PIN,results=results,sources={p:hashlib.sha256((HERE/p).read_bytes()).hexdigest()
                                               for p in ("editor.py","replay.py")})


if __name__=="__main__":
    print(json.dumps(main(),indent=1,sort_keys=True,allow_nan=False))
