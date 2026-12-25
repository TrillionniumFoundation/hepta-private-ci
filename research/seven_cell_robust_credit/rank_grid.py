"""Independent last-two-byte predictions for all original purchases. CUDA and CPU backends."""
from hashlib import sha256
import json
from pathlib import Path

import numpy as np


def check(ok):
    if not ok:
        raise ValueError("grid contract")


def cpu(rows):
    grid=np.arange(65536,dtype=np.int32).reshape(-1,1)
    output=[]
    for matrix in rows:
        a,b,c,d=np.asarray(matrix,dtype=np.int32).T
        n=len(a)
        values=(a+np.abs(b-grid//256)+np.abs(c-grid%256))*n+np.arange(n,dtype=np.int32)
        top=np.argpartition(values,6,axis=1)[:,:7]
        counts=np.stack([(d[top]==y).sum(1) for y in range(3)],axis=1)
        output.append(np.argmax(counts,axis=1))
    return np.asarray(output,dtype=np.uint8)


def gpu(rows):
    import torch
    check(torch.cuda.is_available())
    grid=torch.arange(65536,device="cuda",dtype=torch.int32).view(-1,1)
    result=[]
    for row in rows:
        matrix=torch.tensor(row,dtype=torch.int32,device="cuda")
        n=len(row)
        a,b,c,d=matrix.T
        costs=a+(b-grid//256).abs()+(c-grid%256).abs()
        values=costs*n+torch.arange(n,device="cuda",dtype=torch.int32)
        labels=d[torch.topk(values,7,dim=1,largest=False,sorted=False).indices]
        votes=torch.stack([(labels==y).sum(1) for y in range(3)],dim=1)
        result.append(votes.argmax(1).to(torch.uint8))
    stacked=torch.stack(result)
    check(stacked.is_cuda)
    data=stacked.cpu().numpy()
    print(json.dumps(dict(device=torch.cuda.get_device_name(),framework=str(torch.__version__),
                          memory=torch.cuda.max_memory_allocated(),sha256=sha256(data.tobytes()).hexdigest())))
    return data


def main(rows):
    check(len(rows)==36 and all(7<=len(row)<=100 and
            all(0<=p<=255*58 and 0<=a<=255 and 0<=b<=255 and 0<=c<=2 for p,a,b,c in row)
            for row in rows))
    data=gpu(rows)
    check(data.shape==(36,65536))
    np.save("votes.npy",data,allow_pickle=False)


if __name__=="__main__":
    main(GRID_INPUT)
