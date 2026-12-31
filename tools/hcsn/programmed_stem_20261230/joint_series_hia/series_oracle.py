"""Scalar oracle uses unrestricted Python integers, division and a stable sort."""

S = 2**24
P = 31 * (2**19)
C = 2**15
START = (S//16,)*16


def oracle(w, l):
    """Both inputs are sequences of 16 ordinary Python integers."""
    if (len(w)!=16 or len(l)!=16 or sum(w)!=S or
        any(type(x) is not int or not (0<=x<=S) for x in (*w,*l))):
        raise ValueError("input")
    products = [a*b for a,b in zip(w,l)]
    total = sum(products)
    if not total:
        raise ValueError("no support")
    base, rem = zip(*(divmod(P*v,total) for v in products))
    remaining = P-sum(base)
    ranks = [0]*16
    new = [x+C for x in base]
    for rank,index in enumerate(sorted(range(16),key=lambda i: (-rem[i],i))):
        ranks[index] = rank
        if rank<remaining:
            new[index] += 1
    if not (0<=remaining<16 and sum(new)==S and min(new)>=C):
        raise ArithmeticError("simplex")
    return (*new,*base,*rem,*products,*ranks,total,remaining)
