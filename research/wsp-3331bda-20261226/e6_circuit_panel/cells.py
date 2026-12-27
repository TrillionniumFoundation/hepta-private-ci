"""Post hoc selective precision by hidden coordinate instead of whole rows."""
from tier import *


class PerCell(Compact):
    def apply(self,tags):
        tight=self.R-1.5*(2.**-24-2.**-28)
        self.grid=np.where(tags,tight[:,None],self.R[:,None])

    def image(self,X):
        # Keep the coarser independent remainder. Only shrink measured
        # sensitivities for the newly available inliers.
        g=super().image(X)
        return Geometry(g.H,g.S*(self.grid/self.R[:,None]).T[None,:,:],g.E)


class DualCells(Slice):
    def use(self,grid):
        self.grid=grid*(1.+1.e-12)

    def one(self,c,j):
        self.R=self.grid[:,j]
        self.r=dyadic(self.R)
        self.plan.clear()
        return super().one(c,j)


def ordering(frames,bases,x,bad):
    combined=np.zeros_like(x.S[0])
    widths=np.zeros_like(x.S[0])
    for k,factor in ((1,2),(2,-1)):
        f=bases[k][0]
        u,w=coefficient_box(f)
        a=line(f,x.H@f.left)[0]
        c=np.einsum('i,ijk->jk',a,f.data.S)-x.S[0]
        combined+=factor*c*u[:48,None]
        widths+=abs(factor*c)*w[:48,None]
    weight=(abs(combined)+widths).T
    ok=np.ones(weight.shape,bool)
    ok[bad,np.arange(48)]=False
    choices=np.flatnonzero(ok.ravel())
    ordered=choices[np.argsort(-weight.ravel()[choices])]
    return dict(directional=ordered,random=np.random.default_rng(62100879).permutation(choices))


def improve(info,obs,supplied,mask,x,other):
    guard,X,y,theta,j,bits=info
    mixed=y.copy()
    mixed[mask]=supplied
    bundle=guard,X,mixed,theta,j,bits
    sensor=PerCell(*bundle)
    sensor.apply(mask)
    poly=DualCells(bundle)
    poly.use(sensor.grid)
    bases=plausible(output_frames(sensor,obs),obs)
    if bases is None:return None
    return min(pair_gap(poly,sensor.image(x),bases,1),other)


def main():
    idx=NAMES.index('adam')
    ref=make_parent(idx)[0]
    held=worlds.sample(TEST,96,'compact-independent')
    q=controls(ref,TAKE,86,82)
    front,info,_=initial(ref,idx+SHIFT,q,24,82)
    obs=output(ref,idx+SHIFT,assemble(front,q,TAKE))
    t=trace(held,head(front,obs))
    sensor=Compact(*info)
    p=proof(sensor,obs,t)
    i=np.flatnonzero(p['points'][0]<=1.e-10).item()
    assert t.act[i]==1 and p['points'][1][i]==2
    rivals=t.legal[i].copy()
    rivals[[1,2]]=False
    other=float(p['lo'][i,1]-max(p['hi'][i,rivals]))
    assert other>0
    x=t.x[i:i+1]
    frames=output_frames(sensor,obs)
    bases=plausible(frames,obs)
    orders=ordering(frames,bases,sensor.image(x),info[4])
    X=columns(ref,q)[1]
    high,kept,bad=log_front(ref,q,X,idx+SHIFT,28)
    assert np.array_equal(info[1],X[kept]) and np.array_equal(bad,info[4])
    trials={}
    for name,order in orders.items():
        steps=[]
        for count in (0,200,400,600,800,1000,1200,1400,1600,1800,2000,2200,2400,2800,3200,3600,4032):
            tag=np.zeros_like(high,dtype=bool)
            tag.flat[order[:count]]=True
            assert not tag[bad,np.arange(48)].any()
            delta=np.rint((high[tag]-info[2][tag])*2.**28).astype(int)
            assert np.max(abs(delta),initial=0)<=25
            gap=improve(info,obs,high[tag],tag,x,other)
            steps.append([count,6*count,gap])
            print(name,steps[-1],flush=True)
            if gap is not None and gap>1.e-10:break
        trials[name]=dict(steps=steps,order=sha256(canonical(order.tolist())).hexdigest())
    write('cells.json',trials)


if __name__=='__main__':main()
