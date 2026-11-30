"""He-Xiong point enclosures from the frozen project's closed-form equations."""
from interval import I, Interval


def scaled_atan(reciprocal):
    z = 1/I(reciprocal)
    square = z*z
    term = total = z
    for k in range(1, Interval.bits//2+1):
        term *= -square
        total += term/(2*k+1)
    return total.inflate((term*square/(2*k+3)).abs_bound())


class Contract:
    def __init__(self):
        self.r = I(".08")
        self.payout = I(".02")
        self.sigma = I(".23")
        self.tax = I(".27")
        self.recovery = I(".60")
        self.coupon = I("6.39")
        self.principal = I("61.68")
        self.q = self.r+I(".01")
        self.var = self.sigma*self.sigma
        self.mu = self.r-self.payout-self.var/2
        self.speed = (self.mu*self.mu+2*self.r*self.var).sqrt()
        self.eta = 2*self.r/(self.speed+self.mu)
        self.gamma = (self.speed+self.mu)/self.var
        self.pi = 16*scaled_atan(5)-4*scaled_atan(239)
        self.normalizer = (2*self.pi).sqrt()
        self.if0 = self.hit_integral(0, self.eta, I(0), None)
        self.ig0 = self.hit_integral(self.q, self.eta, I(0), None)
        self.denom = self.payout/(self.eta-1)+self.recovery*self.ig0

    def cdf_at_nonnegative(self, z):
        u = z*z/2
        term = total = z
        # The omitted terms alternate with decreasing magnitudes from k+1 onward.
        n = Interval.bits
        if u.hi >= n*Interval.scale:
            raise ValueError("normal CDF Taylor truncation too short")
        for k in range(1, n+1):
            term *= -u/k
            total += term/(2*k+1)
        return I("0.5")+total.inflate((term*u/(n+1)/(2*n+3)).abs_bound())/self.normalizer

    def cdf(self, z):
        def at(point):
            if point < 0:
                return 1-self.cdf_at_nonnegative(Interval(-point, -point))
            return self.cdf_at_nonnegative(Interval(point, point))
        return Interval(at(z.lo).lo, at(z.hi).hi)

    def gaussian_integral(self, k, a):
        z = a/self.sigma
        kw = k*self.sigma
        return (self.cdf(z)-(-k*a+kw*kw/2).exp()*self.cdf(z-kw))/k

    def hit_integral(self, q, k, low, high):
        speed = (self.mu*self.mu+2*q*self.var).sqrt()
        total = I(0)
        for v in [speed, -speed]:
            rate = k+(self.mu+v)/self.var
            start = (-rate*low).exp()*self.gaussian_integral(rate, v-low)
            end = I(0) if high is None else (-rate*high).exp()*self.gaussian_integral(rate, v-high)
            total += start-end
        return total

    def quotes(self, factor, grid):
        par = self.principal*factor
        coupon_over_rate = self.coupon/self.q
        a = (-self.q).exp()*(par-coupon_over_rate)
        numer = ((1-self.tax)*self.coupon+par-coupon_over_rate)/self.eta
        numer += -a*(1/self.eta-self.if0)+coupon_over_rate*self.ig0
        wall = numer/self.denom
        constant = -(1-self.tax)*self.coupon+coupon_over_rate+a-par

        def cash(k, low, high):
            def integral(rate):
                start = (-rate*low).exp()
                end = I(0) if high is None else (-rate*high).exp()
                return (start-end)/rate
            return (self.payout*wall*integral(k-1)+constant*integral(k)
                    -a*self.hit_integral(0, k, low, high)
                    +(self.recovery*wall-coupon_over_rate)*self.hit_integral(self.q, k, low, high))

        equity = [((-self.gamma*x).exp()*cash(-self.gamma, I(0), x)
                   +(self.eta*x).exp()*cash(self.eta, x, None))/self.speed for x in grid]
        put = [wall/self.gamma*(-self.gamma*x).exp() for x in grid]
        return wall, [equity, put]
