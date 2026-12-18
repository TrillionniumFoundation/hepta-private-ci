"""Uncoupled local response and nonlinear constant-drive tests for contract A."""
import json

from run import np, channels, MODES, Kernel, D, T
from scipy.optimize import brentq


def evaluate(mode):
    table,meta,forces=channels(mode)
    c0,p0,dc,dp=map(float,forces(.32))
    lam=.62-.38*(.8*dc+.65*dp)
    eta=.152*.65*dp
    jac=np.array([[lam,.38,0],[eta,.848,0],[2.6*lam,.988,.35]])
    b=np.array([.171,0.,.4446])
    response=[]
    current=b
    for i in range(T):
        response.append(float(current[2]))
        current=jac@current
    eig=np.linalg.eigvals(jac)
    if np.max(np.abs(eig))>=1.:
        raise ArithmeticError("rest state is not locally stable")
    op=Kernel(table)
    w=np.zeros((D,D))
    x=np.zeros((2,T,D))
    eps=1.e-5
    x[0,0]=np.arctanh(eps)
    x[1,0]=-x[0,0]
    actual=op.move("hx",x,w)[0][:,:,0]
    err=float(np.max(np.abs((actual[0]-actual[1])/(2*eps)-response)))
    dc_exact=1.8/(1+.8*dc)
    dc_diff=abs(float(np.linalg.solve(np.eye(3)-jac,b)[2])-dc_exact)
    if err>1.e-7 or dc_diff>1.e-12:
        raise ArithmeticError(("linearization mismatch",err,dc_diff))
    drive=np.linspace(-.95,.95,39)
    static=[]
    for v in drive:
        def equation(s):
            return s+.8*(float(forces(.32+s)[0])-c0)-.45*v
        static.append(4*brentq(equation,-1.,1.))
    u=np.broadcast_to(np.arctanh(drive[:,None,None]),(len(drive),T,D)).copy()
    wire=op.move("hx",u,w)[0][:,:,0]
    return dict(dc=dc,dp=dp,lag=lam,feedback=eta,
                radius=float(np.max(np.abs(eig))),dc_gain=dc_exact,dc_error=dc_diff,
                impulse_error=err,first_taps=response[:8],
                residual_128=float(np.max(np.abs(wire[:,-1]-static)))),wire,np.array(static)


def main():
    (p,a,r),(h,b,s)=[evaluate(mode) for mode in MODES]
    gap=np.abs(a-b)
    peak=np.unravel_index(np.argmax(gap),gap.shape)
    print(json.dumps(dict(put=p,two_hits=h,
                          equilibrium_gap=float(np.max(np.abs(r-s))),
                          peak_drive=float(np.linspace(-.95,.95,39)[peak[0]]),
                          peak_step=int(peak[1]+1),peak_gap=float(gap[peak]),
                          last_gap=float(gap[:,-1].max())),indent=2,allow_nan=False))


if __name__=="__main__":
    main()
