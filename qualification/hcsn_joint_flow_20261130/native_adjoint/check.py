from pathlib import Path
import argparse,sys,json
import numpy as np
p=argparse.ArgumentParser()
for k in ['native','fft','resolution','dual','pricing','put','so']:p.add_argument(k,type=Path)
p.add_argument('--out',default=Path('check.json'),type=Path);a=p.parse_args()
for d in [a.native,a.fft,a.resolution,a.dual]:sys.path.insert(0,str(d.resolve()))
from reverse import Reverse
from backend import Python
from resolution import Basis
from dual import Equity,load
b=Basis(Equity(load(a.pricing),load(a.put).common_wall_put))
rng=np.random.default_rng(80917);stats=[]
for k in [(1,.56),(2,1.16),(4,2.06)]:
    with Reverse(a.so,b,k) as rev:
        py=Python(b,k)
        for dims in [1,3]:
            x=rng.normal(size=(3,20,dims));v=rng.normal(size=(3,20*dims))
            g=np.array([.31,.09,.21,.16,.22,.07])
            dx,dg=rev.vjp(x,g,v);dp=rng.normal(size=x.shape);dd=rng.normal(size=6)
            vjp=float(np.sum(dp*dx)+np.sum(dd*dg))
            h=1e-6;fd=float(np.sum((py(x+h*dp,g+h*dd)-py(x-h*dp,g-h*dd))*v)/(2*h))
            six=np.array([np.sum((py(x,g+h*u)-py(x,g-h*u))*v)/(2*h) for u in np.eye(6)])
            xerr=float(abs(np.sum(dp*dx)-np.sum((py(x+h*dp,g)-py(x-h*dp,g))*v)/(2*h)))
            stats.append(dict(variant=k,channels=dims,joint_direction_error=abs(vjp-fd),
                              parameter_basis_error=float(abs(six-dg).max()),input_direction_error=xerr))
a.out.write_text(json.dumps(stats,indent=2)+"\n");print(stats)
