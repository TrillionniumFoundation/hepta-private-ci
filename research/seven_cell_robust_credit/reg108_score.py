"""Paired C scores, deletion checks and sharp bounds when a task marker is absent."""
from pathlib import Path
import json,sys
from lineage_source import wire,digest,check
from reg108_obtain import PRIMARY,EXTRA
from reg108_common import Q,ALL,ADAPT,EXTERNAL,targets,data

ROOT=Path(__file__).resolve().parent
D=Q**2


def read(name):
    return json.loads((ROOT/("reg108_"+name+".json")).read_bytes())


def span(values):
    return [min(values),max(values)]


def rate(n,d):
    check(d>0)
    return n/d


def delta(p,q,y):
    def gap(z):
        return (q-Q*z)**2-(p-Q*z)**2
    if y=="-":
        return tuple(sorted((gap(0),gap(1))))
    z=gap(int(y))
    return z,z


def agentdiff(winner,backup,labels,i):
    if winner==backup:return 0,0
    def rangeof(j):
        z=labels[j][i]
        return (0,1) if z=="-" else (int(z),int(z))
    a,b=rangeof(winner)
    c,d=rangeof(backup)
    return a-d,b-c


def combine(pairs):
    return [sum(v) for v in zip(*pairs,strict=True)]


def run():
    labels=read("revealed")
    features,dates,training=data()
    check(digest(labels)==read("mask")["seal"])
    check(len(labels)==9 and all(len(row)==731 and set(row)<=set("01-") for row in labels))
    check(all(v=="?" or v==labels[m][i] for m,s in enumerate(training) for i,v in enumerate(s)))
    logs=read("clock")
    cases=[i for t in dates for i in t[3]]
    docs={k:read(k) for k in ALL}
    check(all(digest(v)==logs[k]["sha"] for k,v in docs.items()))
    record={k:v["models"] for k,v in docs.items()}
    codes=read("frame")["codes"]
    prior=[]
    known=[]
    for a,d,b,c in dates:
        known+=a+d
        stats=[]
        for line in training:
            sample=targets(known,line)
            stats.append((sum(y for _,y in sample)/len(sample)) if sample else 0.5)
        prior.append(stats)
        known+=b
    out={}
    for group,models in [("primary",PRIMARY),("extra",EXTRA)]:
        kmax=len(models)
        common=[j for j,i in enumerate(cases) if all(labels[m][i]!="-" for m in models)]
        first=[j for j in common if j<23]
        valid=[j for j in common if j>=23]
        extended=list(range(23,len(cases)))
        check(first and valid)
        def pred(k,m,j):return record[k][m]["guesses"][j]
        def get(k,m,j):
            if k=="historical":return prior[j//23][m]
            if k.startswith("only"):return int(m==int(k[4:]))
            return pred(k,m,j)
        def chosen(k,j):
            return max(models,key=lambda m:get(k,m,j))
        kinds=list(ALL)+["historical"]+["only"+str(i) for i in models]
        actions={k:{j:chosen(k,j) for j in extended} for k in kinds}
        def hit(k,j):
            return int(labels[actions[k][j]][cases[j]])
        scores={}
        for k in ALL:
            def loss(m,j,historical=False):
                p=record[k][m]["replay"][j] if historical else pred(k,m,j)
                return (p-Q*int(labels[m][cases[j]]))**2
            def total(subset,panel=models):
                return sum(loss(m,j) for m in panel for j in subset)
            early=total(first)
            late=sum(loss(m,j,True) for m in models for j in first)
            filled=combine(delta(pred("inherit",m,j),pred(k,m,j),labels[m][cases[j]])
                           for m in models for j in extended)
            retention=combine(delta(record[k][m]["replay"][j],pred(k,m,j),labels[m][cases[j]])
                              for m in models for j in range(23))
            seen=[(m,j) for m in models for j in extended if labels[m][cases[j]]!="-"]
            stages=[[j for j in valid if j//23==t] for t in range(1,8)]
            check(all(stages))
            scores[k]=dict(loss=total(valid),by_stage=[total(s) for s in stages],
                           by_model=[total(valid,[m]) for m in models],
                           v2=total([j for j in valid if codes[cases[j]][2]]),
                           known=[sum(loss(m,j) for m,j in seen),len(seen)],
                           by_project=[total([j for j in valid if features[cases[j]][0]==g]) for g in range(11)],
                           old=[early,late],retained_full=retention,full=filled)
        outcome={}
        for k in kinds:
            success=sum(hit(k,j) for j in valid)
            full=combine(agentdiff(actions["inherit"][j],actions[k][j],labels,cases[j]) for j in extended)
            outcome[k]=dict(success=success,full=full,changed=sum(actions["inherit"][j]!=actions[k][j]
                            for j in valid),by_stage=[sum(hit(k,j) for j in s) for s in stages],
                            choices=[sum(actions[k][j]==m for j in valid) for m in models])
        incumbent=scores["inherit"]
        best=outcome["inherit"]
        count=len(valid)*kmax
        pass_brier=True
        pass_action=True
        for k,s in scores.items():
            diff=s["loss"]-incumbent["loss"]
            cost=logs[k]["cpu_us"]-logs["inherit"]["cpu_us"]
            s["price_difference"]=diff*10**10+cost*count*D
            s["break_even"]=None if not cost else [-(10**6)*diff,count*D*cost]
            for field in ("by_model","by_stage","by_project"):
                s["omit_"+field]=span([diff-v+w for v,w in zip(s[field],incumbent[field],strict=True)])
            if k!="inherit":
                pass_brier&=min(diff,s["omit_by_stage"][0],s["omit_by_model"][0],s["price_difference"])>0
        for k,v in outcome.items():
            margin=best["success"]-v["success"]
            v["omit"]=span([margin-a+b for a,b in zip(best["by_stage"],v["by_stage"],strict=True)])
            if k!="inherit":
                pass_action&=min(margin,v["omit"][0])>0
        moves=[]
        for t in range(1,8):
            rows=[j for j in valid if j//23==t]
            adopted=proposals=altered=silent=0
            for m in models:
                x=record["inherit"][m]["trace"][t]
                y=record["zeroH"][m]["trace"][t]
                change=x[4]!=y[4]
                altered_here=sum(pred("inherit",m,j)!=pred("zeroH",m,j) for j in rows)
                adopted+=int(x[6]>0)
                proposals+=int(change)
                altered+=altered_here
                silent+=int(change and not altered_here)
            moves.append([adopted,proposals,altered,silent])
        opportunities=kmax*7
        adopts=sum(move[0] for move in moves)
        price_ok=all(t["exit"]==0 and t["rss_kib"]<=1572864 and t["cpu_us"]<=30000000 for t in logs.values())
        covered=all("-" not in labels[m] for m in models)
        old_ok=incumbent["old"][1]<=incumbent["old"][0]
        nontrivial=0<adopts<opportunities and sum(r[2]>0 for r in moves)>=2
        out[group]=dict(ids=models,common=[len(s) for s in [first,*stages]],
                        v2=sum(codes[cases[j]][2] for j in valid),n=count,full_n=kmax*len(extended),
                        score=scores,action=outcome,moves=moves,coverage=covered,budgets=price_ok,
                        retention=old_ok,changed=nontrivial,better=pass_brier,pick=pass_action,
                        passed=covered and price_ok and old_ok and nontrivial and pass_brier)
    return out


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run()))
