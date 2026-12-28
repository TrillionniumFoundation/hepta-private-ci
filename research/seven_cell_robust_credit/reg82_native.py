"""Full U64-input contract on the valid bounded domain. Preserve separate handles."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import sys
from lineage_arithmetic import sealed_load
from lineage_source import check,digest,wire
from reg80_kernel import Q,P,BAD,carry,select
from reg82_grid import fit

HERE=Path(__file__).resolve().parent
PIN="b80f75dd4a9df312def0123920cd3aafbbde8a48f8a0824e609ec6c165cd1455"


def load(folder,handles):
    raw=(folder/"manifest.json").read_bytes()
    check(sha256(raw).hexdigest()==PIN and raw==(HERE/"reg82_native.json").read_bytes())
    fn={}
    for name,item in json.loads(raw)["artifacts"].items():
        check(sha256((HERE/item["source"]).read_bytes()).hexdigest()==item["source_sha256"])
        fn.update(sealed_load(folder/(name+".so"),item,handles,{name:3 if name=="panelpick" else 4}))
    check(set(fn)=={"projecthead","panelpick","stagehead"})
    return fn


def project(fn,m,u,a):
    alpha=1+u+a
    l,r,h=fit(Q,alpha,m+3-alpha)
    bank=[fn["projecthead"](m,u,a,i) for i in range(3)]
    check(bank==[r,l,h])
    return bank


def test(fn):
    seen=set()
    count=improved=changed=histories=zero=noisy=0
    totals=[F(0)]*3
    first=[]
    peak=F(0)
    domain=sha256()
    for m in range(121):
        totals_m=[0]*3
        for u,a in product(range(m+1),range(2)):
            alpha=u+a+1
            beta=m+3-alpha
            seen.add((alpha,beta))
            d=m+5
            weights=[beta*(beta+1),2*alpha*beta,alpha*(alpha+1)]
            check(sum(weights)==(d-2)*(d-1))
            old=carry(fn,m,u,a)
            new=project(fn,m,u,a)
            risk=[0]*3
            for k,w in enumerate(weights):
                b,y=min(k,1),max(0,k-1)
                before=select(fn,old,b,y)
                after=select(fn,new,b,y)
                target=Q*(alpha+k)
                direct=round(F(target,d))
                check(after==new[[1,0,2][k]] and direct==old[[1,0,2][k]])
                for i,x in enumerate((before,after,direct)):
                    risk[i]+=w*(x*d-target)**2
                changed+=before!=after
                count+=1
                if (after*d-target)**2>(before*d-target)**2:
                    noisy+=1
                domain.update(wire([m,u,a,k,before,after,direct]))
            check(risk[2]<=risk[1]<=risk[0])
            scale=Q**2*d*d*sum(weights)
            if risk[1]<risk[0]:
                improved+=1
                if len(first)<2:
                    first.append([m,u,a,old,new,risk])
            zero+=risk[1]==risk[2]
            peak=max(peak,F(risk[0]-risk[1],scale))
            # Under uniform Beta prior, u|m is uniform, P(A=1|u)=(u+1)/(m+2).
            mult=u+1 if a else m+1-u
            totals_m=[s+mult*r for s,r in zip(totals_m,risk,strict=True)]
            histories+=1
        totals=[s+F(z,(m+1)*(m+2)*scale*121) for s,z in zip(totals,totals_m,strict=True)]
    invalid=0
    for m,u,a,j in product((0,120,121,BAD),(0,120,121,BAD),(0,1,2,BAD),(0,1,2,3,BAD)):
        if not (u<=m<=120 and a<2 and j<3):
            check(fn["projecthead"](m,u,a,j)==BAD)
            invalid+=1
    check(len(seen)==7502 and histories==14762 and count==3*histories and improved>0)
    return dict(states=len(seen),histories=histories,invalid=invalid,cases=count,
                improved_histories=improved,changed=changed,worse_components=noisy,
                no_gate_cost_histories=zero,weighted_excess=list(map(str,totals)),
                peak_gain=str(peak),first=first,domain_sha256=domain.hexdigest())


if __name__=="__main__":
    handles=[]
    sys.stdout.buffer.write(wire(test(load(Path(sys.argv[1]),handles))))
