"""Independent ODE, constrained minimization and matrix exponential checks."""
import json
from pathlib import Path
import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import minimize
from scipy.linalg import expm
import flow as f


def rate(s,p,u):
    r=np.array(f.RET[s])/100
    q=np.array(f.COV[s])/100
    ell=np.array(f.RATES[s])/100
    k=np.array(f.JUMP[s])/100
    return u[s]*(p@q@p/2-p@r-ell.sum())+(ell+k@p)@u


def optimum(s,u):
    def jac(p):
        return (u[s]*(np.array(f.COV[s])@p-np.array(f.RET[s]))+u@np.array(f.JUMP[s]))/100
    res=minimize(lambda p:rate(s,p,u),np.full(4,.25),jac=jac,
                 method='SLSQP',constraints=[dict(type='eq',fun=lambda p:p.sum()-1,
                                                jac=lambda p:np.ones(4))],
                 bounds=[(.05,.85)]*4,options=dict(ftol=1.e-14))
    assert res.success
    return res.fun


def main():
    expected=json.loads(Path(__file__).with_name('flow.json').read_bytes())
    initial=np.array(f.START)/f.U
    ref=solve_ivp(lambda t,u:[optimum(s,u) for s in range(3)],(0.,1.),initial,
            rtol=1.e-10,atol=1.e-11,method='DOP853')
    assert ref.success
    result={}
    for name,record in expected['results'].items():
        lo=np.array(record['low'])/f.U
        hi=np.array(record['high'])/f.U
        if name=='optimal':
            y=ref.y[:,-1]
        else:
            p=np.array(record['actions']['0'])/f.S
            m=np.array([[rate(s,p[s],v) for v in np.eye(3)] for s in range(3)])
            y=expm(m)@initial
            assert np.all(np.array(expected['results']['optimal']['high'])<record['low'])
        assert np.all((lo<=y)&(y<=hi))
        result[name]=dict(moment=y.tolist(),utility=(-np.log(y)).tolist())
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
