"""Teacher combinations conditioned on current visible rows, never on a test role."""
from collections import Counter,defaultdict
from fractions import Fraction as Q
from pathlib import Path
import json
import sys

from . import law as l
from ..student_teacher_lines import score as score
from prefix import encoded

a,u,r,p,check=l.a,l.u,l.a.a,l.p,l.check
SINGLES=score.SINGLES
ALTS=("vote","mean_score","choose","joint_oracle")


def data(repo):
    models,trained,timing=l.t.run(repo)
    check(json.loads(encoded(trained))==json.loads((l.t.HERE/"lock.json").read_bytes()))
    matrix=l.universe(u.environment(repo)[3])
    return models,matrix,timing


def arm_value(state,tag,heads):
    n=len(state.visible)
    read=[]
    def take(i):
        check(i==len(read)<n)
        read.append(i)
        return state.visible[i]
    selected=a.predict(tag,heads,state.tags,state.markers,n,take)
    if tag in heads:
        check(len(read)==n)
    return selected,len(read),int(tag!="skip")


def informed(obs,n):
    """Independent transcription of the explicit grammar rule, including failed early exits."""
    kind=obs.syntactic_class
    if kind in ("pair","correction","id"):
        selected=(obs.direction,) if kind=="correction" else (0,1) if kind=="pair" else (0,)
        return (selected,max(selected)+1,1) if max(selected)<n else ((),0,1)
    good=[]
    need=2 if kind in ("status","plan") else 1
    for i,row in enumerate(obs.visible[:n]):
        if need-len(good)>n-i:
            return (),i,1
        if ((kind not in ("status","joint","hidden") or r.compatible(row,obs.tags)) and
                (kind not in ("plan","joint") or row.full) and (kind!="alias" or row.options)):
            good.append(i)
            if len(good)==need:
                return tuple(good),i+1,1
    return (),n,1


def audit_dry(repo):
    env=u.environment(repo)
    total=0
    for i in range(16):
        q,m=u.generate(u.DRY,i,env)
        handles,hints,seen,tags=l.act.projected(q,q.canonical)
        pol=u.correction(q.canonical,handles)
        obs=l.Observation(tags,hints,-1 if pol is None else pol,m.kind,seen)
        for n in a.BUDGET:
            for text in (q.canonical,q.literal):
                out=l.act.call(q,text,"template",n,{})
                check((out.selected,len(out.used),out.profile)==informed(obs,n))
                total+=1
    return total


def summary(values):
    hits,reads,profiles=values["hits"],values["details"],values["profiles"]
    check(values["mass"]==l.TOTAL)
    return dict(hits=hits,details=reads,profiles=profiles,net=str(Q(50*hits-reads-profiles,50*l.TOTAL)))


def one_budget(parts,heads,mode,n,rows):
    totals=defaultdict(Counter)
    per_class=defaultdict(Counter)
    source=Counter()
    teaching=Counter()
    methods=(*sorted(heads),*a.RULES)
    averaged=tuple(sum(w) for w in zip(*(heads[k] for k in SINGLES),strict=True))
    records={}
    for obs,freq in parts[n].items():
        mass=sum(freq.values())
        selected={k:arm_value(obs,k,heads) for k in methods}
        guesses=[selected[t][0] for t in SINGLES]
        state=r.State(obs.tags,obs.markers,obs.visible)
        vote=Counter(guesses)
        chosen=max(state.groups(),key=lambda z:vote[z])
        pooled=r.rank(state,averaged)[0]
        index=max(range(3),key=lambda j:freq[guesses[j]])
        selected.update(vote=(chosen,n,1),mean_score=(pooled,n,1),choose=(guesses[index],n,1))
        source[l.t.TEACHERS[index]]+=mass
        for key,(answer,detail,profile) in selected.items():
            totals[key].update(hits=freq[answer],details=detail*mass,profiles=profile*mass,mass=mass)
        lucky=sum(freq[z] for z in set(guesses))
        totals["joint_oracle"].update(hits=lucky,details=n*mass,profiles=mass,mass=mass)
        for label,w in freq.items():
            mask=sum((label==z)<<j for j,z in enumerate(guesses))
            teaching[mask]+=w
        records[obs]=selected
    for (ob,target),mass in rows.items():
        state=ob.prefix(mode,n)
        label=ob.syntactic_class
        results=records[state]
        for key,(answer,_,_) in results.items():
            per_class[key][label]+=mass*int(answer==target)
        per_class["joint_oracle"][label]+=mass*int(any(results[k][0]==target for k in SINGLES))
        answer,reads,profile=informed(ob,n)
        totals["template"].update(hits=mass*int(answer==target),details=mass*reads,profiles=mass,mass=mass)
        per_class["template"][label]+=mass*int(answer==target)
    check(sum(teaching.values())==l.TOTAL)
    check(l.TOTAL-teaching[0]==totals["joint_oracle"]["hits"])
    check(all(totals["choose"]["hits"]>=totals[k]["hits"] for k in (*SINGLES,"vote")))
    report={k:summary(v) for k,v in totals.items()}
    check(all(sum(per_class[k].values())==r0["hits"] for k,r0 in report.items()))
    phases=[Q(report[k]["net"]) for k in score.MAINS]
    shift={k:str(sum(phases)/3-Q(report[k]["net"])) for k in SINGLES}
    return dict(methods=report,source=source,agreement={k:teaching[k] for k in range(8)},shift=shift,
                by_class=per_class if n==3 else {})


def run(repo):
    enter=a.tick()
    heads,rows,timing=data(repo)
    stamp=a.tick()
    count=audit_dry(repo)
    report={}
    for mode in u.MODES:
        groups=l.prefixes(rows,mode)
        for n in a.BUDGET:
            report[f"{mode}/{n}"]=one_budget(groups,heads,mode,n,rows)
    return dict(mass=l.TOTAL,results=report,dry=count),dict(
        training=timing,integrate=a.elapsed(stamp),total=a.elapsed(enter))


if __name__=="__main__":
    p.emit(*run(Path(sys.argv[2])),Path(sys.argv[1]))
