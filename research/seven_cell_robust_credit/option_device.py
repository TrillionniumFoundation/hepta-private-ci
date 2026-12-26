"""Tensor reference for the two binary observation models. Uses only integer synthetic probabilities."""
from hashlib import sha256
from itertools import product
import json


def proposal(x):
    a,b,c,*extra = x
    parent = int(a+b==2)
    acts = [(a,0),(a,1),(b,a),(b,0),(c,parent)]
    for v in extra:
        acts += [(v,0),(v,1)]
    sizes = [sum(t==v for _,t in acts) for v in (0,1)]
    wins = [sum(i==t==v for i,t in acts) for v in (0,1)]
    return int(wins[1]*sizes[0]>wins[0]*sizes[1])


PRICES = (0,1,2,4,8,16,32,48,64,80,96,128,192,256,384,512,1088)


def sweep():
    import torch as t
    if not t.cuda.is_available() or "T4" not in t.cuda.get_device_name(0):
        raise ValueError("device")
    def vec(data):
        return t.tensor(data,dtype=t.int64,device="cuda")
    y = vec(list(product(range(2),repeat=8)))
    start,end = y[None,:,:-1],y[None,:,1:]
    i,j = vec(list(product(range(17),repeat=2))).T
    cond = t.where(start==1,j[:,None,None],i[:,None,None])
    obs = t.where(end==1,cond,16-cond).prod(dim=2)
    i,j,m = vec([(a,b,h) for a in range(9) for b in range(a+1,9) for h in range(1,8)]).T
    def component(p):
        return t.where(y[None,:,:]==1,p[:,None,None],8-p[:,None,None]).prod(dim=2)
    hidden = component(i)*(8-m[:,None])+component(j)*m[:,None]
    if not t.all(obs.sum(1)==2*16**7).item() or not t.all(hidden.sum(1)==8**9).item():
        raise ValueError("mass")
    laws = t.cat((obs,hidden))
    up,down = vec(list(product(range(64,961,64),range(64,1089,64)))).T
    n = len(laws)
    layers = []
    for k in range(4):
        histories = list(product(range(2),repeat=3+k))
        parent = vec([a*b for a,b,*_ in histories])
        fixed = vec(list(map(proposal,histories)))
        bits = laws.reshape(n,len(histories),-1,2,2).sum(2)
        mass = bits.sum((2,3))[:,None,:]
        def part(d):
            return (bits[:,None,:,d,1]*up[None,:,None]-bits[:,None,:,d,0]*down[None,:,None])
        d0,d1 = part(0),part(1)
        z = d1*parent
        o = d1+d0*parent
        table = t.where(fixed==0,z,o)
        free = t.maximum(z,o)
        layers.append((mass,table,free))
    digest = sha256()
    rows = []
    sizes = []
    for cost in PRICES:
        outputs = []
        for j in (1,2):
            below = None
            best = None
            for k in reversed(range(4)):
                mass,stop = layers[k][0],layers[k][j]
                value = (stop-k*cost*mass).sum(2)
                best = value if best is None else t.maximum(best,value)
                if below is None:
                    below = stop
                else:
                    paid = below.reshape(n,len(up),-1,2).sum(3)-mass*cost
                    below = t.maximum(stop,paid)
            outputs.extend([value,best,below.sum(2)])
        block = t.stack(outputs,dim=2)
        if not block.is_cuda or block.dtype!=t.int64 or tuple(block.shape)!=(541,255,6):
            raise ValueError("shape")
        v,w,x,r,s,u = outputs
        if not t.all((v<=w)&(w<=x)&(v<=r)&(r<=s)&(s<=u)&(x<=u)&(w<=s)).item():
            raise ValueError("dominance")
        if t.any(u[:289]!=r[:289]).item():
            raise ValueError("conditional independence")
        digest.update(block.cpu().numpy().astype("<i8",copy=False).tobytes())
        rows.append([cost,*[int(f.sum().item()) for f in (x>v,x>w,u>r,u>s,r>x)]])
        sizes.append(block.numel())
    t.cuda.synchronize()
    return dict(device=t.cuda.get_device_name(0),digest=digest.hexdigest(),integers=sum(sizes),
                settings=sum(sizes)//6,counts=rows)


if __name__=="__main__":
    with open("option_gpu.json","x") as file:
        json.dump(sweep(),file,sort_keys=True)
