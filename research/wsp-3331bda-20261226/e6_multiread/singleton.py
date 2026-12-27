"""Integer interval exclusion of one altered hidden coordinate plus a free readout."""
from reduced import F,HERE,np,json,digest,check,BASE,plan,CTX
from budget import terms,ERR
from misses import panels
from rescue import O,H
from functools import lru_cache

# Dyadic units for pre-activations, words, and the perturbation domain.
P=1<<26
B=1<<100
D=1<<24
CAP=5*D//8
assert ERR==F(1,P)


def ceil(n,d):
    return -((-n)//d)


@lru_cache(maxsize=200000)
def enclosing(u):
    """Tanh bounds for exact input u/P, output in units of B."""
    if u<0:
        l,h=enclosing(-u)
        return -h,-l
    # At y = u/(P*2^20), y - y^3/3 <= tanh(y) <= y.
    g=u*(B//P//2**20)
    lo=max(0,g-ceil(g**3,3*B*B))
    hi=min(B,g)
    for _ in range(20):
        lo=2*lo*B*B//(B*B+lo*lo)
        hi=min(B,ceil(2*hi*B*B,B*B+hi*hi))
    assert 0<=lo<=hi<=B
    return lo,hi


def word(v):
    z=F(v)*B
    assert z.denominator==1
    return int(z)


def verify():
    Hs=terms()
    report=json.loads((HERE/'budget.json').read_bytes())
    weights=report['weights']
    assert [j for j,w in weights]==[3,8] and min(w for j,w in weights)>0
    p=panels()['cheap'][627]
    t=plan(p)[0]['reduced'][0][1]
    states,_,_=check(p,t)
    m=[]
    X=[]
    for j,k in weights:
        s=states[t[j].path]
        mass,bank,pub=BASE.represent(p,s)
        m.append(k*(2*int(t[j].q)-1))
        X.append(np.r_[pub,mass,bank,1.])
    assert np.max(np.abs(X))<=2 and np.max(np.abs(H))+.625<=16
    original=[sum(k*word(Hs[j,i]) for j,k in weights) for i in range(49)]
    w=list(map(word,O[3]))
    deficit=-sum(a*b for a,b in zip(original,w,strict=True))-sum(abs(n) for n in m)*B*B//P
    norm2=sum(x*x for x in original)
    count=total=maximum=0
    hardest=None
    # Actor convention: frozen inputs, 48 first-layer units, 85 features and one bias.
    for i in range(48):
        base=[sum(F(a)*F(b) for a,b in zip(H[i],x,strict=True)) for x in X]
        for j in range(86):
            # Outward rounding of the unchanged affine sum and the coefficient.
            intercept=[a*P//1 for a in base]
            coef=[F(x[j])*P//1 for x in X]
            def hidden_range(z,a,b):
                # Floor error of the coefficient contributes less than 1/P
                # for |delta|<=5/8. Add 1/P for actor arithmetic.
                l=coef[z]*a
                h=coef[z]*b
                low=intercept[z]+min(l,h)//D-2
                high=intercept[z]+ceil(max(l,h),D)+3
                return enclosing(low)[0]-B//P,enclosing(high)[1]+B//P
            def reject(a,b):
                low=high=0
                for z in (0,1):
                    l,h=hidden_range(z,a,b)
                    low+=min(m[z]*l,m[z]*h)
                    high+=max(m[z]*l,m[z]*h)
                r2=CAP**2-(0 if a<=0<=b else min(a*a,b*b))
                # The optimistic logit function is convex in the single changed
                # hidden coordinate, so it is bounded by the two endpoint values.
                for value in (low,high):
                    d=deficit-(value-original[i])*w[i]
                    n=norm2+value**2-original[i]**2
                    if d<=0 or d*d*D*D<=r2*n*B*B:
                        return False
                return True
            seen=0
            stack=[(-CAP,CAP)]
            while stack:
                a,b=stack.pop()
                if reject(a,b):
                    seen+=1
                    continue
                if b-a<=1:
                    raise ArithmeticError((i,j,a,b,'not certified'))
                mid=(a+b)//2
                stack.extend(((a,mid),(mid,b)))
            count+=1
            total+=seen
            if seen>maximum:
                maximum=seen
                hardest=[i,j]
    assert count==4128
    return dict(case='cheap 627',first_layer_coordinates=count,intervals=total,
                max_intervals=maximum,argmax=hardest,rounding_allowance='2^-26',
                pins={k:digest(HERE/k) for k in ('budget.json','singleton.py','rescue.py')})


if __name__=='__main__':
    print(json.dumps(verify(),sort_keys=True,indent=2))
