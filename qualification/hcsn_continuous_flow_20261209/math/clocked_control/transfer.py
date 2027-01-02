"""Broadcasting NumPy implementation of the analytic, single-reset control example.

The final output axis holds net reward, risk, optimal wall and signed margin.
x is the physical active state. a is the sole learned physical parameter.
"""
import numpy as np

Z = complex(1.9409695228801614, 7.427856749953129)
C = np.array([.25, 2.])
EPS = np.array([0., .008])
SIGN = np.array([-1., 1.])


def _terms(y):
    y = np.asarray(y)[..., None]
    k = np.exp(.5*y)
    h = EPS*np.exp(Z*y)
    return C-k+h.real, -.5*k+(Z*h).real, -.75*k+(Z*(1+Z)*h).real


def _evaluate(x, a):
    x, a = np.broadcast_arrays(np.asarray(x, float), np.asarray(a, float))
    if not np.all(np.isfinite(x) & (x <= 1)):
        raise ValueError('x must be finite and at most 1')
    if not np.all((a >= .2) & (a <= .5)):
        raise ValueError('a must be within [.2, .5]')
    wall = 1-np.arccosh(np.e*np.cosh(1-a))
    active = x > wall
    y = -np.log(np.cosh(1-np.maximum(x, wall)))
    beta = -np.log(np.cosh(1-a))-1
    y = np.where(active, y, beta)
    U, Uy, _ = _terms(y)
    _, Ub, Mb = _terms(beta)
    factor = np.exp(beta-y)[..., None]
    values = SIGN*(U+factor*Ub)
    out = np.concatenate((values, wall[..., None], (x-wall)[..., None]), axis=-1)
    dx = SIGN*(Uy-factor*Ub)*np.where(active, np.tanh(1-x), 0.)[..., None]
    da = SIGN*factor*Mb*np.tanh(1-a)[..., None]
    db = np.e*np.sinh(1-a)/np.sinh(1-wall)
    dx = np.concatenate((dx, np.zeros_like(values[..., :1]),
                         np.ones_like(values[..., :1])), axis=-1)
    da = np.concatenate((da, db[..., None], -db[..., None]), axis=-1)
    return out, dx, da


def forward(x, a):
    """Return [..., 4] values at broadcast active states and reset positions."""
    return _evaluate(x, a)[0]


def jvp(x, a, dx, da):
    """Directional derivative at (x,a), with directions respecting input shapes."""
    tx = np.broadcast_to(np.asarray(dx, float), np.shape(x))
    ta = np.broadcast_to(np.asarray(da, float), np.shape(a))
    _, jx, ja = _evaluate(x, a)
    return jx*tx[..., None]+ja*ta[..., None]


def _reduce(g, arg):
    shape = np.shape(arg)
    pad = (1,)*(g.ndim-len(shape))+shape
    axes = tuple(i for i, s in enumerate(pad) if s == 1)
    return np.sum(g, axis=axes, keepdims=True).reshape(shape)


def vjp(x, a, cotangent):
    """Reverse product, returning gradients matching both original input shapes."""
    out, jx, ja = _evaluate(x, a)
    vector = np.broadcast_to(np.asarray(cotangent, float), out.shape)
    return (_reduce(np.sum(vector*jx, axis=-1), x),
            _reduce(np.sum(vector*ja, axis=-1), a))

