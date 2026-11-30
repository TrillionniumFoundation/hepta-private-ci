"""Frozen 12-bin HCSN and its tangent, enclosed with sparse uniformization."""
from collections import namedtuple

from interval import I, Interval
from prices import Contract


N = 12
FRAME = ".25"
Frame = namedtuple("Frame", "drift firing wall d_wall d_firing population d_population signal d_signal")


def dot(a, b):
    return sum((x*y for x, y in zip(a, b)), I(0))


def bernoulli(u):
    """Return B(u)=u/(exp(u)-1) and B'(u), including the removable zero."""
    if u.abs_bound().hi < Interval.scale//2:
        term = rel = I(1)
        slope_term = slope = I(".5")
        for k in range(1, Interval.bits//3+1):
            term = term*u/(k+1)
            rel += term
            slope_term = slope_term*u*(k+1)/(k*(k+2))
            slope += slope_term
        # The ratio of successive terms has magnitude at most 1/2.
        rel = rel.inflate((term*u/(k+2)).abs_bound()*2)
        slope = slope.inflate((slope_term*u*(k+2)/((k+1)*(k+3))).abs_bound()*2)
        return 1/rel, -slope/(rel*rel)
    e = u.exp()
    denom = e-1
    return u/denom, (denom-u*e)/(denom*denom)


def apply_row(v, bands):
    left, middle, right = bands
    return [v[0]*middle[0]+v[1]*left[1],
            *(v[j-1]*right[j-1]+v[j]*middle[j]+v[j+1]*left[j+1] for j in range(1, N)),
            v[N-1]*right[N-1]+v[N]*middle[N]]


def apply_column(bands, v):
    left, middle, right = bands
    return [middle[0]*v[0]+right[0]*v[1],
            *(left[j]*v[j-1]+middle[j]*v[j]+right[j]*v[j+1] for j in range(1, N)),
            left[N]*v[N-1]+middle[N]*v[N]]


class Cell:
    def __init__(self):
        c = Contract()
        self.dt = I(FRAME)
        self.base = c.mu
        self.diffusion = c.var/2
        self.gain = (1+I("-1.5").exp()).log()
        self.grid = [I(".015")+j*(I("1.30")-I(".015"))/(N-1) for j in range(N)]
        faces = [I(0), *((a+b)/2 for a, b in zip(self.grid, self.grid[1:])),
                 self.grid[-1]+(self.grid[-1]-self.grid[-2])/2]
        self.volume = [b-a for a, b in zip(faces, faces[1:])]
        spots = [I(0), *self.grid]
        self.dx = [b-a for a, b in zip(spots, spots[1:])]
        self.reset = [I(0)]*N
        self.reset[3] = (I(".30")-self.grid[2])/self.dx[3]
        self.reset[2] = 1-self.reset[3]
        assert self.reset[2].sign() == self.reset[3].sign() == 1
        self.wall, _ = c.quotes(I(1), [])
        lo, quotes_lo = c.quotes(I(".72"), self.grid)
        hi, quotes_hi = c.quotes(I("1.28"), self.grid)
        self.wall_gain = (hi-lo)/(2*self.wall)
        self.price = [[(x+y)/2 for x, y in zip(row_lo, row_hi)]
                      for row_lo, row_hi in zip(quotes_lo, quotes_hi)]
        self.price_slope = [[(y-x)/2 for x, y in zip(row_lo, row_hi)]
                            for row_lo, row_hi in zip(quotes_lo, quotes_hi)]
        # A constant Poisson mean across every certified drift, including its tangent.
        self.lam = 32
        self.terms = Interval.bits//2+85
        self.weights = [I(-self.lam).exp()]
        for k in range(1, self.terms+1):
            self.weights.append(self.weights[-1]*self.lam/k)
        factor = self.lam/(I(self.terms+2))
        self.tail = (self.weights[-1]*self.lam/(self.terms+1)/(1-factor)).abs_bound()
        self.first_tail = self.lam*(self.weights[-1]+self.tail)

    def kernel(self, mu):
        left, right, dleft, dright = ([I(0)]*(N+1) for _ in range(4))
        for j in range(1, N+1):
            for rates, derivative, edge, sign in (
                    (left, dleft, j-1, 1), (right, dright, j, -1)):
                if edge == N:
                    continue
                dx = self.dx[edge]
                u = sign*mu*dx/self.diffusion
                b, db = bernoulli(u)
                weight = self.dt/(self.lam*self.volume[j-1])
                rates[j] = weight*self.diffusion/dx*b
                derivative[j] = sign*weight*db
        middle = [1-a-b for a, b in zip(left, right)]
        dmiddle = [-a-b for a, b in zip(dleft, dright)]
        if min(x.lo for x in middle) <= 0 or min(x.lo for x in (*left, *right)) < 0:
            raise ValueError(f"uniformization kernel not enclosed as stochastic at drift {mu.display()}")
        dp_bound = max((a.abs_bound()+b.abs_bound()+c.abs_bound()).hi
                       for a, b, c in zip(dleft, dmiddle, dright))
        return (left, middle, right), (dleft, dmiddle, dright), Interval(dp_bound, dp_bound)

    def propagate(self, p, dp, mu, dmu):
        bands, derivative, derivative_norm = self.kernel(mu)
        # Column 0 is the row action on the mass. Columns 1: act on its tangents.
        powers = [[I(0), *row] for row in (p, *dp)]
        totals = [[self.weights[0]*x for x in row] for row in powers]
        drift_power = [I(0)]*(N+1)
        drift_total = drift_power.copy()
        for weight in self.weights[1:]:
            if dp:
                drift_power = [x+y for x, y in zip(apply_row(drift_power, bands),
                                                   apply_row(powers[0], derivative))]
                drift_total = [a+weight*b for a, b in zip(drift_total, drift_power)]
            powers = [apply_row(row, bands) for row in powers]
            totals = [[a+weight*b for a, b in zip(total, row)] for total, row in zip(totals, powers)]
        mass_norm = sum(x.abs_bound() for x in p)
        drift_error = self.first_tail*mass_norm*derivative_norm
        drift_total = [x.inflate(drift_error) for x in drift_total]
        out = [x.inflate(self.tail*mass_norm) for x in totals[0]]
        tangents = []
        for row, deriv, sensitivity in zip(totals[1:], dp, dmu):
            error = self.tail*sum(x.abs_bound() for x in deriv)
            tangents.append([x.inflate(error)+sensitivity*y for x, y in zip(row, drift_total)])
        return out, tangents

    def hit(self, mu):
        bands, _, _ = self.kernel(mu)
        col = [I(1), *([I(0)]*N)]
        out = [self.weights[0]*x for x in col]
        for weight in self.weights[1:]:
            col = apply_column(bands, col)
            out = [a+weight*b for a, b in zip(out, col)]
        return [x.inflate(self.tail) for x in out[1:]]

    def drift(self, center, prices, prev_mark, signal):
        mark = (1+self.wall_gain*signal).log()
        strengths = [(quote/20).tanh() for quote in prices]
        mu = (self.base-I(".7")*signal+self.gain*(strengths[0]*(I(".30")-center)-strengths[1])
              +(prev_mark-mark)/self.dt)
        return mu, mark, strengths

    def path(self, inputs, directions=(), *, initial=None, raw=False, initial_derivatives=None):
        if initial is None:
            p, refractory, mark = self.reset.copy(), I(0), I(0)
            dp = [[I(0)]*N for _ in directions]
            prices = [dot(p, row) for row in self.price]
        else:
            p, dp, refractory, mark, prices = initial
        # At a supplied initial state the tangent directions keep the exposed
        # summary, including both prices, the refractory mass and wall, fixed.
        if initial_derivatives is None:
            df = dm = [I(0)]*len(dp)
            dprices = [[I(0), I(0)] for _ in dp]
        else:
            df, dm, dprices = initial_derivatives
        history = []
        for t, input_value in enumerate(inputs):
            if raw:
                signal = (input_value+I(".10")*mark+I(".25")*refractory).tanh()
                ds = [(1-signal*signal)*(I(".10")*dm_i+I(".25")*df_i)
                      for dm_i, df_i in zip(dm, df)]
            else:
                signal = input_value
                ds = [I(int(j == t)) for j in directions]
            mass = sum(p)
            assert mass.lo > 0
            center = dot(p, self.grid)/mass
            mu, new_mark, strength = self.drift(center, prices, mark, signal)
            dnew_mark = [self.wall_gain*s/(1+self.wall_gain*signal) for s in ds]
            dmu = []
            for row, dq, s, old, new in zip(dp, dprices, ds, dm, dnew_mark):
                dcenter = dot(row, [x-center for x in self.grid])/mass
                de, dk = [(1-b*b)*d/20 for b, d in zip(strength, dq)]
                dmu.append(-I(".7")*s+self.gain*(de*(I(".30")-center)-strength[0]*dcenter-dk)
                           +(old-new)/self.dt)
            out, dout = self.propagate(p, dp, mu, dmu)
            p = [x+refractory*r for x, r in zip(out[1:], self.reset)]
            dp = [[x+f*r for x, r in zip(row[1:], self.reset)] for row, f in zip(dout, df)]
            refractory, mark, df, dm = out[0], new_mark, [row[0] for row in dout], dnew_mark
            tables = [[x+signal*y for x, y in zip(row, slope)]
                      for row, slope in zip(self.price, self.price_slope)]
            prices = [dot(p, row) for row in tables]
            dprices = [[dot(d, row)+s*dot(p, slope) for row, slope in zip(tables, self.price_slope)]
                       for d, s in zip(dp, ds)]
            history.append(Frame(mu, refractory, mark, dm, df, p, dp, signal, ds))
        return p, dp, refractory, mark, prices, history

    def moment_rows(self, signal=0):
        tables = [[x+signal*y for x, y in zip(row, slope)]
                  for row, slope in zip(self.price, self.price_slope)]
        return [[I(1)]*N, self.grid, *tables]

    def probe_rows(self, p, mark, prices, probes):
        center = dot(p, self.grid)/sum(p)
        return [self.hit(self.drift(center, prices, mark, signal)[0]) for signal in probes]
