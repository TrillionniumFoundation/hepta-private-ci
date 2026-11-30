"""Finite-alphabet wall transfer and a first-passage observability witness."""
import json
import math
import numpy as np
from scipy.integrate import quad
from scipy.stats import norm
from indexed_replay import Dynamics


def gauss(n, upper):
    x,w=np.polynomial.legendre.leggauss(n)
    return (1+x)*upper/2,w*upper/2


def sign_messages(n, upper_z=9.):
    d=Dynamics(.25)
    h=.5
    points,wy=gauss(n,4.)
    zs,wz=gauss(48,upper_z)
    wz=wz*2*norm.pdf(zs)
    def kernel(x,y,sgn):
        mean=x[...,None]+d.drift*h+d.common*math.sqrt(h)*sgn*zs
        density=norm.pdf((y[...,None]-mean)/(d.idio*math.sqrt(h)))/(d.idio*math.sqrt(h))
        return (density@wz)*(-np.expm1(-2*x*y/(d.vol**2*h)))
    results={}
    for left,right in [(1,-1),(-1,1),(1,1),(-1,-1)]:
        initial=kernel(np.asarray(.25),points,left)*wy
        live=kernel(points[:,None],points[None,:],right)@wy
        results[str((left,right))]=float(1-initial@live)
    return results


def fixed_grid():
    d=Dynamics(.25)
    h=.5
    def density(x,t):
        return x*math.exp(-(x+d.drift*t)**2/(2*d.vol**2*t))/(d.vol*math.sqrt(2*math.pi*t**3))
    positions=[.08,.25,.55]
    mat=np.array([[quad(lambda t: density(x,t),k*h,(k+1)*h,epsabs=1e-13)[0]
                   for x in positions] for k in range(3)])
    mixing=(mat[0,1]-mat[0,2])/(mat[0,0]-mat[0,2])
    gap=mat[:,1]-mat@np.array([mixing,0.,1-mixing])
    return dict(positions=positions,interval=h,window_by_position=mat.tolist(),weight_at_first_position=mixing,
                pure_middle_minus_mixture=gap.tolist(),singular_values=np.linalg.svd(mat,compute_uv=False).tolist())


if __name__=="__main__":
    coarse=sign_messages(64,8.)
    fine=sign_messages(96,9.)
    print(json.dumps(dict(signs=fine,max_refinement_difference=max(abs(coarse[k]-v) for k,v in fine.items()),
                          rank_example=fixed_grid()),indent=2))
