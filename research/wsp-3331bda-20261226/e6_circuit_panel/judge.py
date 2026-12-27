"""One targeted repeat for ambiguous correction masks, signed pair for ties."""
from dual import *


def query_options(frames,obs,bases):
    for k,block in enumerate(bases):
        if len(block)<2:continue
        y,r=data(obs.y[k],obs.bits,k)
        skipped=[]
        for f in block:
            possibilities=[i for i in range(len(y))if np.array_equal(
                    np.delete(y,i),f.y)and np.array_equal(np.delete(frames[k].H,i,axis=0),f.data.H)]
            if len(possibilities)!=1:return
            skipped.append(possibilities[0])
        # A clean stream would survive all 51 omitted-row hypotheses.
        if len(block)==len(y):continue
        for i in sorted(skipped):
            g=frames[k].take([i])
            intervals=[tuple(float(u[0])for u in scores(f,g))for f in block]
            if k==0:intervals=[tuple(float(np.tanh(v/2))for v in bounds)for bounds in intervals]
            delta=min(max(lo2-hi1,lo1-hi2)for (lo1,hi1),(lo2,hi2)in
                      combinations(intervals,2))
            if delta>4*2.**-obs.bits:
                yield k,i,skipped,intervals
                break


def retry(obs,frames,bases,reader):
    # At log-creation time only. No fitting or reward comparison is allowed.
    pick=next(query_options(frames,obs,bases),None)
    if pick is None:return bases,None
    k,i,skipped,intervals=pick
    code=reader(k,i)
    delta=1.5*2.**-obs.bits+1.e-10
    valid=[z for z,(l,h)in enumerate(intervals)if l-delta<=code*2.**-obs.bits<=h+delta]
    if len(valid)!=1:return None,dict(reason='unresolved reading')
    other=bases.copy()
    other[k]=[bases[k][valid[0]]]
    return other,dict(group=k,index=i,omitted=skipped,intervals=intervals,
                      reading=code,chosen=skipped[valid[0]])


def certify_again(t,p,bases,sensor):
    lo=p['lo'].copy();hi=p['hi'].copy()
    for j in range(0,len(t.x),48):
        selection=slice(j,j+48)
        a,b=conjunction(bases,sensor.image(t.x[selection]))
        lo[selection]=np.maximum(lo[selection],a)
        hi[selection]=np.minimum(hi[selection],b)
    return dict(points=separation(t,lo,hi),lo=lo,hi=hi)


def coefficient_box(f):
    # Tight product interval, preserving signs rather than symmetrizing.
    center,add,impact=transfer(f.left,f.data,f.y,f.r,np.eye(49))
    radius=(add+impact@f.cap)*(1.+1.e-9)+1.e-12
    low=np.maximum(-f.cap,center-radius)
    high=np.minimum(f.cap,center+radius)
    assert (low<=high).all()
    return (low+high)*.5,(high-low)*.5+1.e-13


def pair_gap(poly,query,bases,which=1,adjust=(0.,0.),extra=None):
    # z_wait - z_read = 2*z_wait - z_waitplusread.
    assert which in (1,2)
    if len(bases[1])!=1 or len(bases[2])!=1:return -np.inf
    center=0.;width=0.
    direction=np.zeros_like(query.S[0])
    for k,a,z in [(1,2.,adjust[0]),(2,-1.,adjust[1])]:
        if k==2 and extra is not None:
            center+=a*(extra*2.**-24)
            width+=abs(a)*(1.5*2.**-24+1.e-11)
            continue
        f=bases[k][0]
        u,v=coefficient_box(f)
        s=f.data
        lam=line(f,query.H@f.left)[0]+z*f.null
        h=query.H[0]-lam@s.H
        c=np.einsum('i,ijk->jk',lam,s.S)-query.S[0]
        tail=abs(lam)@s.E+query.E[0]
        signal=abs(lam)@s.radius()+query.radius()[0]
        center+=a*(lam@f.y+h@u)
        direction+=a*c*u[:48,None]
        uncertainty=abs(lam)@f.r+tail@f.cap[:48]+abs(h)@v
        uncertainty+=abs(c).sum(axis=1)@v[:48]
        uncertainty+=1.e-12*(signal@f.cap[:48])
        uncertainty+=1.e-12*(1.+abs(lam)@(1.+abs(f.y)))*(1.+sum(f.cap))
        width+=abs(a)*uncertainty
    sign=1 if which==1 else -1
    worst=sum(poly.one(-sign*row,j)for j,row in enumerate(direction))
    return float(sign*center-width-abs(width)*1.e-9-worst-1.e-10)


def strategy(info,t,p,obs,reader):
    sensor=Projection(*info)
    frames=output_frames(sensor,obs)
    bases=plausible(frames,obs)
    revised,detail=retry(obs,frames,bases,reader)
    if revised is None:return None,dict(query=detail,reason='unresolved')
    new=p if detail is None else certify_again(t,p,revised,sensor)
    stats,alt=new['points']
    margins=stats.copy()
    audit=[]
    poly=Slice(info)
    for i in np.flatnonzero(stats<=1.e-10)[:4]:
        a=int(t.act[i])
        if a not in (1,2):continue
        rivals=np.flatnonzero(t.legal[i]&(new['hi'][i]>=new['lo'][i,a]-1.e-10))
        if set(rivals)!={1,2}:continue
        bound=pair_gap(poly,sensor.image(t.x[i:i+1]),revised,a)
        if not np.isfinite(bound):continue
        # Also keep the minimum against every other legal competitor.
        others=t.legal[i].copy()
        others[[1,2]]=False
        floor=new['lo'][i,a]-max(new['hi'][i,others])
        margins[i]=max(stats[i],min(bound,floor))
        audit.append([int(i),float(stats[i]),float(margins[i])])
    return (margins,alt),dict(query=detail,targets=audit,LP=poly.trials,checked=poly.success)


def auditor_reader(ref,obs,seed=1777):
    # The simulator supplies a single repeated public reading to the protocol.
    def read(k,i):
        H=design(ref['network'],[[obs.x[k,i]]])[0,0]
        z=H@effective(ref['network'])[k]
        val=np.tanh(.5*z)if k==0 else z
        return int(np.rint(val*2.**obs.bits)+np.random.default_rng(seed).integers(-1,2))
    return read


def main():
    held=worlds.sample(SECOND,96,'new-real-front')
    cfg=make_parent(0)[0]
    q=all_designs(cfg)['early128']
    x=columns(cfg,q)[1]
    prev=read(AREA/'fixed.json')
    results={}
    for index,k in enumerate(NAMES):
        if prev[k]['shared']['unknown']==0:continue
        ref=make_parent(index)[0]
        front,info=old_front(ref,index,q,x)
        obs=output(ref,index,probes(SEEDS[0],52))
        recovered=head(front,obs)
        t=trace(held,recovered)
        trial=proof(Projection(*info),obs,t)
        stats,meta=strategy(info,t,trial,obs,auditor_reader(ref,obs))
        actual=audit(t,trial,ref)
        assert np.all(stats[0]<=actual[0]+1.e-12)
        result=dict(**meta,after=summary(t,stats))
        print(k,result,flush=True)
        results[k]=result
    write('judge.json',results)


if __name__=='__main__':main()
