"""Set and dictionary comparison independent of moment algebra and matrix lookups."""
from itertools import product
from collections import Counter


def fit(receipts,budget,free):
    directions=((1,0),(0,-1),(-1,0),(0,1))
    valid=[]
    for symbols in product(directions,repeat=4):
        if not free and len(set(symbols))!=4:continue
        errors=0
        for (mode,i,j,dst),actual in receipts:
            a,b=symbols[i]
            c,d=symbols[j]
            z=(a+c,b+d)
            if mode=='position':guess=z
            elif mode=='hit':guess=int(z==dst)
            else:guess=z[0]**2+z[1]**2
            errors+=guess!=actual
            if errors>budget:break
        else:
            valid.append(dict(enumerate(symbols)))
    return valid


def predict(rows,word):
    values={(sum(m[i][0] for i in word),sum(m[i][1] for i in word)) for m in rows}
    return next(iter(values)) if len(values)==1 else None
