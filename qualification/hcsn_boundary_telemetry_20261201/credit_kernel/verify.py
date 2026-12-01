import json
import sys
import math
from dataclasses import replace
from pathlib import Path
import numpy as np
from scipy.integrate import quad
from scipy.special import erfc

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'hcsn_stopped_voltage_20261201/deep-native-direct'))
from native_contract import Parameters,RolloverCell

def main():
    zero=RolloverCell(replace(Parameters(),dividend=.08-.23**2/2))
    cross=[]
    for x in [0,.001,.03,.3,1,4]:
        value=quad(lambda q:2/math.pi*math.exp(-x*(1+q*q))/(1+q*q),0,np.inf,epsabs=1e-12)[0]
        cross.append([x,value,float(erfc(math.sqrt(x)))])
    financial=[]
    for sigma in [.015,.03,.08]:
        for dividend in [.3,.5,.8]:
            try:c=RolloverCell(replace(Parameters(),volatility=sigma,dividend=dividend))
            except ValueError:continue
            drift=c.drift;dist=.65*abs(drift)
            coords=np.arange(3)*dist
            no=c.amortized+c.terminal;gap=no-c.recovery_value
            gram=np.array([[(no-c.bond(abs(a-b)))/gap for a in coords] for b in coords])
            eig=np.linalg.eigvalsh(gram)
            financial.append(dict(sigma=sigma,dividend=dividend,boundary=c.boundary,
                                  price0=no,recovery=c.recovery_value,spacing=dist,min_eigenvalue=float(eig[0]),
                                  gram=gram.tolist()))
    rng=np.random.default_rng(493)
    probes=[]
    for dim in [1,6,16,48]:
        pts=rng.normal(size=(150,dim))
        ds=np.sqrt(np.maximum(((pts[:,None]-pts[None,:])**2).sum(-1),0))/math.sqrt(dim)
        no=zero.amortized+zero.terminal
        g=np.array([(no-zero.bond(float(v)))/(no-zero.recovery_value) for v in ds.ravel()]).reshape(ds.shape)
        probes.append(dict(dimension=dim,smallest_eigenvalue=float(np.linalg.eigvalsh(g)[0])))
    print(json.dumps(dict(zero_drift_boundary=zero.boundary,integral=cross,negative_drift=financial,psd_probes=probes),indent=2))
if __name__=='__main__':main()
