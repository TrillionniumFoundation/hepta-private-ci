"""Label-free checks. The core certificates never access examples or predicted labels."""
from fractions import Fraction as F
from math import factorial,sqrt
from pathlib import Path

import numpy as np

if __package__:
    from .field_check import Field,Q,SIZES,affine_grid,check,compute29,digest,pair,tokens,bias,modes
else:
    from field_check import Field,Q,SIZES,affine_grid,check,compute29,digest,pair,tokens,bias,modes


# Fixed-point interval arithmetic with outward rounding.
B = 10**42


class I:
    __slots__ = ('lo','hi')

    def __init__(self,lo,hi):
        check(lo<=hi,'interval order')
        self.lo,self.hi = lo,hi

    @staticmethod
    def coerce(x):
        if isinstance(x,I):
            return x
        check(type(x) is int,'integer coefficient')
        return I(x*B,x*B)

    def __neg__(self):
        return I(-self.hi,-self.lo)

    def __add__(self,other):
        q = self.coerce(other)
        return I(self.lo+q.lo,self.hi+q.hi)

    __radd__ = __add__

    def __sub__(self,other):
        return self+(-self.coerce(other))

    def __rsub__(self,other):
        return (-self)+other

    def __mul__(self,other):
        q = self.coerce(other)
        products = [a*b for a in (self.lo,self.hi) for b in (q.lo,q.hi)]
        return I(min(products)//B,-((-max(products))//B))

    __rmul__ = __mul__

    def __truediv__(self,other):
        q = self.coerce(other)
        check(q.lo>0 or q.hi<0,'division at zero')
        if q.hi<0:
            return (-self)/(-q)
        return self*I((B*B)//q.hi,-((-B*B)//q.lo))

    def __rtruediv__(self,other):
        return self.coerce(other)/self

    def clip(self):
        return I(min(B,max(0,self.lo)),min(B,max(0,self.hi)))


def exp(x):
    # |x|<=6, terms from k=81 onward have successive ratio <=6/82.
    # Enclose their sum in magnitude by twice the first possible term.
    check(-6*B<=x.lo<=x.hi<=6*B,'exp domain')
    first = I.coerce(1)
    total = first
    for k in range(1,81):
        first = (first*x)/k
        total = total+first
    radius = (2*B*6**81+factorial(81)-1)//factorial(81)
    return total+I(-radius,radius)


def response(q,c):
    # q is an integer numerator over 40. For these codes both drives are below the wall.
    depth = I.coerce(33-q)/40
    check(depth.lo>0,'wall')
    z = exp(-depth)
    gap = 1-z
    a = (2+z)*469/2474+(3+2*z+z*z)*2944/11133
    call = (gap*gap*a+(depth*z*z*z*z-gap)*640/3711).clip()
    put = ((1+3*depth)*exp(-3*depth)).clip()
    hit = (5+4*depth)/8*z*z
    t = I.coerce(4*c-5)/2
    step = (1+19/(1+exp(-t)))/20
    steady = 1/(1+2*hit)
    target = (3*call+9*put+4*steady*hit)/16
    v = (4*hit-1)*step/4
    db = exp(-3*step/4)
    cross = 3*hit*step*db*((1-exp(-v))/v)/16
    y = db/2+(1-db)*target+cross*(I.coerce(1)/2-steady)
    return 6*y-I.coerce(9)/4


def rank(a):
    """Exact echelon form, retaining the two free-column relations."""
    m = [[F(int(x)) for x in row] for row in a]
    pivots = []
    for j in range(a.shape[1]):
        i = len(pivots)
        source = next((k for k in range(i,len(m)) if m[k][j]),None)
        if source is None:continue
        m[i],m[source] = m[source],m[i]
        m[i] = [x/m[i][j] for x in m[i]]
        for k in range(len(m)):
            if i==k or not m[k][j]:continue
            t = m[k][j]
            m[k] = [x-t*y for x,y in zip(m[k],m[i])]
        pivots.append(j)
    omitted = sorted(set(range(a.shape[1]))-set(pivots))
    return len(pivots),omitted,[[r[j] for j in omitted] for r in m[:len(pivots)]]


def injection(field):
    n,free,relation = rank(field.weight)
    check(n==71 and free==[56,67],'rank of rational drive matrix')
    # A collision would yield a ternary kernel vector. Test all free-coordinate pairs.
    nonzero = 0
    for a in (-1,0,1):
        for b in (-1,0,1):
            if (a or b) and all(x*a+y*b in (-1,0,1) for x,y in relation):
                nonzero += 1
    check(nonzero==0 and relation[26]==[F(1,10),F(-12)],'binary injection')
    check(rank(np.vstack([field.weight,field.core]))[0]==73,'combined rank')
    activations = field.encode(field.terms)
    # A separator absent from all tokenized phrases makes independent concatenation possible.
    sep = 'zqx000zqx'
    check(not any(sep in term for term in field.terms),'separator')
    singles = []
    for i in range(73):
        desired = np.zeros(73,dtype=np.int32)
        desired[i] = 1
        for x,y in field.links:
            if x==i:desired[y] = 1
        possible = np.flatnonzero(np.all(activations==desired,axis=1))
        check(len(possible)>0,'reachable building block')
        if sum(desired)==1:singles.append(field.terms[possible[0]])
    check(len(singles)==71 and len(set(sum(field.links,())))==4,'independent separators')
    def trace(xs):
        return tokens(' '.join(' '.join(t)+' '+sep for t in xs))
    forward,backward,doubled = trace(singles),trace(reversed(singles)),trace(singles+singles)
    check(forward!=backward and len(doubled)>len(forward),'sequence difference')
    check(len(' '.join(doubled))<=20000,'public batch length')
    check(len(np.unique(field.encode([forward,backward,doubled]),axis=0))==1,'ordered collapse')
    return dict(aliases=len(field.terms),unique_phrases=len(set(field.terms)),
                rational_drive_rank=n,combined_rank=73,free_zero_based=free,
                row26_relation=[str(a) for a in relation[26]],nonzero_ternary_kernel=nonzero,
                independently_triggered_singletons=len(singles),reachable_masks=9*(1<<69),
                permutations_per_example=str(factorial(71)))


def grid_check(field):
    codes = sorted(set().union(*field.possibilities()))
    intervals = [response(u,c)-response(-u,c) if u else I.coerce(0) for u,c in codes]
    u,c = np.array(codes,dtype=np.int64).T
    d,t = affine_grid(u,c)
    f32 = pair(d,t)
    q29 = compute29(d,t)
    distinct = {}
    for idx,code in enumerate(codes):
        key = code if code[0] else (0,0)
        if key in distinct:
            k = distinct[key]
            check(q29[idx]==q29[k]==0 and f32[idx]==f32[k]==0,'zero tie')
        distinct[key] = idx
    sequence = sorted(distinct.values(),key=lambda i:intervals[i].lo)
    gap = min(intervals[j].lo-intervals[i].hi for i,j in zip(sequence,sequence[1:]))
    check(gap>4*B//100000 and all(intervals[i].hi-intervals[i].lo < B//10**30
                                for i in sequence),'strict separation')
    check((np.diff(f32[sequence])>0).all() and (np.diff(q29[sequence])>0).all(),'finite ordering')
    def maxerror(v):
        err = max(abs(F.from_float(float(v[i]))-F(k,B))
                  for i,a in enumerate(intervals) for k in (a.lo,a.hi))
        check(err<F(1,10**6),'ideal arithmetic bound')
        return float(err)
    for i,j in zip(sequence,sequence[1:]):
        check(intervals[j].hi-intervals[i].lo<B//10000 or
              intervals[j].lo-intervals[i].hi>B//10000,'threshold ambiguity')
    checks = dict(codes=len(codes),levels=len(sequence),drive_min=int(u.min()),drive_max=int(u.max()),
                  smallest_gap_lower_scaled_1e12=gap*10**12//B,
                  adjacent_pairs_within_1e_minus_4=sum(intervals[j].hi-intervals[i].lo<B//10000
                                                for i,j in zip(sequence,sequence[1:])),
                  approximate_f32_error=maxerror(f32),approximate_q29_error=maxerror(q29/Q))
    return checks


def shallow_counterexample(field):
    # Search only the frozen aliases, with no benchmark files.
    codes = np.unique(field.encode(field.terms),axis=0)
    u,c = field.code(codes)
    d,t = affine_grid(u,c)
    exact = compute29(d,t)/Q
    baseline = (u/40.)/(1.+np.exp(2.5-2*c))
    margins = [np.diff(np.sort(v,axis=1)[:,-2:],axis=1).ravel() for v in [exact,baseline]]
    group = (exact.argmax(1)!=baseline.argmax(1))&(np.minimum(*margins)>1.e-4)
    check(group.any(),'strict non-equivalence witness')
    i = int(np.flatnonzero(group)[0])
    a,b = np.argmax(exact[i]),np.argmax(baseline[i])
    def witness(x,n):
        if n=='depth':
            return response(x[0],x[1])-response(-x[0],x[1])
        return (I.coerce(x[0])/40)/(1+exp(I.coerce(5-4*x[1])/2))
    for label,j in [('depth',a),('gate',b)]:
        values = [witness((int(q),int(t)),label) for q,t in zip(u[i],c[i])]
        check(values[j].lo-max(r.hi for m,r in enumerate(values) if m!=j) > 725*B//1000000,
              'strict witness margins')
    return dict(distinct_alias_patterns=len(codes),strict_disagreements=int(group.sum()),
                recurrent_integer_code=[int(u[i,a]),int(c[i,a])],
                sigmoid_integer_code=[int(u[i,b]),int(c[i,b])],
                min_margin=float(min(m[i] for m in margins)))


def run(field):
    result = grid_check(field)
    return dict(injection=injection(field),grid=result,gate=shallow_counterexample(field))


if __name__=='__main__':
    import argparse,json
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('tables',type=Path)
    args = p.parse_args()
    print(json.dumps(run(Field.read(args.tables)),indent=2))


def geometry_limits():
    """Conditional upper bound for recovering an integer grid, not the 1e-4 empirical test."""
    eta,unit = F(1,100000),F(1,2**24)
    work = (2*2560+8)*unit
    g = F(31,100000)
    check(work/(1-work)<g,'F32 accumulation')
    lo,hi = F(9998,10000),F(10002,10000)
    check(lo**2 <= (1-eta)**2*(1-g)*(1-unit)**2,'RMS lower')
    check(hi**2 >= ((1+eta)**2+F(101,10**8))*(1+g)*(1+unit)**2,'RMS upper')
    delta = eta + (1+eta)*max((1+unit)/lo-1,1-(1-unit)/hi)
    limit = F(211,10**6)
    check(delta<limit,'norm error')
    out = {}
    for key,norm,bias,radius in [('drive',6,1,F(1,80)),('time',40,8,F(1))]:
        bound = 75*eta+norm*limit+g*(norm*(1+limit)+bias)
        check(bound<radius,'grid recovery')
        out[key] = dict(worst_affine_error=float(bound),snap_limit=float(radius))
    return out


def old_task(field,patch,installed,receipts):
    result = {}
    check(len(receipts)==3 and set(row['size'] for row in receipts)==set(SIZES),'retention set')
    for k,d in SIZES.items():
        info = installed[k]
        report = next(r for r in receipts if r['size']==k)
        check(report['restored'] and report['passed'] and report['decisions']==128 and
              not report['changes'] and report['lexical_mismatches']==0 and
              report['cpu_lexical']==report['gpu_lexical'] and report['cpu_actions']==report['gpu_actions'],
              'recorded decisions')
        counts = report['errors']
        check(counts['codes']['n']==733*4 and counts['h']['n']==128*d,'old task coverage')
        check(set(counts)=={'PERC','MEM','PRED','CTRL','VERIFY','ACT','LEARN','h','state','codes'},
              'heads and states')
        peak = max(r['peak'] for r in counts.values())
        check(peak<=1e-4,'reported retention')
        u = modes(d)
        result[k] = dict(reported_peak=peak,reported_decisions=128,reported_old_addresses=733)
        for key,maxnorm in [('drive',6),('time',40)]:
            meta = info[key]
            w = np.fromfile(patch/k/(key+'.f32'),'<f4').reshape(154,d)
            check(digest(w)==meta['after'] and w.size==meta['size'] and
                  np.isfinite(w).all() and meta['max_coefficient_error']<1e-5,'patch')
            coeff = w.astype(float)@u*sqrt(d/75)
            target = np.zeros_like(coeff)
            if key=='drive':
                target[0::2,0],target[0::2,1:-1] = field.offset/40,field.weight/40
                target[1::2] = -target[0::2]
            else:
                target[:,0] = -2.5
                target[:,1:-1] = 2*np.repeat(field.core,2,axis=0)
            coeff[:,0] += bias(key)
            residual = np.max(np.abs(target-coeff))
            norm = float(np.linalg.norm(w.astype(float),axis=1).max()*sqrt(d))
            check(norm<maxnorm and residual<1.4e-8,'full projections or norms')
            leak = float(meta['max_protected_projection']*sqrt(773*d))
            result[k][key] = dict(edited_values=int(w.size),scaled_row_norm=round(norm,9),
                full_coefficient_error_upper_1e9=int(np.ceil(residual*1.e9)),
                conditional_old_mode_change_upper=leak)
    return dict(geometry=geometry_limits(),sizes=result)
