"""After confirmation: buy precision on existing hidden probes, no held label."""
from short import *


def importance(frames,bases,g):
    combined=np.zeros_like(g.S[0])
    widths=np.zeros_like(g.S[0])
    for k,factor in ((1,2),(2,-1)):
        assert len(bases[k])==1
        f=bases[k][0]
        u,w=coefficient_box(f)
        a=line(f,g.H@f.left)[0]
        c=np.einsum('i,ijk->jk',a,f.data.S)-g.S[0]
        combined+=factor*c*u[:48,None]
        widths+=abs(factor*c)*w[:48,None]
    return (abs(combined)+widths).sum(axis=0)


def refine(case,info,obs,supplied,x,other):
    guard,X,y,theta,j,bits=info
    mixed=y.copy()
    mixed[case]=supplied
    bundle=guard,X,mixed,theta,j,bits
    sensor=Compact(*bundle)
    sensor.R[case]-=1.5*(2.**-24-2.**-28)
    poly=Slice(bundle)
    poly.R=sensor.R*(1+1.e-12)
    poly.r=dyadic(poly.R)
    frames=output_frames(sensor,obs)
    bases=plausible(frames,obs)
    if bases is None:return None
    target=sensor.image(x)
    return min(pair_gap(poly,target,bases,1),other)


def example():
    idx=NAMES.index('adam')
    ref=make_parent(idx)[0]
    held=worlds.sample(TEST,96,'compact-independent')
    q=controls(ref,TAKE,86,82)
    front,info,_=initial(ref,SHIFT+idx,q,24,82)
    calibration=assemble(front,q,TAKE)
    obs=output(ref,SHIFT+idx,calibration)
    item=head(front,obs)
    t=trace(held,item)
    sensor=Compact(*info)
    p=proof(sensor,obs,t)
    unknown=np.flatnonzero(p['points'][0]<=1.e-10)
    assert len(unknown)==1
    i=unknown[0]
    assert t.act[i]==1 and p['points'][1][i]==2
    rivals=t.legal[i].copy();rivals[[1,2]]=False
    other=float(p['lo'][i,1]-max(p['hi'][i,rivals]))
    assert other>0
    x=t.x[i:i+1]
    frames=output_frames(sensor,obs)
    bases=plausible(frames,obs)
    gain=importance(frames,bases,sensor.image(x))
    orders=dict(directional=np.argsort(-gain),random=np.random.default_rng(62100879).permutation(len(gain)),
                reverse=np.argsort(gain))
    # Orders above use only the low-precision log and public queried state.
    X=columns(ref,q)[1]
    high,kept,bad=log_front(ref,q,X,idx+SHIFT,28)
    assert np.array_equal(info[1],X[kept]) and np.array_equal(bad,info[4])
    def fetch(case):
        old=info[2][case]
        block=high[case].copy()
        invalid=case[:,None]==info[4][None,:]
        block[invalid]=old[invalid]
        delta=np.rint((block-old)*2.**28).astype(int)
        assert np.max(abs(delta),initial=0)<=25
        assert np.array_equal(old+delta*2.**-28,block)
        return block,int(np.sum(~invalid))
    choices=[0,4,8,12,16,20,24,28,32,40,48,60,72,85]
    result={}
    for label,order in orders.items():
        trials=[]
        for count in choices:
            case=order[:count]
            y,n=fetch(case)
            gap=refine(case,info,obs,y,x,other)
            trials.append([count,n,6*n,gap])
            print(label,trials[-1],flush=True)
            if gap is not None and gap>1.e-10:break
        result[label]=dict(order=order.tolist(),measurements=trials)
    write('tier.json',dict(methods=result,state=int(i),world=int(t.world[i]),other=other))


if __name__=='__main__':example()
