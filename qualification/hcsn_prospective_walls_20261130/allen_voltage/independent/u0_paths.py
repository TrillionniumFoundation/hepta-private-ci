"""Resolve the four u0 chain-rule paths in the frozen current-driven midpoint loss."""
import argparse,json
from pathlib import Path
import numpy as np
from reference import Reference,synthetic_input,synthetic_loss


PATHS=("linear_rest_center","price_rest_center","initial_state","voltage_readout")


def evaluate(ref,arm,p,shifts,steps=2):
    a,eps,eta,gain,u0,scale,dur=p
    linear,quote,initial,readout=u0+np.asarray(shifts)
    h0,e0,dh0,de0=ref.prices(arm,quote)
    y=np.zeros(10);y[0]=initial;y[4]=1.
    volt=[];sensitivity=[]
    for current in synthetic_input():
        def vector(y):
            u,w=y[:2];h,e,dh,de=ref.prices(arm,u)
            f=np.array([a*(h-h0)-(u-linear)-w+gain*current/100.,eps*(eta*(u-linear)-e+e0)])
            jj=np.array([[a*dh-1.,-1.],[eps*(eta-de),0.]])
            bb=np.array([[1.,-a*dh0,0.,0.],[-eps*eta,eps*de0,0.,0.]])
            return dur*np.r_[f,(jj@y[2:].reshape(2,4)+bb).ravel()]
        dt=1./steps
        for _ in range(steps):y=y+dt*vector(y+dt/2*vector(y))
        volt.append(scale*(y[0]-readout));g=scale*y[2:6].copy();g[3]-=scale;sensitivity.append(g)
    v=np.asarray(volt);return synthetic_loss(v,np.asarray(sensitivity))


if __name__=="__main__":
    q=argparse.ArgumentParser();q.add_argument("root",type=Path);q.add_argument("native",type=Path);q.add_argument("out",type=Path)
    args=q.parse_args();seal=json.loads((args.root/"seal.json").read_text());native=json.loads(args.native.read_text())
    ref=Reference(args.root/"prices.npz");out={}
    for arm in ("full","off_put","generic"):
        table={}
        for name,p in (("sealed",seal["physical"][arm]["params"]),("interior",seal["fixed_starts"][1])):
            val,grad=evaluate(ref,arm,p,np.zeros(4))
            finite=[]
            for direction in np.eye(4):
                width=1e-5
                x=evaluate(ref,arm,p,width*direction)[0];y=evaluate(ref,arm,p,-width*direction)[0]
                finite.append((x-y)/(2*width))
            refgrad=native["models"][arm][name]["CXX_midpoint"]["2"]["native_gradients"][4]
            assert abs(grad.sum()-refgrad)<1e-10 and np.max(abs(grad-finite))<1e-5
            table[name]={"ordered_paths":list(PATHS),"loss_derivative_by_path":grad.tolist(),"finite_difference":finite,
                          "combined":float(grad.sum()),"native_combined":refgrad,
                          "max_separate_fd_error":float(np.max(abs(grad-finite)))}
        out[arm]=table
    args.out.write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")
