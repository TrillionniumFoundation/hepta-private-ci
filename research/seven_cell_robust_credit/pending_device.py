"""No data inputs. Exhaust integer continuations on a GPU, including both signs of the move."""
from hashlib import sha256
import json
import struct

LIMIT = 512


def result(rows):
    packed = b"".join(struct.pack("<H",k) for row in rows for k in row)
    return dict(scales=len(rows),cases=len(packed)//2,total=sum(map(sum,rows)),
                maximum=max(map(max,rows)),zero=sum(r.count(0) for r in rows),
                digest=sha256(packed).hexdigest())


def cuda():
    import torch
    if not torch.cuda.is_available() or "T4" not in torch.cuda.get_device_name(0):
        raise ValueError("missing T4")
    rows = []
    futures = 0
    for scale in range(1,LIMIT+1):
        y = torch.arange(-4*scale,8*scale+1,dtype=torch.int32,device="cuda")
        r = torch.arange(4*scale+1,dtype=torch.int32,device="cuda")[:,None]
        def loss(x):
            q = (32*x.abs()+scale)//(2*scale)
            return torch.clamp(q.square()//4,max=1024)
        change = loss(y)-loss(y-r)
        if not change.is_cuda:
            raise ValueError("device mismatch")
        rows.append(torch.stack((change.amax(1),-change.amin(1))))
        futures += change.numel()
    answers = torch.cat(rows,dim=1)
    if not torch.equal(answers[0],answers[1]):
        raise ValueError("asymmetric")
    torch.cuda.synchronize()
    return dict(device=torch.cuda.get_device_name(0),continuations=futures,
                bounds=result([row.tolist() for row in answers[0].split([4*s+1 for s in range(1,LIMIT+1)])]))


if __name__=="__main__":
    with open("pending_gpu.json","x") as file:
        json.dump(cuda(),file,sort_keys=True)
