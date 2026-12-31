"""Hot handover at the certified horizon. No external history bits kept at handover."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from memory_field import child,event,parent,BASE,json,np,sha,copy_host

def family(source,library):
    m=parent(source)
    from tools.hcsn.leased_stem_20261230.hia_kernel import NativeAffineStep
    native=NativeAffineStep(library)
    weights=json.loads((BASE/'memory_weights.json').read_bytes())
    roles={key:child(m,weights['projections']['joint'],which)for key,which in weights['parameters'].items()}
    assert all(x.identity==weights['versions'][name]for name,x in roles.items())
    return m,native,roles
def advance(model,state,bit,native):
    _,q,_=model.step(event(bit),state,native=native,elapsed=1.)
    y,q,_=model.step(event(None),q,native=native,elapsed=1.)
    assert not q.receipt and q.receipt_cursor==-1
    return q,(128 if y[4]>0 else 0)|(64 if y[5]>0 else 0)
class Relay:
    def __init__(self,model,native,columns=False,cached=True):
        self.model=model;self.native=native;self.mask=128 if columns else 192
        self.initial=model.initial()
        self.cached=cached
        self.memo={}
        self.writes=0;self.moves=0;self.handoffs=0;self.calls=0
    def move(self,state,bit):
        self.moves+=1
        if self.cached:
            # Retain the object to prevent address reuse. A state is immutable and one engine has one model.
            key=id(state),bit
            if key in self.memo:
                source,dest,val=self.memo[key];assert source is state
                return dest,val
        self.calls+=1
        nxt,val=advance(self.model,state,bit,self.native)
        if self.cached:self.memo[key]=(state,nxt,val)
        return nxt,val
    def push(self,state,bit):
        self.writes+=1
        if state.cursor not in range(0,16,2):raise ValueError('certified lease exhausted')
        q,val=self.move(state,bit)
        if q.cursor==16:
            self.handoffs+=1
            nxt,latest=self.move(self.initial,bit)
            if (val^latest)&128:raise ValueError('handoff disagreement')
            q=nxt
        return q,val&self.mask
    def stats(self):
        return dict(writes=self.writes,transitions=self.moves,fresh=self.handoffs,
            physically_evaluated=self.calls,entries=len(self.memo))
def test(source,library):
    m,n,roles=family(source,library)
    row=roles['row'];col=roles['column']
    # Exhaust every branch to a handover and the second subsequent event with native transitions.
    def full(model,mask):
        engine=Relay(model,n,mask==128)
        paths=[(engine.initial,0)]
        per=[]
        for _ in range(10):
            nxt=[];fail=0
            for state,prior in paths:
                for bit in (0,1):
                    target=(128*bit)|(prior>>1)
                    q,y=engine.push(state,bit);fail+=y!=(target&mask)
                    nxt.append((q,target))
            paths=nxt;per.append(fail)
        assert not any(per)and len(engine.memo)==510
        return dict(paths=per,**engine.stats())
    ctrl={'row':full(row,192),'column':full(col,128)}
    # Nonperiodic and long constant stretches are deterministic probes, not labels for candidate selection.
    L=65536
    stream=np.r_[np.zeros(89),np.ones(96),np.arange(117)%2,
        [j.bit_count()&1 for j in range(L-302)]].astype('i1')
    mem=Relay(row,n);old=mem.initial
    y=0;trace=[]
    for b in stream.tolist():
        old,r=mem.push(old,b)
        y=((y>>1)|(128*b))&192
        assert r==y
        trace.append(r)
    assert mem.handoffs==(L-1)//7
    direct=Relay(row,n,cached=False)
    s=direct.initial
    for b,want in zip(stream[:512].tolist(),trace[:512],strict=True):
        s,value=direct.push(s,b)
        assert value==want
    return dict(exhaustive=ctrl,continuous=mem.stats(),uncached=direct.stats(),output=sha(bytes(trace)),native=n.calls)
if __name__=='__main__':print(json.dumps(test(*sys.argv[1:]),indent=1,sort_keys=True))
