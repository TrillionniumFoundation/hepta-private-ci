"""Independent small portfolios, exact tie checks and mixed weak heads."""
from fractions import Fraction
from itertools import product
import numpy as np
from blend import Q,Panel,SPAN,receipt,tickets,errors,weights,gross,ce,check,FEES


def test():
    rng=np.random.default_rng(5231)
    e=np.array([[3,4,3,4,-2,-4,-4,-2],[4,5,4,5,-3,-5,-5,-3]])
    y=np.array([0,0,1,1,0,0,1,1])
    u=np.array([Q//2,Q//2])
    for _ in range(30):
        v,n=errors(u,e,y)
        exact=[round(Fraction(int(a),Q)+int(b))-int(b)for a,b in zip(u@e,y)]
        check(exact==v.tolist() and (n==8 if u[0]==u[1] else n==0),"ties")
        u=tickets(weights(rng.random((1,2))))[0]
    n=4
    table={"text":rng.uniform(.74,.98,(n,3))}
    for h,s in enumerate(SPAN):
        for i in range(n):
            table[f"d{h+1}_{i}"]=rng.integers(-s//2,s//2,(2,11))
            table[f"p{h+1}_{i}"]=rng.integers(0,2,11)
    idx=np.arange(n)
    scope=[0,1]
    p=Panel(table,idx,scope)
    gap=0.
    for t in range(3):
        plan=p.solve(t)
        gap=max(plan["gap"],gap)
        for w in (np.array(plan["w"]),np.full((3,2),.5),weights(rng.random((3,2)))):
            r=p.quote(w,t)
            for z in product(np.arange(9)/8.,repeat=3):
                a=np.stack((z,1.-np.array(z)),1)
                q,_=receipt(table,idx,scope,t,tickets(a))
                bound=r["ce"]+r["gap"]+1.e-12
                check(ce(gross(q)-FEES[t])<=bound+r["rounding"] and
                      ce(gross(p.marks(a,t)[0])-FEES[t])<=bound,"support and quantization")
    print("grid",3*3*9**3,"largest continuous gap",gap)


if __name__=="__main__":
    test()
