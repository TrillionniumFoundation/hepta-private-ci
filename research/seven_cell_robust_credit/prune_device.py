"""Full integer contingency tables of total 32. Does not require a corpus."""
from hashlib import sha256
import json

M = 32
K = 1<<24


def cuda():
    import torch
    if not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name(0):
        raise ValueError("missing T4")
    pairs = [(i,j,k,M-i-j-k) for i in range(M+1)
             for j in range(M+1-i) for k in range(M+1-i-j)]
    tables = torch.tensor(pairs,device="cuda",dtype=torch.int64)
    span = torch.arange(1025,device="cuda",dtype=torch.int64)[None,:]
    h = sha256()
    rows = []
    for q in (2048,4096,8192,16384,32768,65536):
        for base in range(2):
            n = reverse = weight = same = deviation = 0
            for block in tables.split(512):
                # Rows index the first (current) decision, columns the previous one.
                m00,m01,m10,m11 = [v[:,None] for v in block.T]
                def predict(step):
                    skip = q-base*step
                    buy = q+(1-base)*step
                    yes = m10*skip+m11*buy
                    no = m00*skip+m01*buy
                    return torch.div(yes*K,yes+no,rounding_mode="floor")
                a = predict(-64-span)
                b = predict(-64+span)
                lo = torch.minimum(a,b)
                hi = torch.maximum(a,b)
                point = (lo*17+hi*15)//32
                diff = torch.maximum(960*(hi-point),1088*(point-lo))-510*(hi-lo)
                if not point.is_cuda or diff.min().item()<0 or diff.max().item()>=960:
                    raise ValueError("numeric range")
                n += point.numel()
                reverse += (a>b).sum().item()
                same += (a==b).sum().item()
                weight += point.sum().item()
                deviation = max(deviation,diff.max().item())
                h.update(point.to(torch.int32).cpu().numpy().astype("<i4",copy=False).tobytes())
            rows.append([q,base,n,reverse,same,weight,deviation])
    torch.cuda.synchronize()
    return dict(device=torch.cuda.get_device_name(0),tables=len(pairs),cases=sum(r[2] for r in rows),
                digest=h.hexdigest(),rows=rows)


if __name__=="__main__":
    with open("prune_gpu.json","x") as file:
        json.dump(cuda(),file,sort_keys=True)
