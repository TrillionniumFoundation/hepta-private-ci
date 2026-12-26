"""Synthetic cross-check of two overlapping delayed decisions. No input files or network."""
import json

STEPS = 7
N = 12**STEPS
STARTS = (0,960,1088,2048,4096)
COLUMNS = ("paths","rejections","below_floor","minimum","sum_final","sum_squared")


def summary(lines):
    return dict(depth=STEPS,per_budget=N,
                budgets=[dict(budget=s,safe=dict(zip(COLUMNS,a)),unreserved=dict(zip(COLUMNS,b)))
                         for s,a,b in lines])


def cuda():
    import torch
    label = torch.cuda.get_device_name(0)
    if "T4" not in label or not torch.cuda.is_available():
        raise ValueError("T4")
    output = []
    for start in STARTS:
        results = []
        for begin in range(0,N,1<<20):
            z = torch.arange(begin,min(N,begin+(1<<20)),dtype=torch.int64,device="cuda")
            net = torch.full((2,len(z)),start,device="cuda",dtype=torch.int32)
            last = torch.zeros_like(net)
            pending = torch.zeros_like(net)
            low = net.clone()
            veto = torch.zeros_like(net)
            risk = torch.tensor([[1],[0]],dtype=torch.int32,device="cuda")
            for _ in range(STEPS):
                choice = (z%12).to(torch.int32)
                z = z//12
                role = choice//3
                g = torch.where(choice%3==0,-1088,torch.where(choice%3==1,0,960)).int()
                diff = (role%2)-(role//2)
                reserve = torch.where(diff==1,1088,torch.where(diff==-1,960,0)).int()
                settled = net-last
                ok = settled-risk*pending>=reserve
                veto += (~ok).int()
                pending = reserve*ok
                last = diff*g*ok
                net = net+last
                low = torch.minimum(low,net)
            if not (net.is_cuda and low.is_cuda and last.is_cuda):
                raise ValueError("device")
            totals = torch.stack([torch.full((2,),net.shape[1],device="cuda",dtype=torch.int64),
                                  veto.sum(1),(low<0).sum(1),low.amin(1),net.sum(1),
                                  net.long().square().sum(1)],dim=1)
            results.append(totals)
        batches = torch.stack(results)
        totals = batches.sum(0)
        totals[:,3] = batches[:,:,3].amin(0)
        a,b = totals.cpu().tolist()
        if a[0]!=N or b[0]!=N or a[2] or a[3]<0:
            raise ValueError("risk bound")
        output.append((start,a,b))
    torch.cuda.synchronize()
    return dict(device=label,result=summary(output))


if __name__=="__main__":
    with open("station_gpu.json","x") as file:
        json.dump(cuda(),file,sort_keys=True)
