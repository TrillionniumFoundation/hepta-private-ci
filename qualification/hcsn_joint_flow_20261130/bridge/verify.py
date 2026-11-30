"""Independent reflection, PDE perturbation and endpoint-composition checks."""
import json
import math
import numpy as np
from numpy.polynomial.legendre import leggauss
from scipy.integrate import quad
from scipy.special import ndtr, iv
from bridge import bridge, marginals


def gaussian(x, variance):
    return np.exp(-np.asarray(x)**2/(2*variance))/np.sqrt(2*np.pi*variance)


def image_oracle(left, right, n):
    """Image sum on the wedge with angle pi/n, independent of Bessel functions."""
    angle = math.pi/n
    rho = -math.cos(angle)
    def transform(m):
        return np.array([(m[0]-rho*m[1])/math.sin(angle), m[1]])
    x, y = transform(left), transform(right)
    reflected = x*np.array([1,-1])
    total = 0.
    for k in range(n):
        c, s = math.cos(2*k*angle), math.sin(2*k*angle)
        rotate = np.array([[c,-s],[s,c]])
        for point, sign in ((x,1), (reflected,-1)):
            total += sign*np.exp(y @ (rotate @ point-x))
    return total


def independent_rho_derivative(left, right):
    """Duhamel at independent noise, using Gaussian half-line convolutions."""
    def convolution(x, y, s):
        h = 1-s
        zsd = math.sqrt(s*h)
        total = 0.
        for a in (-1,1):
            for b in (-1,1):
                mean = h*a*x+s*b*y
                truncated = ((b*y-a*x)*ndtr(mean/zsd)
                             -zsd/h*gaussian(mean/zsd,1))
                total += a*b*gaussian(a*x-b*y,1)*truncated
        return total
    derivative = quad(lambda s: convolution(left[0],right[0],s)
                      *convolution(left[1],right[1],s),0,1,
                      epsabs=1e-13,epsrel=1e-13)[0]
    dx = np.array(right)-np.array(left)
    return derivative/np.prod(gaussian(dx,1))-np.prod(marginals(left,right))*np.prod(dx)


def vector_survival(start, end, rho):
    """Vectorized wedge ratio used under the positive-quadrant integral."""
    angle = np.arccos(-rho)
    def geometry(points):
        x = (points[...,0]-rho*points[...,1])/np.sqrt(1-rho*rho)
        y = points[...,1]
        return np.hypot(x,y), np.arctan2(y,x)
    a,t = geometry(start)
    b,u = geometry(end)
    z = a*b
    total = 0.
    for n in range(1,49):
        nu = n*np.pi/angle
        total += iv(nu,z)*np.sin(nu*t)*np.sin(nu*u)
    return 4*np.pi/angle*np.exp(-z*np.cos(t-u))*total


def split_integral(left, right, rho, nodes, fraction=.37):
    """Condition on a Gaussian middle endpoint, preserving both walls on both pieces."""
    t = fraction
    v = t*(1-t)
    mean = (1-t)*left+t*right
    upper = max(mean)+9*np.sqrt(v)
    points, weight = leggauss(nodes)
    nodes1 = upper*(points+1)/2
    edges = np.stack(np.meshgrid(nodes1,nodes1,indexing="ij"),axis=-1)
    w = weight*upper/2
    x = edges-mean
    density = (np.exp(-(x[...,0]**2-2*rho*x[...,0]*x[...,1]+x[...,1]**2)
                      /(2*v*(1-rho*rho)))/(2*np.pi*v*np.sqrt(1-rho*rho)))
    survival = (vector_survival(left/np.sqrt(t),edges/np.sqrt(t),rho)
                *vector_survival(edges/np.sqrt(1-t),right/np.sqrt(1-t),rho))
    return float(w @ (density*survival) @ w)


def main():
    fixtures = [([.45,.80],[.70,.55]),([.25,.39],[.62,.82]),
                ([1.20,.65],[.31,1.05]),([.9,.81],[.44,.76])]
    records = []
    image_errors, rho_errors, derivative_errors = [], [], []
    for left, right in fixtures:
        for n in [2,3,4,5]:
            rho = -math.cos(math.pi/n)
            s,_ = bridge(left,right,rho)
            image_errors.append(abs(image_oracle(left,right,n)-s))
        rho_errors.append(abs(bridge(left,right,0)[1][4]
                              -independent_rho_derivative(left,right)))
        for rho in [-.65,0,.4,.7]:
            inputs = np.array([*left,*right,rho])
            s, grad = bridge(left,right,rho)
            fd = []
            for direction in np.eye(5):
                def ev(params):
                    return bridge(params[:2],params[2:4],params[-1])[0]
                h = 2e-5
                fd.append((ev(inputs+h*direction)-ev(inputs-h*direction))/(2*h))
            derivative_errors.extend(abs(grad-fd))
            records.append(dict(left=left,right=right,rho=rho,survival=s,
                                independent_survival=float(np.prod(marginals(left,right))),
                                derivative_rho=float(grad[4])))
    splits = []
    left, right = (np.asarray(point) for point in fixtures[0])
    for rho in [-.5,0,.4,.7]:
        whole = bridge(left,right,rho)[0]
        coarse = split_integral(left,right,rho,32)
        fine = split_integral(left,right,rho,64)
        splits.append(dict(rho=rho,whole=whole,refined=fine,error=abs(fine-whole),
                           quadrature_change=abs(fine-coarse)))
    assert max(image_errors) < 2e-12
    assert max(rho_errors) < 3e-11
    assert max(derivative_errors) < 6e-9
    assert max(row["error"] for row in splits) < 3e-9
    for row in records:
        assert row["rho"]*(row["survival"]-row["independent_survival"]) >= -1e-14
        assert row["derivative_rho"] > 0
    print(json.dumps(dict(records=records,splits=splits,image_count=len(image_errors),
                          image_max=max(image_errors),duhamel_count=len(rho_errors),
                          duhamel_max=max(rho_errors),derivative_count=len(derivative_errors),
                          derivative_fd_max=max(derivative_errors)),indent=2))


if __name__ == "__main__":
    main()
