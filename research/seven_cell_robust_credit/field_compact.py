"""Fixed Q27 interpolation for the fourteen declared unedited HCSN fields."""
import math
from itertools import product

Q = 1 << 27
PAIR = 1 << 30
REJECT = (1 << 64) - 1
# gain, tonic, cost, discount, boundary shift as in the pinned specification.
PARAMS = (
    (.35, .2, .05, .12, -.15), (.18, .35, .08, .03, -.30),
    (.55, .1, .12, .08, 0.), (.80, .05, .20, .1, .10),
    (.25, .1, .25, .20, .30), (.65, .15, .18, .15, .15),
    (.30, .05, .1, .06, -.1),
)
SIZES = {"smoke": (5,5), "0.1B": (32,31), "0.5B": (48,46), "1B": (57,55)}


def require(ok):
    if not ok:
        raise ValueError("field interpolation contract")


def encode(x, y):
    require(-2*Q <= x <= 2*Q and -2*Q <= y <= 2*Q)
    return (x + 2*Q)*PAIR + y + 2*Q


class Dot:
    def __init__(self, native):
        self.kernel = native
        self.calls = 0

    def __call__(self, weights, values):
        require(len(weights) == len(values) and len(values) in (2,4))
        terms = [(round(w*Q), v) for w,v in zip(weights, values, strict=True)]
        packed = [encode(*pair) for pair in terms]
        packed.extend([encode(0, 0)]*(4-len(terms)))
        y = self.kernel(*packed)
        ref = (sum(w*v for w,v in terms) + Q//2)//Q
        require(y == ref + 16*Q)
        self.calls += 1
        return y - 16*Q

    def test(self):
        values = (-2*Q, -Q, -1, 0, 1, Q, 2*Q)
        for a,b,c,d in product(values, repeat=4):
            self([a/Q,b/Q,c/Q,d/Q], (d,c,b,a))
        for w in (-Q//2-1,-Q//2,-Q//2+1,Q//2-1,Q//2,Q//2+1):
            self([w/Q,0.], [1,0])
        for j in range(4):
            for value in (4*Q+1, PAIR-1, 4*Q*PAIR+4*Q+1, (4*Q+1)*PAIR, REJECT):
                args = [encode(0,0)]*4
                args[j] = value
                require(self.kernel(*args) == REJECT)
        return dict(valid=self.calls, rejected=20)


def cubic(a, n):
    x = (1+a)*(n-1)/2
    j = min(max(math.floor(x)-1, 0), n-4)
    t = x-j
    return j, ((1-t)*(2-t)*(3-t)/6, t*(2-t)*(3-t)/2,
               t*(t-1)*(3-t)/2, t*(t-1)*(t-2)/6)


class Compact:
    """The head is initially the identity. No checkpoint parameter is imported."""

    def __init__(self, scale, dot):
        n,m = SIZES[scale]
        self.dot = dot
        self.n, self.m = n,m
        def table(seq):
            return tuple(round(v*Q) for v in seq)
        dx = 2/(n-1)
        self.belief = table(1/(1+math.exp(3-j*dx)) for j in range(3*n-2))
        self.message = tuple(table(math.tanh((1+i/10)*(-2+j*dx))
                                   for j in range(2*n-1)) for i in range(7))
        self.inverse = table(1/(1+j/(n-1)) for j in range(n))
        self.discount = tuple(table(math.exp(-row[3]*(1+.5*j/(n-1)))
                                    for j in range(n)) for row in PARAMS)
        self.gate = table(j*j/(.25*(m-1)**2+j*j) for j in range(m))
        self.count = sum(map(len, (self.belief,*self.message,self.inverse,
                                   *self.discount,self.gate)))
        require(self.count == 25*n+m-9)

    def field(self, role, values):
        require(isinstance(role, int) and not isinstance(role, bool) and 0 <= role < 7)
        x,y,u,b = map(float, values)
        require(-1 <= x <= 1 and -1 <= y <= 1 and 0 <= u <= 1 and 0 <= b <= 1)
        n,m = self.n,self.m
        j,wx = cubic(x,n)
        k,wy = cubic(y,n)

        def patch(v, stride):
            rows = []
            for r in range(j, j+4):
                first = stride*r+k
                rows.append(self.dot(wy, v[first:first+4]))
            return self.dot(wx, rows)/Q

        belief = patch(self.belief, 2)
        message = patch(self.message[role], 1)
        t = u*(n-1)
        i = min(math.floor(t), n-2)
        wu = (1-(t-i), t-i)
        inv = self.dot(wu,self.inverse[i:i+2])/Q
        discount = self.dot(wu,self.discount[role][i:i+2])/Q
        z = b*(m-1)**2
        h = min(math.floor(math.sqrt(z)), m-2)
        fraction = min(1.,max(0.,(z-h*h)/(2*h+1)))
        gate = self.dot((1-fraction,fraction),self.gate[h:h+2])/Q
        gain,tonic,cost,_,shift = PARAMS[role]
        e = y-x
        utility = -(.5+cost)*e*e - .1*u - .05*(1-b)
        return (gain*e*inv+tonic*x, 1.5*(u-.5)+.5*(1-b)-.25*y+shift,
                belief, e, x+.25*(1-u)*e, utility, u, gate*(1-.5*u),
                discount*(1-.25*e*e), (1-u)*b-.25*abs(e), .5*u*b*(1+abs(e)),
                utility+b*belief-.15*u, b*message, u+.5*(1-b)+.1*abs(e))
