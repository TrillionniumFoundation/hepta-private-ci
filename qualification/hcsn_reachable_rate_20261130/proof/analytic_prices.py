"""He--Xiong half-line resolvent at exact decimal contracts, using Arb ball arithmetic."""
from flint import arb as A

R, PAYOUT, VOL = A(".08"), A(".02"), A(".23")
TAX, RECOVERY, COUPON = A(".27"), A(".60"), A("6.39")
Q = A(".09")
VAR = VOL**2
MU = R - PAYOUT - VAR/2
SPEED = (MU**2 + 2*VAR*R).sqrt()
ETA, GAMMA = 2*R/(SPEED+MU), (SPEED+MU)/VAR


def cdf(z):
    return (-z/A(2).sqrt()).erfc()/2


def gaussian_tail_integral(k, a):
    z = a/VOL
    assert not k.contains(0)
    return (cdf(z)-(-k*a+(k*VOL)**2/2).exp()*cdf(z-k*VOL))/k


def hit_integral(q, k, lo, hi=None):
    speed = (MU**2 + 2*VAR*q).sqrt()
    total = A(0)
    for s in (speed, -speed):
        m = k+(MU+s)/VAR
        def tail(y):
            return (-m*y).exp()*gaussian_tail_integral(m,s-y)
        total += tail(lo)
        if hi is not None:
            total -= tail(hi)
    return total


def exp_integral(k, lo, hi):
    if hi is None:
        assert k>0
        return (-k*lo).exp()/k
    assert not k.contains(0)
    return (-k*lo).exp()*(-(-k*(hi-lo)).expm1())/k


class Prices:
    def __init__(self, principal):
        self.principal = principal
        self.pv = (-Q).exp()*(principal-COUPON/Q)
        i_f = hit_integral(A(0), ETA, A(0))
        i_g = hit_integral(Q, ETA, A(0))
        numerator = ((1-TAX)*COUPON+principal-COUPON/Q)/ETA - self.pv*(1/ETA-i_f)+(COUPON/Q)*i_g
        denominator = PAYOUT/(ETA-1)+RECOVERY*i_g
        self.wall = numerator/denominator
        assert self.wall>0

    def cash(self,k,lo,hi=None):
        const = -(1-TAX)*COUPON + COUPON/Q+self.pv-self.principal
        return (PAYOUT*self.wall*exp_integral(k-1,lo,hi) + const*exp_integral(k,lo,hi)
                -self.pv*hit_integral(A(0),k,lo,hi)
                +(RECOVERY*self.wall-COUPON/Q)*hit_integral(Q,k,lo,hi))

    def quotes(self,x):
        eq = ((-GAMMA*x).exp()*self.cash(-GAMMA,A(0),x)
              +(ETA*x).exp()*self.cash(ETA,x))/SPEED
        put = self.wall/GAMMA*(-GAMMA*x).exp()
        assert eq>0 and put>0
        return eq,put
