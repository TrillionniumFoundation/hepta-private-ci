"""Vary only the event duration, with the stored integer field kept fixed. No targets used."""
from consume import *
import math
def lookup(d,dt):
    x=signed(np.arange(1<<d),d)
    a=np.ones(len(x))
    b=np.full(len(x),.375)
    memory=ThetaMemory(backend='q24')
    for i,drive in enumerate(x.T):
        b,a=advance(drive,b,a,dt[i])
        t=memory.step(b,dt[i])
    return q(np.stack((4*(b-.375),2*(.75-a),4*(t-.375)),axis=1))
def encode_rows(z):
    # Sparse history evaluation via the same finite transition alphabet, in integer arithmetic.
    priors=np.array([UNIT if S.source(a%16,a//16) else -UNIT for a,w,h in z],np.int64)
    W=decode(models()[0])
    G=np.array([W.get(a,[0]*76) for a,w,h in z],np.int64)
    old=signed([w for a,w,h in z],15)
    priors+=np.sum(q(np.column_stack([np.ones(len(z)),old]))*G[:,:16],axis=1)
    data={}
    for d in (2,3,4):
        idx=[i for i,(_,_,hist) in enumerate(z) if len(hist)==d]
        H=signed([z[i][2] for i in idx],C)
        data[d]=(idx,np.sum((H>0)*(1<<np.arange(d))[None,:,None],axis=1))
    def trial(ds,reverse=False):
        v=priors.copy()
        for d,(idx,t) in data.items():
            lut=lookup(d,ds)
            if reverse:
                reverse_order=np.array([int(format(p,'0%db'%d)[::-1],2) for p in range(1<<d)])
                lut=lut[reverse_order]
            features=lut[t].transpose(0,2,1).reshape(len(idx),-1)
            v[idx]+=np.sum(features*G[idx,16:],axis=1)
        return v
    return trial
def test(root,t,key):
    z=public(root,t)[0]
    probe=encode_rows(z)
    nominal=probe([DT]*4)
    assert sha(nominal.astype('<i8').tobytes())==js(D/(key+'.json'))['checks']['field']['raw']
    m=float(abs(nominal).min()/UNIT)
    E=guard(76)
    radius=(m-2*E)/(CAP*4*(1+1/(math.e*.30)))
    assert radius>4*2e-6
    report={}
    for delta in (2e-6,.10):
        changes=[]
        gap=[]
        any_flip=np.zeros(len(z),bool)
        for P in itertools.product([-delta,delta],repeat=4):
            v=probe([DT+p for p in P])
            diff=np.sign(v)!=np.sign(nominal)
            any_flip|=diff
            changes.append(int(diff.sum()))
            gap.append(float(abs(v-nominal).max()/UNIT))
        if delta<1e-5:assert max(changes)==0
        report[str(delta)]=dict(profiles=len(changes),max_flips=max(changes),impacted_total=int(any_flip.sum()),largest_gap=max(gap))
    report['reverse_order']=int(sum(np.sign(nominal)!=np.sign(probe([DT]*4,True))))
    report['total_duration_radius']=radius
    return report
if __name__=='__main__':
    root=Path(sys.argv[1]).resolve()
    print(pack({t:test(root,t,k) for t,k in [('dev','DEV'),('new','BLIND')]}).decode())
