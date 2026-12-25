"""Independent rational solve and validation of every proof trace or fallback."""
from source import *
import integer as it,certified as cert
from fractions import Fraction as Q
import numpy as np
from collections import Counter

def gauss(M):
    R=[[Q(z) for z in r] for r in M]
    for j in range(8):
        pivot=R[j][j]
        assert pivot>0
        R[j]=[x/pivot for x in R[j]]
        for i in range(8):
            if i!=j:
                a=R[i][j]
                R[i]=[x-a*y for x,y in zip(R[i],R[j],strict=True)]
    return [r[-1] for r in R]

def fixtures():
    for i in [-1,1]:
        for j in [1,3]:
            a=i*((1<<53)+j)
            d=1<<53
            x=a/d
            it.nearest(x,a,d)
            assert not cert.inside([a],d,0,1)
        assert cert.inside([i],1,1,1<<56)
        assert not cert.inside([i],1,1,1<<54)
    K=[[0]*9 for _ in range(8)]
    D=1<<32
    K[7][7]=5*D*D
    K[7][8]=D*D
    try:cert.checked(K,D,0.)
    except ValueError:pass
    else:raise AssertionError('singular system was accepted')
    w,step=cert.checked(K,D,.01,replay=['00'*64]*4)
    assert step==0 and all(w[:7]==0) and w[7]==.2
    return dict(halfway_rejections=4,symmetric_radius_checks=4,singular_rejected=True,zero_proposal_forces_fallback=True)
def main():
    m,t,z,data,groups,budget=load()
    retained=read(ROOT/'RESULTS.json.xz')['records']
    old=read(ROOT/'ROUNDS.json.xz') if (ROOT/'ROUNDS.json.xz').exists() else None
    buckets={r:Counter() for r in REGS}
    local=Counter()
    traces={}
    for g in groups:
        name=g[0]
        for n in [264,200]:
            K,D,rows=it.moments(z[name]['features'],data[:,3],n)
            for reg in REGS:
                r=float(reg);k=name+'/'+str(n)+'/'+reg
                M=it.system(K,D,r)
                answer=it.bareiss(M)
                it.check_solution(M,answer)
                exact=gauss(M)
                assert exact==[Q(a,answer[2]) for a in answer[1]]
                bits=np.array([float(q) for q in exact],dtype='<f8').tobytes()
                assert bits.hex()==retained[k]['correctly_rounded_head']
                values=[]
                w,step=cert.checked(K,D,r,trace=values)
                assert w.astype('<f8').tobytes()==bits
                local[step]+=1
                if old is not None:values=old[k]['values']
                verified=[]
                y,stage=cert.checked(K,D,r,trace=verified,replay=values)
                assert verified==values and y.astype('<f8').tobytes()==bits
                traces[k]=dict(values=values,step=stage)
                count=buckets[reg]
                count['heads']+=1
                count['step_'+str(stage)]+=1
                for kind in ('float','refine','integer'):
                    v=retained[k]['methods'][kind]['correctly_rounded_coefficients']
                    count[kind+'_correct']+=v
                    count[kind+'_all_correct']+=int(v==8)
    total=Counter()
    for v in buckets.values():total.update(v)
    checks=fixtures()
    print(total,dict(local),checks)
    store('ROUNDS.json.xz',traces)
    store('BITS.json',dict(by_lambda={k:dict(v) for k,v in buckets.items()},all=dict(total),
            trace_sha256=m['trace_sha256'],fixture_checks=checks))
if __name__=='__main__':main()
