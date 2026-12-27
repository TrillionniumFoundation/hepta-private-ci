"""Interval tightening at the virtual output rows."""
from guard import *


def contract(h,y,r,delta):
    a=dyadic(h)
    o=dyadic(y)
    d=dyadic(delta)
    raw=dyadic(r+1.e-11)
    left=dyadic(np.linalg.pinv(h))
    null=dyadic(np.linalg.qr(h,mode='complete')[0][:,-1])
    defect=abs(left@a-np.eye(a.shape[1],dtype=object)*(D**2))
    ob=abs(null@a)
    center=left@o
    lo=np.full(len(left),-4*D,dtype=object)
    hi=-lo
    up=lambda t:(t+D-1)//D
    for _ in range(12):
        cap=np.maximum(abs(lo),abs(hi))
        radius=raw+up(d@cap[:48])
        if abs(null@o)>abs(null)@radius+up(ob@cap):return None
        margin=abs(left)@radius+up(defect@cap)
        lo=np.maximum(lo,(center-margin)//D)
        hi=np.minimum(hi,up(center+margin))
        if (lo>hi).any():return None
    upper=lambda v:np.nextafter(np.asarray(v,dtype=float)/float(D),np.inf)
    return upper(np.maximum(abs(lo),abs(hi))),upper(radius)


def tightened(obs,net,guard):
    t=effective(net)
    H=design(net,obs.x)
    sources=[];sizes=[];coeff=[];caps=[]
    for k,h in enumerate(H):
        z=guard.range(lift(obs.x[k]))
        y,r=data(obs.y[k],obs.bits,k)
        coarse=r+4*(1+1.e-9)*z.sum(1)+1.e-11
        viable=exclude(h,y,coarse)
        bound=[]
        choices=[]
        c=[]
        for j in viable:
            used=(np.arange(len(h))!=j)
            envelope=contract(h[used],y[used],r[used],z[used])
            if envelope is None:continue
            cap,radius=envelope
            c.append(cap)
            bound.append(verify_radius(h[used],y[used],radius,t[k]))
            choices.append(Support(h[used],y[used],radius))
        if not choices:return None
        sources.append(choices)
        sizes.append(len(choices))
        coeff.append(max(bound))
        caps.append(np.max(c,axis=0))
    return (sources,sizes,np.asarray(coeff)),np.asarray(caps)


def assess_tighter(held,model,guard,check):
    sources,m=check
    result=evaluate_bounds(held,model,guard,sources,caps=m)
    result['max_cap']=np.max(m,axis=1).tolist()
    return result


def main():
    held=worlds.sample(SECOND,96,'new-real-front')
    ref=make_parent(0)[0]
    q=all_designs(ref)['early128']
    x=columns(ref,q)[1]
    table={}
    for index,name in enumerate(NAMES):
        ref=make_parent(index)[0]
        table[name]={}
        keep=log_front(ref,q,x,index,24)[1]
        guard=Lifted(x[keep])
        for bits in (24,28,32,36):
            assert np.array_equal(keep,log_front(ref,q,x,index,bits)[1])
            z=verify(ref,index,q,x,held,bits,guard,tightened,assess_tighter)
            print(name,bits,z['worlds'],z.get('surviving'),flush=True)
            table[name][str(bits)]=z
    save('envelope.json',table)


if __name__=='__main__':main()
