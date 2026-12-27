"""Rational interpolation bounds. Real-valued host formulas, Q27 tables and weights."""
from fractions import Fraction as F
import json

DIMS = ((32, 31), (48, 46), (57, 55))


def certificates():
    e = F(1, 2**28)
    L = F(7,4)
    # First cubic layer, then the orthogonal layer. Each dot itself rounds once.
    first = (L+4*e)*e + 4*e + e
    second = (L+4*e)*first + 4*e*L + e
    linear = (1+2*e)*e + 2*e + e
    if not (first < 7*e and L+first < 2 and second < 21*e and linear < 5*e):
        raise ArithmeticError("Q27 bound")
    rows = []
    for n,m in DIMS:
        h = F(2,n-1)
        t = F(1,n-1)
        q = F(1,4)
        gaps = []
        for i in range(m-1):
            a,b = F(i,m-1)**2,F(i+1,m-1)**2
            gaps.append(q*(b-a)**2/(4*(q+a)**2*(q+b)))
        z = dict(drive=F(8,5)*(t*t/4+5*e),
                 belief=(8+L/2)*h**4/24+21*e,
                 gate=max(gaps)+5*e,
                 continuation=t*t/800+5*e,
                 communication=(1+L)*16*F(8,5)**4*h**4/24+21*e)
        if not max(z.values()) < F(679,10**6):
            raise ArithmeticError("field bound")
        rows.append(dict(n=n,m=m,table=25*n+m-9,original=98*n**3*m,
                         worst_gate_left=gaps.index(max(gaps)),
                         upper_billionths={k:-(-u*10**9//1) for k,u in z.items()}))
    return rows


if __name__ == "__main__":
    print(json.dumps(certificates(),sort_keys=True,indent=2))
