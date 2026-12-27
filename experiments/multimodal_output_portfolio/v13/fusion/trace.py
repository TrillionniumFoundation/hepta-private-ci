"""Illustrate a real paid repair and the same request with a conflicting public token."""
import hashlib
import json
import numpy as np
from bridge import load,train,torch,encode,kernel
from calibration import fit_scale,run_refined
from fusion import PROB


def trace(seed=7820108,guard=None):
    torch.set_num_threads(1)
    g = load(None)
    scale = fit_scale(g)
    m,t = 2,0
    law = kernel(g,t)
    x,y = train.dataset(128,seed,False,"cpu")
    initial = encode(g,m,x[m]).argmax(1)
    truth = y[0].reshape(-1,4,8).argmax(-1)[:,:3].numpy() @ [16,4,1]
    tiers = list(g.decoder.tiers())
    rng = np.random.default_rng(seed+1)
    service = rng.uniform(size=(len(initial),4))
    regime = rng.integers(2,size=len(initial))
    for i,c in enumerate(initial):
        if c//16 == truth[i]//16 or not x[m][i].any() or not x[t][i].any():
            continue
        pair = {}
        for locked in (False,True):
            calls = []
            def delayed():
                if not calls or "read" in calls:
                    raise AssertionError("invalid access")
                calls.append("read")
                return x[t][i]
            def attempt(arm):
                j = len(calls)
                calls.append(int(arm))
                return service[i,j] < PROB[regime[i],arm]
            result = run_refined(g,scale,m,x[m][i],t,delayed,law,attempt,locked,guard=guard)
            outputs = result.pop("outputs")
            for h,out in enumerate(outputs):
                np.testing.assert_array_equal(out,tiers[h][result["levels"][h],result["code"]])
            result["output_sha256"] = hashlib.sha256(np.concatenate(outputs).astype("<f8").tobytes()).hexdigest()
            result["external_calls"] = calls
            pair["locked" if locked else "free"] = result
        if (pair["free"]["code"]==truth[i] and pair["locked"]["code"]!=truth[i] and
                pair["free"]["events"][0][-1] and any(a[0]=="reset" for a in pair["free"]["events"])):
            return dict(seed=seed,row=i,initial=int(c),truth=int(truth[i]),ports=[m,t],runs=pair)
    raise AssertionError("no illustrative conflict")


if __name__ == "__main__":
    print(json.dumps(trace(),indent=2,allow_nan=False))
