"""Visit every possible tail length by sampling the rolling physical readout at zero frames."""
import sys,hashlib,json
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bind_slow as s
import evidence_bind_physical as e
from bind_slow import need

def evaluate(tree,build,gap):
    parent,native=e.make(tree,build)
    models,receipts=s.chain(parent)
    old=parent.identity
    # Zero and worst allowed neutral gap. The earlier sign must be overwritten.
    history=[[-1,0],[0,0],[-1,0],[.5,0]]+[[0,0]]*gap+[[0,-.5]]
    def frame(pair):
        x=np.zeros(32,dtype='<f8')
        x[:3]=[*pair,float(any(pair))]
        return x
    events=[frame(v) for v in history]
    empty=frame([0,0])
    rows=[]
    reference=None
    for k,bank in zip([None,*s.RATES],models):
        limit=16384 if k is None else 2*k
        state=bank.initial()
        for point in events:
            _,state,_=bank.step(point,state,native=native)
        z=np.empty((limit,2),dtype='<f8')
        for tick in range(limit):
            y,state,_=bank.step(empty,state,native=native)
            need(y[8]==-y[9] and y[10]==2**-24 and y[4]==-y[5],'scores')
            need(not np.any(y[:4]) and not np.any(y[11:]),'scope')
            z[tick]=[y[9],y[5]]
            if k is not None:
                need(y[6]==float(s.margin(k)),'threshold')
        if reference is None:
            reference=z[:,0].copy()
            need(not np.any(z[:,1]),'unused')
        need(np.array_equal(reference[:limit].view('<u8'),z[:,0].view('<u8')),'old service')
        def view(v,t):
            a=np.flatnonzero(v>t)
            b=np.flatnonzero(v<-t)
            rejected=np.flatnonzero(abs(v)<=t)
            sign=np.flatnonzero(v>0)
            return dict(first_opposite=int(sign[0]+1) if len(sign) else None,
                first_refusal=int(rejected[0]+1) if len(rejected) else None,wrong=len(a),correct=len(b),refused=int(len(v)-len(a)-len(b)),
                first_wrong=int(1+a[0]) if len(a) else None,minimum_signed=float(-v.max()))
        prior=view(z[:,0],2**-24)
        new=view(z[:,1],float(s.margin(k))) if k else None
        need(np.all(z[:64,0]<-2**-24),'old contract')
        if new:
            need(new['correct']==limit,'new service')
        rows.append(dict(k=k,observations=limit,before=prior,after=new,
            state_ticks=state.cursor,old_hash=hashlib.sha256(z[:,0].tobytes()).hexdigest(),
            points=[[i,*z[i-1].tolist()] for i in [1,64,255,1024,4096,8192,16384] if i<=limit]))
    calls=sum(r['state_ticks'] for r in rows)
    need(parent.identity==old and (not native or native.calls==16*calls),'trace')
    return dict(gap=gap,rows=rows,receipts=receipts,backend=parent.backend,forward=calls,
                native=native.calls if native else 0,old=old)
if __name__=='__main__':
    print(json.dumps([evaluate(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else None,gap) for gap in (512,0)],sort_keys=True,separators=(',',':')))
