"""Least reachable extrema for one-scalar, monotone fixed-point projections."""
from pathlib import Path
import sys,json
from collections import deque
sys.path.insert(0,str(Path(__file__).resolve().parent))
from span_runtime import *

def fp_rows(rows,p,nearest):
    # Use the second native slot only as an immutable scale s=2**p.
    # Pre-evaluate ready=1/2 at every incoming event, not every internal tick.
    s=1<<p
    assert 2<=p<=23
    coeff=[]
    for d,g,c,a,r in rows:
        v=c+g/2
        if nearest:
            coeff.append((round(d*K),round(v*K)+(K//(2*s)),0,K,0))
        else:
            coeff.append((int(d*s)*(K//s),int(v*s)*(K//s),0,K,0))
    assert all(min(x)>=0 and (x[0]+x[1])*s//K<=s for x in coeff)
    return tuple(coeff)

def closures(coeff,p):
    s=1<<p
    edges=[(dt,op,0)for op in range(4)for dt in range(LIMIT+1)]
    def jump(b,e):
        d,g,*_=coeff[atom(*e)*(LIMIT+1)+min(LIMIT,e[0])]
        return (d*b+g*s)//K
    b0=jump(s//2,RESET)
    lower={};upper={};pending=deque([(0,b0,(RESET,))])
    updates=0
    while pending:
        state,b,path=pending.popleft()
        if state in lower and lower[state][0]<=b<=upper[state][0]:continue
        if state not in lower or b<lower[state][0]:lower[state]=b,path
        if state not in upper or b>upper[state][0]:upper[state]=b,path
        updates+=1
        for e in edges:
            y=fsm(state,e)
            v=jump(b,e)
            if y not in lower or v<lower[y][0]or v>upper[y][0]:pending.append((y,v,(*path,e)))
    assert len(lower)==len(upper)==2*H+3
    for state in lower:
        for ext in (lower,upper):
            b,path=ext[state]
            obs=list(integer(path,(s,0),coeff,start=(s//2,s)))
            assert b==obs[-1][0] and all(x[1]==s for x in obs)
            for e in edges:
                y=fsm(state,e)
                assert lower[y][0]<=jump(b,e)<=upper[y][0]
    a=min(lower[i]for i in range(1,H+2))
    b=max(upper[i]for i in range(H+2,2*H+3))
    zlo,zhi=lower[0],upper[0]
    ok=zhi[0]<a[0]and b[0]<zlo[0]
    rec=dict(envelope=[b[0],zlo[0],zhi[0],a[0]],updates=updates,possible=ok)
    if not ok:
        left,right=(b,zlo)if b[0]>=zlo[0]else(zhi,a)
        rec['impossible']=[dict(code=value,path=seq,requires=list(direct(seq))[-1])for value,seq in (left,right)]
    return rec

class Projected(Span):
    def __init__(self,so,header,w,p):
        self.scale=1<<p
        super().__init__(so,header,w)
    def reset(self):
        self.state=self.scale//2,self.scale
        assert self.chunk([RESET])[-1]==0

def run(root,so):
    assert __debug__
    core,mq=attach(root)
    hold,_,_,ops=init(core)
    rows=profiles(hold,ops)
    cut=cutoffs(hold,ops)
    results={}
    for nearest in (False,True):
        stats={}
        for p in range(2,24):
            coeff=fp_rows(rows,p,nearest)
            rec=closures(coeff,p)
            hi,lo=(int(v*(1<<p))for v in cut)
            m,u,v,n=rec['envelope']
            rec['direct_cutoffs']=m<lo<=u and v<=hi<n
            stats[p]=rec
        best=min(p for p,r in stats.items()if r['possible'])
        direct_p=min(p for p,r in stats.items()if r['direct_cutoffs'])
        coeff=fp_rows(rows,best,nearest)
        s=1<<best
        m,u,v,n=stats[best]['envelope']
        assert 0<m<u<=v<n<s
        header=v,u
        # Native execution starts with b=s/2 and a constant r=s.
        bank=Projected(so,header,coeff,best)
        bank.state=s//2,s
        data=[]
        for a,k in [(3,0)]+[(o,k)for o in (1,2)for k in range(H+1)]:
            for dt in (*range(33),255,2**64-1):
                for tag in range(4):
                    for neg in range(2):
                        data.extend((RESET,(0,a,0),(k,0,0),(dt,tag,neg)))
        buf=np.array(data,dtype='<u8')
        obs=np.vstack([bank.apply(buf[t:t+1536])for t in range(0,len(buf),1536)])
        assert (obs[:,1]==s).all() and np.array_equal(obs[:,2],list(direct(data)))
        assert np.array_equal(obs,np.array(list(integer(data,header,coeff,start=(s//2,s))),dtype='u8'))
        results['round' if nearest else 'truncate']=dict(p=best,fixed=direct_p,stats=stats,
                    native=len(buf),bank=sha(encode(header,coeff)),thresholds=header)
    return dict(results=results,source=sha(Path(__file__).read_bytes()))
if __name__=='__main__':print(json.dumps(run(*(Path(a).resolve()for a in sys.argv[1:])),sort_keys=True,separators=(',',':')))
