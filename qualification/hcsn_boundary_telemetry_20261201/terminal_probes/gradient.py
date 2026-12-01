"""Compare all-parameter BP on the exact same final-output probes."""
import json
import time
import numpy as np
import torch
import experiment as e

torch.set_num_threads(1)
torch.set_default_dtype(torch.float64)

def fit(x,y,xt,yt,grid,seed):
    torch.manual_seed(seed)
    weight=torch.nn.Parameter(torch.randn(e.D,e.K)*.25)
    bias=torch.nn.Parameter(torch.full((e.K,),.55))
    out=torch.nn.Parameter(torch.randn(e.K,2)*.45)
    intercept=torch.nn.Parameter(torch.zeros(()))
    opt=torch.optim.Adam([weight,bias,out,intercept],lr=.015)
    def predict(x):
        index=((x@weight+bias)*2000).clamp(0,len(grid)-1.00001)
        j=index.detach().long()
        q=grid[j]+(index-j).unsqueeze(-1)*(grid[j+1]-grid[j])
        return (q*out).sum((1,2))+intercept
    elapsed=time.perf_counter()
    for _ in range(2000):
        opt.zero_grad()
        loss=(predict(x)-y).square().mean()
        loss.backward()
        opt.step()
    elapsed=time.perf_counter()-elapsed
    with torch.no_grad():
        yhat=predict(xt)
        outside=float(((xt@weight+bias)>6).double().mean())
        return dict(initial_seed=seed,seconds=elapsed,train_mse=float((predict(x)-y).square().mean()),
                    relative_holdout_rmse=float(torch.linalg.vector_norm(yhat-yt)/torch.linalg.vector_norm(yt-yt.mean())),
                    upper_clamp_fraction=outside)


if __name__=='__main__':
    start=time.perf_counter()
    curves=e.Curves()
    grid=torch.from_numpy(curves(np.arange(12001)/2000))
    init=time.perf_counter()-start
    rows=[]
    for seed in (191,267,541):
        for noise in (0.,1e-5):
            capture={}
            e.H=.025 if not noise else .12
            direct=e.train(seed,noise,curves,training_record=capture)
            rng=np.random.default_rng(757);rng.normal(0,.18,(3,e.D))
            xt=rng.normal(0,.90,(1024,e.D)); teacher=e.design(seed)[-1]
            ytest=teacher(xt)
            xx,yy,xt,yt=map(torch.from_numpy,[capture['x'],capture['y'],xt,ytest])
            grad=[fit(xx,yy,xt,yt,grid,i) for i in [123,341,619]]
            rows.append(dict(seed=seed,noise=noise,n=len(xx),direct=direct,gradient=grad))
    print(json.dumps(dict(shared_price_setup_seconds=init,rows=rows),indent=2))
