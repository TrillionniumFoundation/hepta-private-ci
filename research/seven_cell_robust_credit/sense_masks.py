"""Compute only decisions, with no B payoffs. Low 14 bits are one A phase sum."""
from hashlib import sha256
import json


def decode(packed):
    if len(packed)!=4227*27:
        raise ValueError("shape")
    rows=[]
    for loc in range(0,len(packed),27):
        bits=int.from_bytes(packed[loc:loc+27],"little")
        phase=[(bits>>(14*i))&16383 for i in range(7)]
        total=sum(phase)
        bits>>=98
        counts=[]
        sums=[]
        for _ in range(3):
            counts.append(bits&63)
            sums.append((bits>>6)&131071)
            bits>>=23
        counts.append(42-sum(counts))
        sums.append(total-sum(sums))
        if any(n<0 or not 0<=s<=2048*n for n,s in zip(counts,sums)):
            raise ValueError("counts")
        items=[]
        for j in range(21):
            i=(bits>>(2*j))&3
            n,s=counts[i],sums[i]
            if not n:
                n,s=42,total
            p=phase[(65+j)%7]
            items.append([6*n*(total-42*1088),n*(42*p-6*total),6*(42*s-n*total)])
        rows.append(items)
    return rows


def tensors(data,gpu):
    rows=decode(data)
    if gpu:
        import torch
        def tensor(v):
            return torch.tensor(v,device="cuda",dtype=torch.int64)
        def cpu(x):
            return x.cpu().numpy()
    else:
        import numpy
        def tensor(v):
            return numpy.array(v,dtype=numpy.int64)
        def cpu(x):
            return x
    alpha=tensor(list(range(65)))[None,None,:,None]
    beta=tensor(list(range(65)))[None,None,None,:]
    mask=sha256()
    full=sha256()
    for i in range(0,len(rows),64):
        c=tensor(rows[i:i+64])
        gates=64*c[:,:,None,None,0]+alpha*c[:,:,None,None,1]+beta*c[:,:,None,None,2]>0
        array=cpu(gates).astype("u1")
        mask.update(array[:,:,::16,::16].tobytes())
        full.update(array.tobytes())
    return dict(registered=mask.hexdigest(),dense=full.hexdigest(),count=4227*21*65**2,labels=False)


if __name__=="__main__":
    import torch
    if not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name(0):
        raise ValueError("T4 requested")
    result=tensors(DATA,True)
    torch.cuda.synchronize()
    with open("masks.json","w") as f:
        json.dump(dict(device=torch.cuda.get_device_name(0),result=result),f,sort_keys=True)
    print(result["count"],torch.cuda.get_device_name(0))
