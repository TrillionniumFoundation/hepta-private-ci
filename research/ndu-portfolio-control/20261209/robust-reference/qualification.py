"""Exhaust all registered models, comparator policies and target shifts.
Retain every outcome; coverage here is mathematical, not neural performance.
"""
from fractions import Fraction as F
from itertools import product
from pathlib import Path
import csv
import hashlib
import json
import sys
import time
from robust_exact import certify, dot, dist2, klbounds, norm_up, minus

T=(F(0),F(1,8))
SHIFTS=(F(-1,8),F(0),F(1,8))
Q=(F(1,8),F(-1,8))
FTEST=(F(-1,16),F(1,8))
CENTER=((F(0),F(0)),(F(1,2),F(0)),(F(-1,2),F(0)),(F(0),F(1,2)),(F(0),F(-1,2)))
ROWS=tuple(product((F(0),F(1,2),F(1)),repeat=3))
CAND=(F(3,4),F(1,2),F(1,4))
COST=(5,5,6,6,8)
LAM=F(1,16)
HALF=(F(1,2),F(1,2))


def dump(p,obj):
    with p.open("x") as fp:
        json.dump(obj,fp,sort_keys=True,ensure_ascii=False,default=str,indent=2)
        fp.write("\n")


def s(x): return ("stop",F(x[0]),x[1],F(x[2]))


def direct_policy(row,p):
    w,x,y=row
    probs=(1-w,w*(1-p)*(1-x),w*(1-p)*x,w*p*(1-y),w*p*y)
    assert sum(probs)==1
    H=[klbounds((1-z,z),HALF) for z in row]
    h=tuple(H[0][i]+w*(1-p)*H[1][i]+w*p*H[2][i] for i in range(2))
    return probs,dot(probs,COST),h


def direct_mean(ps,features):
    return tuple(sum(w*v[k] for w,v in zip(ps,features)) for k in range(2))


def grid_nodes():
    e=F(1,8)
    nodes={"r":[s((2,CENTER[0],e)),("go",F(1),"l","h",F(3,8),F(1,8),F(5,8))],
           "l":[s((1,CENTER[1],e)),s((2,CENTER[2],e))],
           "h":[s((2,CENTER[3],e)),s((4,CENTER[4],e))]}
    pi={k:(1-z,z) for k,z in zip(("r","l","h"),CAND)}
    return nodes,pi,{h:HALF for h in nodes}


def brief(c):
    return {k:v for k,v in c.items() if k!="rows"}


def grid(out):
    nodes,pi,ref=grid_nodes()
    cert=[certify(nodes,"r",pi,ref,Q,FTEST,F(1),F(1,8),LAM,t,3) for t in T]
    dump(out/"grid_certificates.json",dict(input=nodes,pi=pi,ref=ref,cert=cert))
    total=comp=cases=0; minima=[None,None]; max_d=F(0)
    with (out/"comparisons.csv").open("x",newline="") as fa,(out/"models.jsonl").open("x") as fb:
        fw=csv.writer(fa);fw.writerow(("model","policy","tau","q_shift","candidate_true_U","comparator_true_L","certified_regret_cap","slack"))
        for n in range(1,6):
            p=F(n,8)
            cand,cc,hc=direct_policy(CAND,p)
            others=[direct_policy(row,p) for row in ROWS]
            for signs in product((-1,0,1),repeat=5):
                V=[tuple(c[k]+F(sig,8)*(int(k==(j%2))) for k in (0,1)) for j,(sig,c) in enumerate(zip(signs,CENTER))]
                assert all(dot(v,v)<=1 for v in V)
                mu=direct_mean(cand,V)
                for ct in cert:
                    assert dist2(mu,ct["mean"])<=ct["d"]**2 and cc<=ct["cost"] and hc[1]<=ct["entropy"]
                max_d=max(max_d,norm_up(minus(mu,cert[0]["mean"])))
                fb.write(json.dumps(dict(model=cases,p=str(p),signs=signs,mu=list(map(str,mu)),cost=str(cc),H=list(map(str,hc))),sort_keys=True)+"\n")
                for j,(others_p,co,ho) in enumerate(others):
                    om=direct_mean(others_p,V)
                    for k,t in enumerate(T):
                        U0=dist2(mu,Q)+LAM*cc+t*hc[1]; L0=dist2(om,Q)+LAM*co+t*ho[0]
                        assert U0<=cert[k]["U"] and L0>=cert[k]["L"]
                        comp+=1
                        for shift in SHIFTS:
                            q=(Q[0]+shift,Q[1]);a=dist2(mu,q)+LAM*cc+t*hc[1];b=dist2(om,q)+LAM*co+t*ho[0]
                            cap=cert[k]["gap"]+2*abs(shift)*cert[k]["radius"]
                            slack=cap-(a-b)
                            assert slack>=0
                            fw.writerow((cases,j,str(t),str(shift),str(a),str(b),str(cap),str(slack)))
                            minima[k]=slack if minima[k] is None else min(minima[k],slack);total+=1
                cases+=1
    assert (cases,comp,total)==(1215,65610,196830)
    return dict(models=cases,unshifted_comparisons=comp,all_target_comparisons=total,min_slack=minima,max_actual_mean_error=max_d,certificates=[brief(c) for c in cert])


