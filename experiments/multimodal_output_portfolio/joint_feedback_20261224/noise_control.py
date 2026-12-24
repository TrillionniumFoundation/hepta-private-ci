"""Planning and exact stress for at most two binary symmetric channel uses."""
import math
import numpy as np
from clarify_control import World,PLANS,FIXED,INDEX,HIST,MASK,VALUE,FEE,require
from action_metrics import weights

GRID=(0.,.05,.1,.2,.3,.5)


def probabilities(e):
    return np.array([(1-e)**2,e*(1-e),e*(1-e),e*e])


def maximum(c,r=.20):
    # Costs at the four possible flip pairs, regardless of which flips are consumed.
    a=c[...,0]
    b=c[...,1]+c[...,2]-2*a
    d=c[...,3]-b-a
    t=np.clip(-.5*b/np.where(d<0,d,-1.),0.,r)
    return np.maximum.reduce([a,a+r*(b+r*d),a+t*(b+t*d)])


def initial_interval(c,stop,end=.5):
    # First endpoint of the component containing zero of {e : L(e) < stop}.
    a=c[0]-stop
    b=c[1]+c[2]-2*c[0]
    d=c[3]-b-c[0]
    if a>=0:
        return 0.
    points=[0.,end]
    if d<0 and 0<-.5*b/d<end:
        points.insert(1,-.5*b/d)
    for l,h in zip(points,points[1:]):
        if a+h*(b+h*d)>=0:
            for _ in range(52):
                mid=(l+h)/2.
                if a+mid*(b+mid*d)<0:
                    l=mid
                else:
                    h=mid
            return h
    return end


