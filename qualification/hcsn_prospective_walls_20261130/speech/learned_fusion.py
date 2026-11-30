"""Train-only historical speech fusion and strong raw-kernel control. No new BP."""
import hashlib
import io
import json
from pathlib import Path
import zipfile

import numpy as np
import torch
from stream import EXPECTED, capture
from study import make_model, read_inputs, sha


def linear(train, y, evaluation):
    mean=train.mean(0)
    scale=train.std(0,unbiased=False).clamp_min(1e-6)
    x=(train-mean)/scale
    centered=y-y.mean(0)
    gram=x.T @ x+len(x)*.001*torch.eye(x.shape[1],dtype=x.dtype)
    w=torch.linalg.solve(gram,x.T @ centered)
    return ((evaluation-mean)/scale) @ w+y.mean(0)


def desc(a,b):
    tops_a=a.topk(2,dim=1)
    tops_b=b.topk(2,dim=1)
    agree=(tops_a.indices[:,0]==tops_b.indices[:,0]).double()
    return torch.stack((agree,tops_a.values[:,0]-tops_a.values[:,1],
                        tops_b.values[:,0]-tops_b.values[:,1],tops_a.values[:,0],
                        tops_b.values[:,0],(a-b).square().sum(1).sqrt()),dim=1)


def gates(a,b,y,test_a,test_b):
    residual=y-a
    diff=b-a
    norm2=diff.square().sum(1)
    align=(diff*residual).sum(1)
    global_alpha=(align.sum()/norm2.sum()).clamp(0,1)
    x=desc(a,b)
    mean=x.mean(0)
    scale=x.std(0,unbiased=False).clamp_min(1e-6)
    def extend(z):
        return torch.cat(((z-mean)/scale,torch.ones(len(z),1,dtype=z.dtype)),dim=1)
    x=extend(x)
    penalty=torch.eye(x.shape[1],dtype=x.dtype)*len(x)*.001
    penalty[-1,-1]=0.
    w=torch.linalg.solve(x.T @ (x*norm2[:,None])+penalty,x.T @ align)
    local=(extend(desc(test_a,test_b)) @ w).clamp(0,1)
    return global_alpha.item(),local


def kernel_ridge(x,y,test):
    mean=x.mean(0)
    scale=x.std(0,unbiased=False).clamp_min(1e-6)
    t=(test-mean)/scale
    x=(x-mean)/scale
    dist=torch.cdist(x,x).square()
    median=dist[torch.triu_indices(len(x),len(x),1).unbind()].median()
    assert median>0
    k=torch.exp(-dist/(2*median))
    w=torch.linalg.solve(k+.001*len(x)*torch.eye(len(x),dtype=x.dtype),y-y.mean(0))
    return torch.exp(-torch.cdist(t,x).square()/(2*median)) @ w+y.mean(0)


def evaluate(logits,labels,base):
    assert torch.isfinite(logits).all()
    yes=logits.argmax(1)==labels
    return {"correct":int(yes.sum()),"corrected":int((yes & ~base).sum()),
            "regressed":int((~yes & base).sum()),
            "nll":torch.nn.functional.cross_entropy(logits,labels).item()}


@torch.no_grad()
def experiment(seed,train,labels,held,root):
    checkpoint=root/f"parent{seed}.pt"
    sample_file=root/f"ids{seed}.npy"
    assert (sha(checkpoint.read_bytes()),sha(sample_file.read_bytes()))==EXPECTED[seed]
    ids=torch.from_numpy(np.load(sample_file)).flatten()
    assert len(ids)==1152
    y=torch.nn.functional.one_hot(labels[ids],10).double()
    model=make_model("original",seed).eval()
    model.load_state_dict(torch.load(checkpoint,weights_only=True))
    ftrain=capture(model,train[ids])
    # This function has no held label argument.
    ftest=capture(model,held)
    x=train[ids].flatten(1).double()
    test=held.flatten(1).double()
    # Same 192-channel size as the trained joint physical-history feature.
    rng=torch.Generator().manual_seed(20261130+seed)
    weights=torch.randn(x.shape[1],192,generator=rng,dtype=x.dtype)/x.shape[1]**.5
    bank={"boundary":(ftrain["boundary_all"],ftest["boundary_all"]),
          "physical":(ftrain["physical_all"],ftest["physical_all"]),
          "random_tanh":(torch.tanh(x @ weights),torch.tanh(test @ weights))}
    a=linear(x,y,test)
    endpoints={"raw":a,"raw_rbf":kernel_ridge(x,y,test)}
    parameters={}
    for name,(h,htest) in bank.items():
        oa=torch.empty_like(y)
        ob=torch.empty_like(y)
        for fold in range(5):
            valid=ids.remainder(5)==fold
            assert valid.any() and (~valid).any()
            oa[valid]=linear(x[~valid],y[~valid],x[valid])
            ob[valid]=linear(h[~valid],y[~valid],h[valid])
        b=linear(h,y,htest)
        alpha,local=gates(oa,ob,y,a,b)
        parameters[name]={"global":alpha,"local_mean":float(local.mean()),
                          "local_zero_count":int((local==0).sum()),"local_one_count":int((local==1).sum())}
        endpoints[name+"_alone"]=b
        endpoints[name+"_equal"]=(a+b)/2
        endpoints[name+"_global"]=a+alpha*(b-a)
        endpoints[name+"_local"]=a+local[:,None]*(b-a)
        endpoints[name+"_stack"]=linear(torch.cat((x,h),1),y,torch.cat((test,htest),1))
    return endpoints,parameters


def main():
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    root=Path(".")
    train,labels,held,truth,source=read_inputs(root/"corpus")
    assert source["archive_sha256"]=="3c8c83404289c49631605421830872be337d92d887e61798385aacbe9423010d"
    endpoints={}; params={}
    for seed in EXPECTED:
        endpoints[seed],params[seed]=experiment(seed,train,labels,held,root)
    result={}
    for seed in EXPECTED:
        e=endpoints[seed]
        with zipfile.ZipFile(root/f"stream{seed}.zip") as z:
            for arm,key in (("raw","raw"),("physical_alone","trained_physical_all"),
                            ("boundary_alone","trained_boundary_all")):
                f=np.load(io.BytesIO(z.read(f"stream-result/{key}_held.npz")))
                assert np.array_equal(f["label"],truth.numpy())
                assert np.array_equal(f["predicted"],e[arm].argmax(1).numpy())
        base=e["raw"].argmax(1)==truth
        result[seed]={"endpoints":{k:evaluate(v,truth,base) for k,v in e.items()},
                      "gate_diagnostics":params[seed],
                      "held_score_sha256":{k:hashlib.sha256(v.contiguous().numpy().tobytes()).hexdigest() for k,v in e.items()}}
    raw=json.dumps(result,indent=2,sort_keys=True)
    (root/"learned_fusion.json").write_text(raw+"\n")
    print(raw)


if __name__=="__main__":
    main()
