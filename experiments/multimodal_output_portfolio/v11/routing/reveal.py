"""Optimal paid, sequential public bits with residual private recourse."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"v10/choice"))
from sharing import START,BITS,ETA,OPEN,TREES,D,law,tables,np,json,product
# BEGIN
from functools import lru_cache

H=np.array(list(product(range(3),repeat=4)),dtype=int)
PLACE=np.array([27,9,3,1])
assert (H@PLACE==np.arange(81)).all()
LEVEL=(H!=0).sum(1)
MASK=(H!=0)@np.array([1,2,4,8])
CHILD=[[(k,i+PLACE[k],i+2*PLACE[k]) for k in np.where(h==0)[0]] for i,h in enumerate(H)]
NOISE=(0.,.02,.10,.20,.35,.50)
FEE=(0.,.002,.008,.02,.05)

@lru_cache(None)
def maps(mask):
    # Each block's local rule consists of two indices for the remaining 3 heads.
    # For a publicly revealed block just repeat one index for both entries.
    choices=[(0,4,8) if mask>>j&1 else range(9) for j in range(4)]
    return np.array(list(product(*choices)),dtype=np.int16)

def kernels(loss,e):
    if not 0<=e<=.5:
        raise ValueError("noise")
    prob=e**D*(1.-e)**(4-D)
    u=np.exp(ETA*loss/4)
    f=np.empty((4,2,3,16))
    for i in range(4):
        a=u[OPEN[TREES[OPEN,0]==i]]
        for b in range(2):
            f[i,b]=(a*(BITS[:,i]==b))@prob.T
    return prob,f

def stops(prior,loss,noise,weights=None):
    # A single noise parameter is sampled once per episode, outside all decisions.
    weights=np.ones(len(noise))/len(noise) if weights is None else np.asarray(weights)
    if len(weights)!=len(noise) or np.min(weights)<0 or abs(weights.sum()-1.)>1e-12:
        raise ValueError("invalid mixture")
    base=[kernels(loss,e) for e in noise]
    p=np.kron(weights,prior)
    f=np.concatenate([u for _,u in base],axis=-1)
    prob=np.concatenate([u for u,_ in base])
    v=np.empty((81,35))
    rules=np.empty((81,35,4),int)
    reach=np.empty_like(v)
    # For each block, probability times conditional exponential loss given a public digit.
    g=np.empty((3,len(p),4))
    g[0]=1.
    g[1]=prob@ (1-BITS)
    g[2]=prob@BITS
    parts=np.stack([np.repeat(f[:,0],3,axis=1)+np.tile(f[:,1],(1,3,1)),
                    np.repeat(f[:,0],3,axis=1),np.repeat(f[:,1],3,axis=1)])
    for i,h in enumerate(H):
        choices=maps(int(MASK[i]))
        reach[i]=np.prod(np.stack([g[t][:,START[:,b]].T for b,t in enumerate(h)]),axis=0)@p
        # All first measurements remain labelled. Enumerate local maps, never hidden states.
        # Loop over starts in bounded batches to keep peak memory independent of prior support.
        size=max(1,1_200_000//(len(choices)*len(p)))
        for l in range(0,35,size):
            a=START[l:l+size]
            x=parts[h[0],a[:,None,0],choices[:,0]]
            for j in range(1,4):
                x*=parts[h[j],a[:,None,j],choices[:,j]]
            val=x@p
            idx=np.argmax(val<=val.min(1,keepdims=True)+2.e-15,axis=1)
            v[i,l:l+size]=val[np.arange(len(a)),idx]
            rules[i,l:l+size]=choices[idx]
    assert np.allclose(reach[0],1.)
    return v,rules,reach

def select(cost):
    return int(np.argmax(cost<=cost.min()+1e-13))

def price(book,fee,cap=4,linear=False):
    v,rule,reach=book
    if not 0<=cap<=4 or fee<0:
        raise ValueError("cap or fee")
    # linear=False charges fees inside the path loss. True prices expected traffic.
    terminal=v+fee*LEVEL[:,None]*reach if linear else v*np.exp(ETA*fee*LEVEL[:,None])
    dp=terminal.copy()
    traffic=LEVEL[:,None]*reach
    nxt=np.full(dp.shape,-1,int)
    for i in reversed(range(81)):
        if LEVEL[i]>=cap:
            continue
        for k,l,r in CHILD[i]:
            cand=dp[l]+dp[r]
            improve=cand<dp[i]-2e-15
            dp[i,improve]=cand[improve]
            nxt[i,improve]=k
            traffic[i,improve]=(traffic[l]+traffic[r])[improve]
    fixed=np.stack([terminal[MASK==m].sum(0) for m in range(16)])
    fixed[[m.bit_count()>cap for m in range(16)]]=np.inf
    m,b=divmod(select(fixed.ravel()),35)
    j=select(dp[0])
    def visit(i):
        k=int(nxt[i,j])
        if k<0:
            return [i,*rule[i,j].tolist()]
        l=i+int(PLACE[k])
        return [i,k,visit(l),visit(l+int(PLACE[k]))]
    val=float(dp[0,j])
    assert val<=fixed[m,b]+2e-13
    return dict(start=j,tree=visit(0),value=val,traffic=float(traffic[0,j]),
                static=float(fixed[m,b]),mask=m,static_start=b)

def replay(prior,loss,e,plan,fee=0.):
    """Integrate all 16 public bit vectors independently of the pricing recursion."""
    prob,f=kernels(loss,e)
    a=START[plan["start"]]
    total=0.
    mass=np.zeros(5)
    by_signal=[]
    for bits in BITS:
        node=plan["tree"]
        i=d=0
        while len(node)==4:
            assert node[0]==i
            j=node[1]
            assert H[i,j]==0
            node=node[2+bits[j]]
            i+=(1+bits[j])*PLACE[j]
            d+=1
        assert node[0]==i and len(node)==5
        second=[(r%3 if b else r//3) for r,b in zip(node[1:],bits)]
        w=f[a,bits,second]
        total+=np.prod(w,axis=0)@prior*np.exp(ETA*fee*d)
        mass[d]+=np.prod(prob@(BITS[:,a]==bits),axis=1)@prior
        by_signal.append([i,(np.array(second)+(np.array(second)>=a)).tolist()])
    assert abs(mass.sum()-1.)<1e-12
    return float(total),mass,by_signal

def study(noise=NOISE):
    prior,w=law()
    _,loss=tables(w)
    rows=[]
    for p,t in zip(prior,loss):
        group=[]
        for e in noise:
            record=stops(p,t,[e])
            vals=[]
            for fee in FEE:
                plan=price(record,fee)
                result,mass,_=replay(p,t,e,plan,fee)
                assert abs(plan["value"]-result)<1e-12
                assert abs(plan["traffic"]-mass@np.arange(5))<1e-12
                vals.append([np.log(plan["value"])/ETA,np.log(plan["static"])/ETA,
                             plan["traffic"],plan["mask"].bit_count()])
            group.append(np.array(vals))
        rows.append(group)
    x=np.array(rows)
    return {"noise":list(noise),"fee":list(FEE),"mean":x.mean(0).round(11).tolist(),
            "strict":(x[:,:,:,0]+1e-9<x[:,:,:,1]).sum(0).tolist()}
# END
