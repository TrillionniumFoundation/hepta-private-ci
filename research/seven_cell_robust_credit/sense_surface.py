"""Integer A-to-B policy surface on 4,227 daily records. Tensor code for NumPy and CUDA."""
from hashlib import sha256
import json
import struct


def reduce(records):
    columns=[]
    outcomes=[]
    for parts in struct.iter_unpack("<"+"IB"*11+"H"*21,records):
        groups=list(zip(parts[:22:2],parts[1:22:2]))
        assert sum(v[1] for v in groups[:7])==sum(v[1] for v in groups[7:])==42
        gross=(sum(v[0] for v in groups[:7]),42)
        assert gross[0]==sum(v[0] for v in groups[7:])
        rows=[]
        gains=[]
        for j,data in enumerate(parts[22:]):
            context,reward=divmod(data,2049)
            phase=(65+j)%7
            g,n=gross
            p,u=groups[phase]
            c,v=groups[7+context]
            if v==0:
                c,v=gross
            rows.append([(g-1088*n)*u*v,(p*n-g*u)*v,(c*n-g*v)*u])
            gains.append(reward-1088)
        columns.append(rows)
        outcomes.append(gains)
    assert len(outcomes)==4227
    return columns,outcomes


def grid(records,gpu):
    x,y=reduce(records)
    if gpu:
        import torch
        def vec(data):
            return torch.tensor(data,device="cuda",dtype=torch.int64)
        def host(v):
            return v.cpu().numpy()
    else:
        import numpy as np
        def vec(data):
            return np.array(data,dtype=np.int64)
        def host(v):
            return v
    coeff=vec(x)
    reward=vec(y)
    # 65 x 65 includes the registered quarter-step inputs every 16 cells.
    alpha=vec(list(range(65)))[None,:,None,None]
    beta=vec(list(range(65)))[None,None,:,None]
    actions=sha256()
    net=sha256()
    all_net=sha256()
    groups=[]
    for low,high in zip([0,1056,2112,3168],[1056,2112,3168,4227]):
        total=vec([[0]*65]*65)
        over=0
        for start in range(low,high,64):
            stop=min(start+64,high)
            m=coeff[start:stop,None,None,:,:]
            select=(64*m[...,0]+alpha*m[...,1]+beta*m[...,2])>0
            ticks=(select*reward[start:stop,None,None,:]).sum(3)
            total+=ticks.sum(0)
            coarse=host(ticks[:,::16,::16]).astype("<i4")
            actions.update(host(select[:,::16,::16]).transpose(0,3,1,2).astype("u1").tobytes())
            net.update(coarse.tobytes())
            full=host(ticks).astype("<i4")
            all_net.update(full.tobytes())
            over+=int((full.max(axis=(1,2))>coarse.max(axis=(1,2))).sum())
        table=host(total)
        def best(t):
            j=int(t.argmax())
            return list(divmod(j,t.shape[1]))+[int(t.max())]
        groups.append(dict(first=low+1,last=high,dense=best(table),registered=best(table[::16,::16]),
                           improved_fit=over,digest=sha256(table.astype("<i8").tobytes()).hexdigest()))
    return dict(actions=actions.hexdigest(),net=net.hexdigest(),dense=all_net.hexdigest(),
                groups=groups,sources=4227,charged=4227*21*25,signals=4227*21*65*65)


if __name__=="__main__":
    import torch
    if not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name(0):
        raise ValueError("T4 requested")
    result=grid(DATA,True)
    torch.cuda.synchronize()
    with open("signals.json","w") as f:
        json.dump(dict(device=torch.cuda.get_device_name(0),result=result),f,sort_keys=True)
    print(result["signals"],torch.cuda.get_device_name(0))
