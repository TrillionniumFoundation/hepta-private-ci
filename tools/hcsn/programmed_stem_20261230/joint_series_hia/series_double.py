"""Independent real-likelihood Hamilton controls. No parent module imports."""
from settings import np,check
from series_oracle import C,P,S


def replay(w,l):
    """Match the binary64 operation order in the frozen parent."""
    mass = w*l
    v = mass/mass.sum(1,keepdims=True)*P
    base = np.floor(v).astype("<i8")
    k = P-base.sum(1)
    check(((k>=0)&(k<=16)).all(),"floating apportionment")
    # Equivalent to sorting the signed remainders once and scattering.
    order = np.argsort(base-v,axis=1,kind="stable")
    rank = np.argsort(order,axis=1)
    return base+C+(rank<k[:,None])


def dyadic(w,l):
    """Exact Hamilton apportionment of binary64 inputs viewed as dyadics."""
    result = []
    for prior,row in zip(w.tolist(),l.tolist()):
        pairs = [v.as_integer_ratio() for v in row]
        den = max(b for a,b in pairs)
        products = [p*a*(den//b) for p,(a,b) in zip(prior,pairs)]
        total = sum(products)
        quotient,rem = zip(*(divmod(x*P,total) for x in products))
        k = P-sum(quotient)
        winners = sorted(range(16),key=rem.__getitem__,reverse=True)[:k]
        z = [u+C for u in quotient]
        for i in winners:
            z[i] += 1
        result.append(z)
    return np.array(result,"<u4")


def mean_and_evidence(w,l,m):
    v = w*l
    d = v.sum(1)
    check((d>0).all())
    return (v*m).sum(1)/d,d/S
