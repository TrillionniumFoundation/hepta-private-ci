"""Independent characteristic-function check of the three conditional read-count laws."""
from hashlib import sha256
from pathlib import Path
import json
import math

DATA = None


def solve(d,lib):
    n = len(d["masses"])
    length = 4096
    assert n==1628 and length>2*n
    import numpy as np
    if lib is not None:
        dev = "cuda"
        rows = lib.tensor(d["masses"],dtype=lib.float64,device=dev)/1048576
        theta = lib.arange(length,device=dev,dtype=lib.float64)*(-2*math.pi/length)
        root = lib.complex(lib.cos(theta),lib.sin(theta))
        values = rows[:,0:1]+root*(rows[:,1:2]+root*rows[:,2:3])
        # Pair adjacent factors, keeping any final unpaired value.
        while values.shape[0]>1:
            m = values.shape[0]//2
            pair = values[:2*m:2]*values[1:2*m:2]
            values = lib.cat([pair,values[2*m:]],dim=0) if values.shape[0]%2 else pair
        inverse = lib.fft.ifft(values[0])
        assert inverse.is_cuda and inverse.dtype==lib.complex128
        f = inverse.cpu().numpy()
    else:
        rows = np.array(d["masses"],dtype=np.float64)/1048576
        root = np.exp(np.arange(length)*(-2j*math.pi/length))
        polynomial = rows[:,0:1]+root*(rows[:,1:2]+root*rows[:,2:3])
        f = np.fft.ifft(polynomial.prod(axis=0))
    terms = f.real[:2*n+1]
    error = max(abs(f.imag).max(),abs(f[2*n+1:]).max(),abs(terms.sum()-1),max(0.,-terms.min()))
    assert error<1e-9
    cdf = np.cumsum(terms)
    cuts = [[float(terms[:k].sum()),float(terms[k]),float(terms[k+1:].sum())] for k in d["limits"]]
    identity = sha256((json.dumps(d["masses"],sort_keys=True,separators=(",",":"))+"\n").encode()).hexdigest()
    return dict(mass=identity,mode=int(terms.argmax()),error=float(error),cuts=cuts,
                quantiles=[int(np.searchsorted(cdf,p/1000)) for p in (5,50,500,950,995)])


if __name__=="__main__":
    import torch
    assert torch.cuda.is_available()
    result = [solve(group,torch) for group in DATA]
    torch.cuda.synchronize()
    with Path("slot_gpu.json").open("x") as f:
        json.dump(dict(device=torch.cuda.get_device_name(0),results=result),f,sort_keys=True)