class Noisy:
    def __init__(self,world):
        self.w=world
        self.pay=np.exp(-world.gain)
        self.depth=np.array([m.bit_count() for m in MASK])[:,None]
        count=np.array([i.bit_count() for i in range(16)])
        self.errors=count[(world.id[:,None,:]^VALUE[:,None])&MASK[:,None]]
        self.leaf=[]
        for i,a,b in PLANS:
            if i is None:
                self.leaf.append([(0,33)])
                continue
            pairs=[]
            for bit,j in enumerate((a,b)):
                base=INDEX[1<<i,bit<<i]
                if j is None:
                    pairs.append((base,41+FEE[i]))
                else:
                    for y in (0,1):
                        pairs.append((INDEX[(1<<i)|(1<<j),(bit<<i)|(y<<j)],40+FEE[i]+FEE[j]))
            self.leaf.append(pairs)

    def fit(self,p,e):
        require(0<=e<=.5 and p.shape==self.w.shape,'channel')
        m=p[:,None,:]*(e**self.errors)*((1-e)**(self.depth-self.errors))
        cost=m@self.pay
        decoded=cost.argmin(-1)
        stop=cost.min(-1)
        matrix=np.stack([sum(math.exp(c/256)*stop[:,h] for h,c in cases) for cases in self.leaf],1)
        routes=dict(stop=np.zeros(len(p),int),preset=matrix[:,:len(FIXED)].argmin(1),
            feedback=matrix.argmin(1))
        return decoded,matrix,routes

    def values(self,dec,root):
        w=self.w
        shape=w.shape+(4,)
        chosen=np.empty(shape,int)
        cost=np.empty(shape,int)
        # The two exogenous flips are indexed by order of purchase, never by truth.
        for i,a in enumerate(root):
            first,b,c=PLANS[int(a)]
            if first is None:
                cost[i]=33
                chosen[i]=dec[i,0]
                continue
            for flip in range(4):
                signal=w.bits[i,:,first]^(flip&1)
                for x,j in enumerate((b,c)):
                    use=signal==x
                    if j is None:
                        cost[i,use,flip]=41+FEE[first]
                        chosen[i,use,flip]=dec[i,INDEX[1<<first,x<<first]]
                    else:
                        cost[i,use,flip]=40+FEE[first]+FEE[j]
                        y=w.bits[i,use,j]^(flip>>1)
                        options=np.array([dec[i,INDEX[(1<<first)|(1<<j),(x<<first)|(t<<j)]]
                                          for t in (0,1)])
                        chosen[i,use,flip]=options[y]
        truth=np.arange(w.k)[None,:,None]
        g=w.gain[np.arange(w.n)[:,None,None],truth,chosen]
        require(cost.min()>=33 and cost.max()<=64,'fee')
        return np.stack((np.exp(cost/256-g),chosen==truth,cost),-1)

    def stats(self,p,y,g,subset):
        idx=np.arange(len(y))
        groups=dict(all=weights(g),nontrivial=weights(g,subset))
        def build(e):
            dec,loss,routes=self.fit(p,e)
            r={}
            for name,route in routes.items():
                table=self.values(dec,route)
                empirical=table[idx,y]
                model=np.einsum('nk,nkft->nft',p,table)
                require(abs(model[:,:,0]@probabilities(e)-loss[idx,route]).max()<2e-12,'replay')
                r[name]=(empirical,model,route)
            return r
        def evaluate(item,e):
            empirical,model,route=item
            prob=probabilities(e)
            r={}
            for k,w in groups.items():
                c,h,f=np.einsum('n,nft,f->t',w,empirical,prob)
                r[k]=dict(ce=-math.log(c),price=float(f),joint=float(h),
                    expected=-math.log(w@model[:,:,0]@prob),start=float(w@(route!=0)))
            return r
        clean=build(0.)
        anchor=build(.2)['feedback']
        curve=anchor[1][:,:,0]
        lo=curve@probabilities(.2)
        hi=maximum(curve)
        require(np.all(hi>=lo-1e-12),'minimax')
        result=[]
        for e in GRID:
            opt=build(e)
            if e==.5:
                require((opt['feedback'][2]==0).all(),'uninformative')
            stats={k:evaluate(v,e) for k,v in opt.items()}
            stats.update(clean=evaluate(clean['feedback'],e),guard=evaluate(anchor,e))
            result.append(dict(error=e,results=stats))
        margins={}
        for k,w in groups.items():
            stop=w@clean['stop'][0][:,:,0]
            def detail(t):
                c=w@t[0][:,:,0]
                return dict(first_end=initial_interval(c,stop[0]),worst=-math.log(float(maximum(c))),
                    coefficients=c.tolist())
            margins[k]=dict(clean=detail(clean['feedback']),guard=detail(anchor),stop=float(stop[0]))
        return dict(grid=result,interval=margins,max_gap=float((hi-lo).max()),
                  unresolved=int(((hi-lo)>1e-10).sum()),mean_gap=float(groups['all']@(hi-lo)))


def test():
    rng=np.random.default_rng(612)
    n,k=7,13
    world=World(rng.integers(2,size=(n,k,4)),rng.integers(5,size=(n,k)))
    h=Noisy(world)
    p=rng.dirichlet(np.ones(k),n)
    y=rng.integers(k,size=n)
    groups=np.arange(n)%3
    q=h.stats(p,y,groups,groups>0)
    check=world.report(p,y,groups,groups>0)
    for mode in ('feedback','stop','preset'):
        require(abs(q['grid'][0]['results'][mode]['all']['ce']-check['scores'][mode]['all']['ce'])
                <1e-12,'reduction')
    err=0.
    for e in (0.,.07,.2,.5):
        dec,matrix,_=h.fit(p,e)
        for j in range(len(PLANS)):
            vals=h.values(dec,np.full(n,j))
            a=np.einsum('nk,nkf,f->n',p,vals[:,:,:,0],probabilities(e))
            err=max(err,float(abs(a-matrix[:,j]).max()))
    c=rng.random((250,4))
    v=maximum(c)
    grid=np.stack([probabilities(e) for e in np.linspace(0,.2,2001)],-1)
    d=v-(c@grid).max(-1)
    require(err<1e-12 and d.min()>-1e-12 and d.max()<1e-8,'quadratic')
    print(dict(plans=65*4*n,error=err,polynomials=len(c)))


if __name__=='__main__':
    test()
