"""Hold every paid order fixed and re-evaluate alternative content proposals."""
from demand_plans import (prepare,outcomes,subset,reconstruct,Compressed,CUTOFF,Signals,np,torch,
                          require,read,fingerprint)
from filtration import references


@torch.no_grad()
def bank(code,train,states,raw):
    ids,rules,_=references()
    n=len(raw)
    use=np.arange(24,36)
    require(np.array_equal(ids[:,:3],np.repeat(use[:,None],3,1)) and (rules[:,:3]==1).all()
            and (rules[:,3:]==0).all(),"providers")
    s,y,e,c,_=outcomes(code,train,states,raw)
    space=code["Finer"].__init__.__globals__
    old=space["Tree"]
    space["Tree"]=Compressed
    try:
        panel=code["Finer"](reconstruct(train,raw),slice(CUTOFF,None),"cpu")
    finally:
        space["Tree"]=old
    check=Signals(panel)
    require(s.codes==check.codes,"codes")
    ref=read("motion-training.json")
    alt=[]
    direct=[]
    cost=[]
    largest=0.
    for lo in range(0,24,4):
        net=subset(panel,lo,code["Buyer"])
        net.load_state_dict({k:v[lo:lo+4]for k,v in states[1].items()})
        require(fingerprint(net)==ref["final"][lo:lo+4],"weights")
        net.blind=True
        blind=net.deliver(panel,True,"on")
        x=net.price(panel,True)
        net.blind=False
        paid=net.deliver(panel,True,"on")
        z=net.price(panel,True)
        h=use[lo//2:lo//2+2]
        for j,oldprice in enumerate((x,z)):
            require(np.array_equal(oldprice[0][2:].numpy(),y[j,h]) and
                    np.array_equal(oldprice[1][2:].mean(2).numpy(),e[j,h]),"old judge")
        require(all(torch.equal(a[:,:,:2],b[:,:,:2])for a,b in zip(blind,paid)),"same prefix")
        net.deliver=lambda *_:(paid[0],blind[1],blind[2])
        mix=net.price(panel,True)
        require(torch.equal(mix[2],z[2]) and torch.equal(mix[3],z[3]),"unchanged orders")
        # Direct judge check for a nontrivial split of the late prediction vector.
        v=paid[2].clone()
        v[...,:2]=blind[2][...,:2]
        net.deliver=lambda *_:(paid[0],paid[1],v)
        mid=net.price(panel,True)
        assembled=z[1].clone()
        assembled[...,1:3]=mix[1][...,1:3]
        require(torch.equal(assembled,mid[1]),"head separability")
        largest=max(largest,float(torch.max(abs(1.-assembled.sum(-1)/8-assembled.amax(-1)/2-z[2]-mid[0]))))
        direct.append(z[1][2:].double().numpy())
        alt.append(mix[1][2:].double().numpy())
        cost.append(z[2][2:].double().numpy())
    a,b,k=map(np.concatenate,(direct,alt,cost))
    require(a.shape==b.shape==(12,n,4,4) and k.shape==(12,n,4) and largest<1.e-12 and
            np.array_equal(a[:,:,:2],b[:,:,:2]) and min(a.min(),b.min())>=0.,"joint")
    return s,y,e,c,a,b,k,largest


def offers(a,b):
    return np.where(((np.arange(16)[:,None]>>np.arange(4))&1)[:,None,None,:],b,a)


def netvalue(z,c):
    return 1.-z.sum(-1)/8.-z.max(-1)/2.-c


if __name__=="__main__":
    code,train,state=prepare()
    s,y,e,c,a,b,k,err=bank(code,train,state,train)
    print("replay",err,a.shape,abs(netvalue(a,k)-y[1,24:]).max(),np.abs(a-b).mean())
