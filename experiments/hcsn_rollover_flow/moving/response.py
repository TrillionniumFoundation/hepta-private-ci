"""Small cell response with repriced channels, kept separate from stopping times."""
import numpy as np
from theory.return_map import ReturnMap
from .kernel import Moving


class Cell:
    b=.05
    eps=.03
    c=.25

    def __init__(self,kappa,calibrate):
        self.kernel=Moving(kappa=kappa)
        self.gain=1.62
        if calibrate:
            k,_,_,gx=self.terms(self.b)
            ref=Cell(0.,False)
            t0=np.trace(ref.equilibrium()[1])
            self.gain*=(-t0-k-self.eps)/gx

    def terms(self,x):
        A,R,Ax,Rx=self.kernel.channels(x)
        return 1+self.c*A/(1+A),self.gain*R,self.c*Ax/(1+A)**2,self.gain*Rx

    def equilibrium(self):
        k,y,_,yx=self.terms(self.b)
        return np.array([self.b,y]),np.array([[-k-yx,1],[self.eps*yx,-self.eps]])


def validate():
    from scipy.integrate import solve_ivp
    k=.005
    rows={}
    for calibrated in [False, True]:
        o=Cell(k,calibrated)
        ret=ReturnMap(o,16384)
        eq,J=o.equilibrium()
        report=dict(gain=o.gain,trace=np.trace(J),det=np.linalg.det(J))
        if calibrated:
            direct=ReturnMap(o,n=0)
            for key,inside in [('inner',True),('outer',False)]:
                z=ret.root(*((.01,.014) if inside else (.25,.39)))
                check=direct.run(z['offset'])
                assert abs(check['return_error']) < 2.e-8
                assert (check['return_derivative']>1)==inside
                report[key]=check
        def snap(jump):
            def crossing(t,y):
                return y[0]
            run=solve_ivp(ret.rhs,(0.,600.),[eq[0]+jump,eq[1],0.],
                          events=crossing,method="DOP853",max_step=.25,
                          rtol=1.e-9,atol=1.e-11,dense_output=True)
            assert run.success
            last=run.sol(np.linspace(360,600,4097))[0]
            return dict(x_min=last.min(),x_max=last.max(),
                        crossings=int((run.t_events[0]>360.).sum()))
        report['low']=snap(.018)
        report['high']=snap(.05)
        assert (report['high']['crossings']>0)==calibrated and not report['low']['crossings']
        rows['calibrated' if calibrated else 'fixed']=report
    return rows


if __name__=="__main__":
    import json
    print(json.dumps(validate(),indent=2,allow_nan=False))