def rare():
    allout=[]
    for r in (F(0),F(1,256),F(1,16),F(1)):
        z=(F(0),)
        nodes={"r":[s((0,z,0)),("go",F(0),"l","h",F(0),F(0),r)],
               "l":[s((0,z,0))],"h":[s((0,z,1))]}
        pi={"r":(F(0),F(1)),"l":(F(1),),"h":(F(1),)}
        ref=dict(pi);ref["r"]=HALF
        c=certify(nodes,"r",pi,ref,z,z,F(1),F(0),F(0),F(0),F(0))
        assert c["d"]==r and c["U"]==r*r and c["L"]==0 and c["gap"]==r*r
        allout.append((r,brief(c)))
    return allout


def full(wide):
    nodes={};pi={};ref={};D=1<<48
    def tree(h,d,serial):
        ix=(serial%7)-3
        m=(F(ix,8),F((serial%5)-2,8))
        acts=[s((0,m,F(1,16) if wide else 0))]
        N=6 if d else 1
        b,rr=divmod(D,N)
        pi[h]=tuple(F(b+(a<rr),D) for a in range(N));ref[h]=tuple(F(1,N) for a in range(N))
        nodes[h]=acts
        if d:
            for a in range(5):
                l,r=h+str(a)+"L",h+str(a)+"R";p=F((serial+3*a)%9,8)
                span=F(1,16) if wide else 0
                acts.append(("go",F(a+1),l,r,p,max(F(0),p-span),min(F(1),p+span)))
                tree(l,d-1,10*serial+2*a+1);tree(r,d-1,10*serial+2*a+2)
    tree("r",3,1)
    assert len(nodes)==1111 and sum(len(x)-1 for x in nodes.values())==555
    cert=certify(nodes,"r",pi,ref,Q,FTEST,F(1),F(1,8),LAM,F(0),F(3))
    # Independent forward physical flow for the nominal model. All nodes are retained.
    frontier=[("r",F(1),F(3))];mass=F(0);mu=[F(0),F(0)];cost=F(0);visited=0;zero=0
    while frontier:
        h,rho,sofar=frontier.pop();visited+=1;zero+=(rho==0)
        for a,pa in zip(nodes[h],pi[h]):
            w=pa*rho
            if a[0]=="stop":
                mass+=w;cost+=w*(sofar+a[1])
                for i in range(2):mu[i]+=w*a[2][i]
            else:
                _,c,l,r,p,_,_=a
                frontier.extend(((l,w*(1-p),sofar+c),(r,w*p,sofar+c)))
    assert visited==1111 and mass==1 and tuple(mu)==cert["mean"]
    assert cost<=cert["cost"] and (wide or (cost==cert["cost"] and cert["d"]==0))
    return cert,dict(nodes=visited,uncertainty_cells=555,zero_nominal_reach_nodes=zero,nominal_cost=cost,pi_rows=len(pi),nominal_mean=mu)


def main(out,plan,manifest):
    assert not out.exists()
    source=Path(__file__).resolve().parent
    pins=json.loads(manifest.read_text())
    assert plan.resolve().parent==source and manifest.resolve().parent==source
    assert set(pins["files"])=={"robust_exact.py","qualification.py","PLAN.json"}
    for name,sha in pins["files"].items():
        assert hashlib.sha256((source/name).read_bytes()).hexdigest()==sha
    assert not __debug__ is False
    out.mkdir()
    tic=time.monotonic()
    try:
        g=grid(out);a=rare();p,dp=full(False);w,dw=full(True)
        assert w["gap"]>p["gap"]+F(1,100) and w["L"]<=p["L"] and w["U"]>=p["U"]
        bad=1-F(63,64)**9
        assert bad==F(2380584352628161,18014398509481984) and bad>F(1,8)
        dump(out/"full_point.json",dict(cert=p,reference=dp))
        dump(out/"full_wide.json",dict(cert=w,reference=dw))
        dump(out/"rare.json",a)
        result=dict(qualification="PASS",grid=g,rare=[str(x[0]) for x in a],full_point=brief(p),full_wide=brief(w),full_metadata=dp,posthoc_failure=bad,neural_updates=0,source=pins,seconds_before_pack=time.monotonic()-tic)
        dump(out/"RESULT.json",result)
        shp=lambda p:dict(bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
        table={x.name:shp(x) for x in out.iterdir() if x.is_file()}
        assert set(table)=={"grid_certificates.json","models.jsonl","comparisons.csv","full_point.json","full_wide.json","rare.json","RESULT.json"}
        dump(out/"ALL_FILES.json",table)
        assert sum(x.stat().st_size for x in out.iterdir())<128*1024**2
        print(json.dumps(dict(status="PASS",hashes=table,bytes=sum(x.stat().st_size for x in out.iterdir()),count=8,seconds=time.monotonic()-tic),sort_keys=True))
    except BaseException as exc:
        dump(out/"FAILURE.json",dict(type=type(exc).__name__,message=str(exc)))
        raise


if __name__=="__main__":
    assert len(sys.argv)==4
    main(*map(Path,sys.argv[1:]))
