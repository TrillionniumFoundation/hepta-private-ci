from routes import *
def grade(rules,names,caps,labels,r,base):
    a,p=base["original"]
    b,q=base["uncapped"]
    out=[]
    info={}
    for name,(A,P) in rules.items():
        local=[]
        for old,new in product(OLD,ACTIVE if P!=p else [None]):
            kept=r[old]&P
            if new:
                kept|=(r[new]&(P-p))
            h=Counter(labels[i] for i in (A|(P-kept)))
            unknown=1000-h["oos"]
            boundary={c for c in names if h[c]>=caps[c]}
            bad={c for c in names if h[c]>caps[c]}
            risk=[i for i in kept if labels[i] in boundary]
            hinge_oos=sum(labels[i]=="oos" for i in P-kept) if unknown>=248 else 0
            nfail=len(risk)+hinge_oos if unknown<=248 and not bad else None
            info[(name,old,new)]=(kept,h)
            local.append((unknown,len(boundary),len(bad),sum(h[c]for c in names),len(risk),nfail))
        out.append(dict(plan=name,auto=len(A),auto_out=len(a-A),auto_in=len(A-a),shared=len(p&P),variants=len(local),
                worst_missed=max(x[0]for x in local),worst_tight=max(x[1]for x in local),worst_over=max(x[2]for x in local),
                worst_denied=max(x[3]for x in local),worst_single=max((x[5] or 0)for x in local),
                pass_count=sum(x[0]<=248 and x[2]==0 for x in local)))
    return info,out

if __name__=="__main__":
    repo=sys.argv[1]
    data,rules,i,j=policies(repo)
    names,texts,z,w,rank,caps,lift,base,scores=data
    info,out=grade(rules,names,caps,truth(repo,texts),answers(names,base),base)
    with open("grid.csv","w",newline="")as f:
        cr=csv.DictWriter(f,fieldnames=list(out[0]))
        cr.writeheader()
        cr.writerows(out)
    feasible=[k for k in out if k["pass_count"]==k["variants"]]
    print(len(out),len(feasible))
    print("examples",out[:4])
    for key in ("worst_missed","worst_tight","worst_single","worst_denied"):
        print(key,*sorted(feasible,key=lambda x:(x[key],x["worst_missed"],x["worst_tight"]))[:4],sep="\n")
