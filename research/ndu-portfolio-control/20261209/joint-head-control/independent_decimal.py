"""Independent 65-digit reconstruction, without importing the original solver or network."""
from collections import defaultdict
from decimal import Decimal as D, localcontext
import hashlib
import json
from pathlib import Path
import sys
import numpy as np

R=lambda p:json.loads(p.read_bytes())
A=('shared','image','audio','video','text')
def tensor_distance(x,y):
    d=D(0)
    for k,n in [('image',255),('audio',32767),('video',255)]:
        z=x[k].astype(np.int64)-y[k].astype(np.int64)
        d+=D(int(np.sum(z*z,dtype=np.int64)))/D(n*n*z.size)
    return d


def bands(d):
    return [(t*(-d)).exp() for t in [D(50),D(50)/9,D(1)/2]]


def atom(z,target,s):
    q=[];maxp=[]
    for row,y in zip((z[:63],z[63:]),target['text'],strict=True):
        f=[D.from_float(float(a)) for a in row]
        delta=[x-f[int(y)] for x in f]
        a=[(s*v).exp() for v in delta];den=sum(a)
        q.append([x/den for x in a])
        # Maximizing target matches lowers the terminal inverse value.
        maxp.append(1/sum((min(v/2,2*v)).exp() for v in delta))
    return q,maxp


def terminal(p1,p2,values):
    return p1*p2*values[0]+(p1*(1-p2)+(1-p1)*p2)*values[1]+(1-p1)*(1-p2)*values[2]


def main(t,out):
    tokens=t/'joint-head-control-v1/decoder-coordinates-v2'
    root=t/'run';sol=t/'joint-head-control-v1/solved-v2'
    fit=R(sol/'FIT.json');policy=R(sol/'FIT-POLICY.json');test=R(sol/'FROZEN-TEST.json')
    words=[tuple(v) for v in R(root/'words.json')]
    with np.load(root/'target.npz') as f:target={k:f[k] for k in f.files}
    report={}
    with localcontext() as ctx:
        ctx.prec=65
        discounts=[bands(D(i)) for i in range(3)]
        for fold in ('fit','test'):
            meta=[R(root/fold/f'seed-{j:02d}.json') for j in range(16)]
            logits=np.load(tokens/(fold+'.npz'))['logits']
            groups=defaultdict(list);table={};point={};lower={};qstar={};obsstar={}
            ids=[]
            for j in range(16):
                h=()
                while len(h)<3:
                    a=policy.get(json.dumps(h,separators=(',',':')),'stop')
                    if a=='stop':break
                    word=tuple(e[0] for e in h)+(a,);i=words.index(word)
                    h+=((a,meta[j]['records'][i]['events'][-1]),)
                selected=words.index(tuple(a for a,b in h));ids.append(selected)
                with np.load(root/fold/f'seed-{j:02d}-observations.npz') as f:obs={k:f[k] for k in f.files}
                for i,w in enumerate(words):
                    r=meta[j]['records'][i];h=tuple(zip(w,r['events']));groups[h].append(j)
                    val={k:v[i] for k,v in obs.items()}
                    dt=tensor_distance(val,target);base=bands(dt)
                    kk=[sum(a*b for a,b in zip(base,dk))/3 for dk in discounts]
                    zv=[1/(1+x+D(190-r['cost'])/760) for x in kk]
                    q,pmax=atom(logits[j,i],target,D(2))
                    ps=[v[int(y)] for v,y in zip(q,target['text'])]
                    point[h,j]=terminal(*ps,zv);lower[h,j]=terminal(*pmax,zv)
                    if i==selected:qstar[j]=q;obsstar[j]=val
            def dp(values,trained):
                v={}
                for h,js in sorted(groups.items(),key=lambda x:-len(x[0])):
                    alternatives={'stop':sum(values[h,j] for j in js)/len(js)}
                    if len(h)<3:
                        for a in A:
                            ch=[c for c in (h+((a,0),),h+((a,1),)) if c in groups]
                            z=sum(len(groups[x])*v[x] for x in ch)/len(js)
                            alternatives[a]=z/(1+z/16)
                    v[h]=alternatives[policy.get(json.dumps(h,separators=(',',':')),'stop')] if trained else min(alternatives.values())
                return v[()]
            w=dp(point,True);l=dp(lower,False)
            def k(i,j):
                c=bands(tensor_distance(obsstar[i],target if j is None else obsstar[j]))
                if j is None:q=[v[int(y)] for v,y in zip(qstar[i],target['text'])]
                else:q=[sum(a*b for a,b in zip(v,y)) for v,y in zip(qstar[i],qstar[j])]
                return terminal(*q,[sum(a*b for a,b in zip(c,dk))/3 for dk in discounts])
            risk=1+sum(k(i,j) for i in range(16) for j in range(16))/256-2*sum(k(i,None) for i in range(16))/16
            expected=(fit['fit'] if fold=='fit' else test)['joint']
            for val,key in ((w,'W_interval'),(risk,'R_interval')):
                a,b=map(D.from_float,expected[key]);assert a<=val<=b
            if fold=='fit':assert D.from_float(fit['W_lower'])<=l<=w<=D.from_float(fit['W_upper'])
            assert ids==expected['terminals']
            report[fold]={'all_atoms':16*156,'observed_histories':len(groups),'all_interval_optimistic_W':str(l),
                          'deployed_W':str(w),'deployed_R':str(risk),'deployed_U':str(1/w),'selected_ids':ids}
    result={'direct_decimal_digits':65,'model_imports':0,'original_solver_imports':0,
            'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'fits':report}
    out.write_text(json.dumps(result,indent=2)+'\n');print(result,flush=True)


if __name__=='__main__':main(*(Path(z) for z in sys.argv[1:]))
