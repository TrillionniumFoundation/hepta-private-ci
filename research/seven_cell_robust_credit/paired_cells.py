"""Exact outer bounds for paired NDU with uncertain mass on a finite, known support."""
from fractions import Fraction as F
from math import isqrt

TAIL = F(1,20)
RISK = F(1,4)
RATE = RISK/TAIL
PRICE = F(1,100)


def require(cond, name):
    if not cond:
        raise ValueError(name)


def number(x):
    require(type(x) in (F,int), "exact rational required")
    return F(x)


def upper_sqrt(x):
    require(x>=0,"nonnegative radicand")
    d = 1<<80
    a = isqrt((x.numerator*d*d)//x.denominator)
    return F(a+int(a*a*x.denominator < x.numerator*d*d),d)


def log_ceiling(x):
    require(x>=1,"threshold")
    k = 0
    while True:
        term = total = F(1)
        for i in range(1,97):
            term *= F(k,i)
            total += term
        if total>=x:
            return k
        k += 1


def check_grid(grid):
    grid = tuple(number(v) for v in grid)
    require(len(grid)>=2 and grid[0]==-1 and grid[-1]==3 and
            all(a<b for a,b in zip(grid,grid[1:])), "grid")
    return grid


def coefficient(r,c,eta):
    return r-RATE*max(-r-eta,0)-PRICE*c-RISK*eta


def validate(atoms):
    """Each atom is a reward, call count (or conditional mean), lower and upper mass."""
    values = []
    seen = set()
    for row in atoms:
        r,c,l,h = map(number,row)
        require(-3<=r<=1 and 1<=c<=7 and 0<=l<=h<=1,"atom")
        require((r,c) not in seen,"aggregate repeated support first")
        seen.add((r,c))
        values.append((r,c,l,h))
    require(sum(v[2] for v in values)<=1<=sum(v[3] for v in values),"empty simplex")
    return values


def expectation(atoms,eta):
    """Two LPs on the intersection of a box and a unit simplex, with primal witnesses."""
    eta = number(eta)
    require(-1<=eta<=3,"threshold")
    atoms = validate(atoms)
    scores = [coefficient(r,c,eta) for r,c,l,h in atoms]
    order = sorted(range(len(atoms)),key=scores.__getitem__)
    def solve(indices):
        p = [row[2] for row in atoms]
        free = 1-sum(p)
        for i in indices:
            used = min(free,atoms[i][3]-p[i])
            p[i] += used
            free -= used
        require(free==0 and sum(p)==1,"normalization")
        return sum(x*y for x,y in zip(scores,p,strict=True)),tuple(p)
    return solve(order),solve(reversed(order))


def upper_secant(box,k):
    """Upper bound on mean plus the standard deviation term. No range penalty here."""
    n = len(box)
    require(n>=2 and type(k) is int and k>0,"sample")
    pairs = [(number(l),number(h)) for l,h in box]
    require(all(l<=h for l,h in pairs),"order")
    c2 = F(2*k,n*(n-1))
    total = sum(l for l,h in pairs)
    squares = sum(l*l for l,h in pairs)
    def endpoint():
        return total/n+upper_sqrt(c2*(squares-total**2/n))
    maximum = endpoint()
    for l,h in sorted(pairs,key=lambda pair:sum(pair),reverse=True):
        if h==l:
            continue
        m0 = total/n
        middle = (l+h)/2
        # Secant envelope minus n*mean^2 is a translated downward parabola.
        peak = squares-2*middle*total+n*middle**2
        require(peak>=0,"parabola")
        total += h-l
        squares += h*h-l*l
        maximum = max(maximum,endpoint())
        offset2 = peak/(n*(1+n*c2))
        left,right = m0-middle,total/n-middle
        if (left<=0 or left**2<=offset2) and right>=0 and offset2<=right**2:
            maximum = max(maximum,middle+upper_sqrt(peak*(c2+F(1,n))))
    return maximum

def upper_pairs(box,k):
    """Bound each extreme squared difference in a single pass over sorted intervals."""
    n = len(box)
    require(n>=2 and type(k) is int and k>0, "sample")
    pairs = [(number(l),number(h)) for l,h in box]
    require(all(l<=h for l,h in pairs),"order")
    count = 0
    right = second = spread = F(0)
    for l,h in sorted(pairs,key=lambda pair:sum(pair),reverse=True):
        # Earlier midpoints are higher. The farthest pair uses the earlier upper
        # endpoint and the current lower endpoint, even for nested intervals.
        spread += second - 2*l*right + count*l*l
        second += h*h
        right += h
        count += 1
    return right/n+upper_sqrt(2*k*spread/(n*n*(n-1)))


def upper_empirical(box,k):
    return min(upper_secant(box,k),upper_pairs(box,k))


def paired_cells(left,right,grid,family,delta=F(1,20)):
    grid = check_grid(grid)
    delta = number(delta)
    n = len(left)
    require(len(right)==n and n>=2 and type(family) is int and family>=len(grid)**2
            and 0<delta<1,"frozen family")
    k = log_ceiling(4*family/delta)
    def view(rows):
        return [[tuple(v for v,p in expectation(row,eta)) for eta in grid]
                for row in rows]
    a,b = view(left),view(right)
    support = [(coefficient(-3,7,t),coefficient(1,1,t)) for t in grid]
    matrix = []
    for i,(lo_a,hi_a) in enumerate(support):
        row = []
        for j,(lo_b,hi_b) in enumerate(support):
            lo,hi = lo_a-hi_b,hi_a-lo_b
            box = [(x[i][0]-y[j][1],x[i][1]-y[j][0]) for x,y in zip(a,b,strict=True)]
            require(all(lo<=u<=v<=hi for u,v in box),"range")
            penalty = F(7*k,3*(n-1))*(hi-lo)
            lower = max(lo,-upper_empirical([(-v,-u) for u,v in box],k)-penalty)
            upper = min(hi,upper_empirical(box,k)+penalty)
            require(lower<=upper,"empty coordinate")
            row.append((lower,upper))
        matrix.append(row)
    return matrix,k

def simple(matrix):
    """Entrywise monotonicity on a separable difference."""
    lo = min(max(cell[0] for cell in col) for col in zip(*matrix,strict=True))
    hi = max(min(cell[1] for cell in row) for row in matrix)
    return lo,hi


def close(matrix,grid=None):
    """Sharp extrema for the supplied difference constraints. Return both attaining potentials."""
    m = len(matrix)
    require(m and matrix[0] and all(len(row)==len(matrix[0]) for row in matrix),"shape")
    n = len(matrix[0])
    if grid is not None:
        grid = check_grid(grid)
        require(len(grid)==m==n,"slope grid")
    arcs = []
    def bound(a,b,lo,hi):
        lo,hi = number(lo),number(hi)
        require(lo<=hi,"cell order")
        arcs.extend([(b,a,hi),(a,b,-lo)])
    for i,row in enumerate(matrix):
        for j,(lo,hi) in enumerate(row):
            bound(i,m+j,lo,hi)
    size = m+n
    if grid is not None:
        origin = size
        size += 1
        for start in (0,m):
            for i,t in enumerate(grid):
                bound(start+i,origin,coefficient(-3,7,t),coefficient(1,1,t))
                if i:
                    step = t-grid[i-1]
                    bound(start+i,start+i-1,-RISK*step,(RATE-RISK)*step)
    d = [[None]*size for i in range(size)]
    for i in range(size):
        d[i][i] = F(0)
    for u,v,c in arcs:
        if d[u][v] is None or d[u][v]>c:
            d[u][v] = c
    for k in range(size):
        for i in range(size):
            if d[i][k] is None:
                continue
            for j in range(size):
                if d[k][j] is None:
                    continue
                candidate = d[i][k]+d[k][j]
                if d[i][j] is None or d[i][j]>candidate:
                    d[i][j] = candidate
        require(all(d[i][i]>=0 for i in range(size)),"inconsistent constraints")
    a,b = range(m),range(m,m+n)
    low,best_b = min((max(-d[i][j] for i in a),j) for j in b)
    high,best_a = max((min(d[j][i] for j in b),i) for i in a)
    def witness(target,expected):
        z = [-d[t][target] for t in range(size)]
        if grid is not None:
            z = [v-z[origin] for v in z]
        require(all(z[v]-z[u]<=c for u,v,c in arcs),"primal feasibility")
        require(max(z[:m])-max(z[m:m+n])==expected,"attainment")
        return tuple(z[:m]),tuple(z[m:m+n])
    require(low<=high,"empty family")
    return (low,high),(witness(best_b,low),witness(best_a,high))


def interval(left,right,grid,family,delta=F(1,20)):
    grid = check_grid(grid)
    cells,k = paired_cells(left,right,grid,family,delta)
    (lower,upper),witness = close(cells,grid)
    gap = RISK*(1-TAIL)*max(b-a for a,b in zip(grid,grid[1:]))
    return dict(lo=lower-gap,hi=upper+gap,log=k,grid_error=gap,
                family=family,n=len(left),delta=number(delta),witness=witness,
                limits=(lower,upper),entrywise=simple(cells))
