"""Two independent signed Q27 linear interpolations in one HIA call."""
from itertools import product
import math

from field_compact import PARAMS, Compact, Q, REJECT, require

B = 1 << 29
PAD = Q*B+Q


def pairs(table):
    require(all(-Q <= v <= Q for v in table))
    return tuple((a+Q)*B + b+Q for a,b in zip(table,table[1:]))


def locate(table, x):
    j = min(int(x),len(table)-1)
    return table[j],round((x-j)*Q)


class Checked:
    def __init__(self, native):
        self.native = native
        self.calls = 0

    def __call__(self, a, b, u, v):
        def one(rows,w):
            first,last = divmod(rows,B)
            require(0 <= first <= 2*Q and 0 <= last <= 2*Q and 0 <= w <= Q)
            return first + ((last-first)*w+Q//2)//Q
        ret = self.native(a,b,u,v)
        require(ret == B*one(a,u)+one(b,v))
        self.calls += 1
        return ret

    def test(self):
        ends = (0,Q-1,Q,Q+1,2*Q)
        weights = (0,1,Q//2-1,Q//2,Q//2+1,Q-1,Q)
        for a,b,c,d in product(ends,repeat=4):
            for x,y in product(weights,repeat=2):
                self(a*B+b,c*B+d,x,y)
        invalid = 0
        for index in range(4):
            bad = (2*Q+1,B-1,(2*Q+1)*B,REJECT) if index < 2 else (Q+1,B,REJECT)
            for value in bad:
                args = [PAD,PAD,Q,Q]
                args[index] = value
                require(self.native(*args) == REJECT)
                invalid += 1
        return dict(valid=self.calls,rejected=invalid)


class Duo(Compact):
    def __init__(self, scale, native):
        super().__init__(scale,native)
        self.belief = pairs(self.belief)
        self.message = tuple(map(pairs,self.message))
        self.discount = tuple(map(pairs,self.discount))
        self.inverse = pairs(self.inverse)
        self.gate = pairs(self.gate)
        self.words = sum(map(len,(self.belief,*self.message,*self.discount,self.inverse,self.gate)))
        require(self.words == self.count-17)

    def field(self, role, values):
        require(isinstance(role,int) and not isinstance(role,bool) and 0 <= role < 7)
        x,y,u,b = map(float,values)
        require(-1 <= x <= 1 and -1 <= y <= 1 and 0 <= u <= 1 and 0 <= b <= 1)
        n,m = self.n,self.m
        # On a linear axis the two nonlinear outputs can use a single coordinate each.
        pa,wa = locate(self.belief, (2*x+y+3)*(.5*(n-1)))
        pb,wb = locate(self.message[role], (x+y+2)*(.5*(n-1)))
        s = self.dot(pa,pb,wa,wb)
        j = min(int(u*(n-1)),n-2)
        w = round((u*(n-1)-j)*Q)
        t = self.dot(self.inverse[j],self.discount[role][j],w,w)
        z = b*(m-1)**2
        h = min(int(math.sqrt(z)),m-2)
        alpha = min(1.,max(0.,(z-h*h)/(2*h+1)))
        g = self.dot(self.gate[h],PAD,round(alpha*Q),0)
        require(s != REJECT and t != REJECT and g != REJECT)
        belief = (s//B-Q)/Q
        message = (s%B-Q)/Q
        inv = (t//B-Q)/Q
        discount = (t%B-Q)/Q
        gate = (g//B-Q)/Q
        gain,tonic,cost,_,shift = PARAMS[role]
        e = y-x
        utility = -(.5+cost)*e*e - .1*u - .05*(1-b)
        return (gain*e*inv+tonic*x, 1.5*(u-.5)+.5*(1-b)-.25*y+shift,
                belief,e,x+.25*(1-u)*e,utility,u,gate*(1-.5*u),
                discount*(1-.25*e*e),(1-u)*b-.25*abs(e),.5*u*b*(1+abs(e)),
                utility+b*belief-.15*u,b*message,u+.5*(1-b)+.1*abs(e))
