"""Integer replay of B-only purchase bins over counterfactual observation prices."""
from hashlib import sha256
import json
import struct


def grid(data,gpu):
    if sha256(data).hexdigest()!="38907dbf777a26ccae88184e2ae4f845db15df746a76d1bf7ba5f3c5dc98b092":
        raise ValueError("histogram")
    if gpu:
        import torch
        def tensor(v):
            return torch.tensor(v,dtype=torch.int64,device="cuda")
        def cpu(v):
            return v.cpu().numpy()
    else:
        import numpy as np
        def tensor(v):
            return np.array(v,dtype=np.int64)
        def cpu(v):
            return v
    rows=list(struct.iter_unpack("<iH",data))
    values=tensor(rows).reshape(9,2049,2)
    src=tensor(list(range(2049)))
    dst=tensor(list(range(2050)))
    net=tensor([[0]*2050 for _ in range(9)])
    counts=net.clone() if gpu else net.copy()
    for left in range(0,2050,128):
        part=slice(left,min(left+128,2050))
        order=src[None,None,:]>=dst[part][None,:,None]
        net[:,part]=(values[:,None,:,0]*order).sum(2)
        counts[:,part]=(values[:,None,:,1]*order).sum(2)
    table=sha256(cpu(net).astype("<i4").tobytes()).hexdigest()
    proof=sha256()
    peaks=[]
    for left in range(0,1025,32):
        fee=tensor(list(range(left,min(left+32,1025))))
        scores=net[None,:,:]+(64-fee[:,None,None])*counts[None,:,:]
        host=cpu(scores).astype("<i8")
        proof.update(host.tobytes())
        for ix,entry in enumerate(host):
            j,t=divmod(int(entry.argmax()),2050)
            peaks.append([ix+left,j,t-1089,int(entry[j,t])])
    return dict(table=table,menus=1025*2050*9,proof=proof.hexdigest(),
                winners=sha256(json.dumps(peaks).encode()).hexdigest(),
                points=[peaks[i] for i in (0,32,64,96,128,256,512,1024)])


if __name__=="__main__":
    import torch
    if not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name(0):
        raise ValueError("T4 requested")
    result=grid(DATA,True)
    torch.cuda.synchronize()
    with open("quarter.json","w") as f:
        json.dump(dict(device=torch.cuda.get_device_name(0),result=result),f,sort_keys=True)
    print(result["menus"],torch.cuda.get_device_name(0))
