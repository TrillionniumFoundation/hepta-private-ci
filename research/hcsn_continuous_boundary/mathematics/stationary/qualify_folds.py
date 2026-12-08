"""Outward-interval automatic differentiation for two nondegenerate folds."""
import hashlib
import json
from pathlib import Path

import mpmath as mp

iv = mp.iv
iv.dps = 50


class Jet:
    def __init__(self, value, first=0, second=0):
        self.value, self.first, self.second = map(iv.mpf, (value, first, second))

    @staticmethod
    def coerce(other):
        return other if isinstance(other, Jet) else Jet(other)

    def __add__(self, other):
        o = self.coerce(other)
        return Jet(self.value+o.value, self.first+o.first, self.second+o.second)

    __radd__ = __add__

    def __neg__(self):
        return Jet(-self.value,-self.first,-self.second)

    def __sub__(self, other):
        return self+-self.coerce(other)

    def __rsub__(self, other):
        return self.coerce(other)+-self

    def __mul__(self, other):
        o = self.coerce(other)
        return Jet(self.value*o.value,self.first*o.value+self.value*o.first,
                   self.second*o.value+2*self.first*o.first+self.value*o.second)

    __rmul__ = __mul__

    def reciprocal(self):
        return Jet(1/self.value,-self.first/self.value**2,
                   2*self.first**2/self.value**3-self.second/self.value**2)

    def __truediv__(self, other):
        return self*self.coerce(other).reciprocal()

    def __rtruediv__(self, other):
        return self.coerce(other)*self.reciprocal()

    def exp(self):
        e = iv.exp(self.value)
        return Jet(e,e*self.first,e*(self.first**2+self.second))

    def log(self):
        return Jet(iv.log(self.value),self.first/self.value,
                   self.second/self.value-self.first**2/self.value**2)


def bias_jet(bounds):
    b = Jet(iv.mpf(bounds),1,0)
    v,D,r,q,a,tau = map(Jet, ['.5','.03125','.5','1','.2','.1'])
    k = Jet(2*r.value/(iv.sqrt(v.value**2+4*D.value*r.value)+v.value))
    delta = (-r*tau).exp(); missing = 1-delta
    gap, duration = a-b, (a-b)/v
    H = (-k*gap).exp(); psi = 2*H-H*H
    amp = missing/(1-delta*psi)
    def occupation(lam):
        return (1-(-lam*gap).exp())/(D*lam*lam+v*lam)
    Y = gap*gap/(2*v)+D*gap/(v*v)
    I = q/r*(b+D*k/r)
    Cg = q/(r*k)*(k*gap+(-k*gap).exp()-1)
    scale = q/(r*k)*(2*k+(-2*k).exp()-1)
    C = (q/(r*k)*(k*Y+occupation(k)-duration)+(I+Cg)*missing/r-I*tau)/(scale*(duration+tau))
    R = amp*(2*occupation(k)-occupation(2*k)+psi*missing/r)/(duration+tau)
    u = (b+Jet('.45'))/Jet('.4')
    return u.log()-(1-u).log()+Jet('.7')*C-Jet('14.5')*R


def main():
    results = []
    for lo,hi,sign in [('-0.271000','-0.270998',-1),('-0.107469','-0.107466',1)]:
        left,right,whole = bias_jet(lo),bias_jet(hi),bias_jet([lo,hi])
        if sign == -1:
            assert left.first.a>0 and right.first.b<0 and whole.second.b<0
        else:
            assert left.first.b<0 and right.first.a>0 and whole.second.a>0
        results.append(dict(interval=[lo,hi],left_first=str(left.first),right_first=str(right.first),
                            second_enclosure=str(whole.second), conclusion="A unique derivative zero in this interval; nonzero second derivative; parameter bias has nonzero transverse derivative -1"))
    middle_left, middle_right = bias_jet('-.175141'),bias_jet('-.175140')
    middle = bias_jet(['-.175141','-.175140'])
    assert (middle_left.value+iv.mpf('4.185')).a>0
    assert (middle_right.value+iv.mpf('4.185')).b<0 and middle.first.b<0
    result = dict(arithmetic="mpmath outward interval, 50 decimal digits; explicit second-order dual differentiation; exact decimal coefficients",
                  folds=results, scope="Two local nondegenerate folds. Does not prove there are only two folds or assign delayed dynamical stability.",
                  middle_equilibrium=dict(interval=['-.175141','-.175140'],
                    residual_left=str(middle_left.value+iv.mpf('4.185')),
                    residual_right=str(middle_right.value+iv.mpf('4.185')),
                    derivative_enclosure=str(middle.first),
                    implication="Unique equilibrium in this bracket has d'(b)<0; the independent full-law Schur argument proves a positive real eigenvalue"),
                  source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    (Path(__file__).parent/'FOLD_RESULTS.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__ == '__main__':
    main()
