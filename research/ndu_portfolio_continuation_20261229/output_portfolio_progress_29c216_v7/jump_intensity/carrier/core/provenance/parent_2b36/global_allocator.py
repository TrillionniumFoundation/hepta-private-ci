"""Finite global bounds for the original four-output objective, including indefinite R."""
from fractions import Fraction as Q
from math import isqrt
import time

BITS = 96


def require(ok, code):
    if not ok:
        raise ValueError(code)


def scalar(x):
    require(type(x) is str and len(x) <= 80, 'INPUT_RATIONAL')
    v = Q(x)
    require(str(v) == x and max(abs(v.numerator).bit_length(), v.denominator.bit_length()) <= 64,
            'INPUT_RATIONAL')
    return v


def dot(a, b):
    return sum((x*y for x, y in zip(a, b)), Q(0))


def wire(x):
    if type(x) is Q:
        require(max(abs(x.numerator).bit_length(), x.denominator.bit_length()) <= 8192,
                'OUTPUT_RATIONAL_BITS')
        return str(x)
    if type(x) in (list, tuple):
        return [wire(v) for v in x]
    if type(x) is dict:
        return {k: wire(v) for k, v in x.items()}
    require(type(x) in (str, int, bool, type(None)), 'WIRE_TYPE')
    return x


def qualify(spec):
    require(type(spec) is dict and set(spec) == {'id','r','R','L','z0','beta','epsilon','max_splits'},
            'INPUT_SCHEMA')
    require(type(spec['id']) is str and 1 <= len(spec['id']) <= 64, 'INPUT_ID')
    require(type(spec['max_splits']) is int and 0 <= spec['max_splits'] <= 4096, 'SPLIT_CAP')
    require(all(type(spec[k]) is list for k in ('r','R','L','z0')) and
            all(type(row) is list for row in spec['R']+spec['L']), 'INPUT_SEQUENCE')
    r = tuple(map(scalar, spec['r']))
    R = tuple(tuple(map(scalar, row)) for row in spec['R'])
    L = tuple(tuple(map(scalar, row)) for row in spec['L'])
    z0 = tuple(map(scalar, spec['z0']))
    beta, epsilon = scalar(spec['beta']), scalar(spec['epsilon'])
    require(len(r) == len(R) == 4 and all(len(row) == 4 for row in R), 'FOUR_DIMENSIONS')
    require(1 <= len(L) == len(z0) <= 4 and all(len(row) == 4 for row in L), 'RISK_SHAPE')
    require(all(R[i][j] == R[j][i] for i in range(4) for j in range(4)), 'SYMMETRIC_R')
    require(all(abs(x) <= 4 for x in r + z0 + sum(R, ()) + sum(L, ())), 'COEFFICIENT_CAP')
    require(0 <= beta <= 4 and 0 < epsilon <= 1, 'OBJECTIVE_DOMAIN')
    kappa = max([Q(0)] + [sum(abs(R[i][j]) for j in range(4) if j != i)-R[i][i]
                          for i in range(4)])
    return r, R, L, z0, beta, epsilon, kappa


def solve(spec, emit, *, deadline_ns):
    """Emit all point/cell/coverage records; return only a complete global interval.

    A deadline is checked between complete refinements. External process limits
    cover any exception or interruption during a refinement; its prefix is not
    a successful result. No claim counts every Fraction operation or limb cost.
    """
    require(type(deadline_ns) is int and deadline_ns > time.monotonic_ns(), 'DEADLINE')
    r, R, L, z0, beta, epsilon, kappa = qualify(spec)
    points, points_by_a, cells, active = {}, {}, {}, {}
    records, splits, roots = 0, 0, 0
    best = None

    def output(record):
        nonlocal records
        emit(wire(record))
        records += 1

    def point(a):
        nonlocal best, roots
        a = tuple(a)
        require(len(a) == 4 and min(a) >= 0 and sum(a) == 1, 'FEASIBLE_POINT')
        if a in points_by_a:
            return points[points_by_a[a]]
        z = tuple(z0[i] + dot(L[i], a) for i in range(len(L)))
        rad = 1 + dot(z, z)
        scale = 1 << BITS
        k = isqrt((rad.numerator << (2*BITS)) // rad.denominator)
        low = Q(k, scale)
        high = low if low*low == rad else Q(k+1, scale)
        roots += 1
        Ra = tuple(dot(row, a) for row in R)
        base = dot(r, a) - dot(a, Ra)/2
        values = (base-beta*(high-1), base-beta*(low-1))
        u = tuple(sum((L[j][i]*z[j] for j in range(len(L))), Q(0)) for i in range(4))
        row = {'type':'point','id':len(points),'a':a,'z':z,'base':base,
               'base_gradient':tuple(r[i]-Ra[i] for i in range(4)), 'u':u,
               'root':{'bits':BITS,'radicand':rad,'lower':low,'upper':high},
               'value':values,'tau':(beta/high,beta/low)}
        output(row)
        points[row['id']] = row
        points_by_a[a] = row['id']
        if best is None or values[0] > points[best]['value'][0]:
            best = row['id']
        return row

    def cell(vertices, parent, branch, depth):
        center = tuple(sum((v[i] for v in vertices), Q(0))/len(vertices) for i in range(4))
        p = point(center)
        terms = []
        for v in vertices:
            d = tuple(v[i]-center[i] for i in range(4))
            ud = dot(p['u'], d)
            terms.append(dot(p['base_gradient'], d) - min(p['tau'][0]*ud,p['tau'][1]*ud)
                         + kappa*dot(d,d)/2)
        edges = [(sum((vertices[i][k]-vertices[j][k])**2 for k in range(4)), i, j)
                 for i in range(len(vertices)) for j in range(i+1,len(vertices))]
        length, i, j = max(edges, key=lambda e:(e[0],-e[1],-e[2]))
        row={'type':'cell','id':len(cells),'parent':parent,'branch':branch,'depth':depth,
             'vertices':vertices,'center_point':p['id'],'kappa':kappa,'upper_terms':terms,
             'upper':p['value'][1]+max(terms),'edge':[i,j],'diameter_squared':length}
        output(row)
        cells[row['id']] = row
        return row

    vertices=tuple(tuple(Q(int(i==j)) for i in range(4)) for j in range(4))
    output({'type':'input','spec':spec,'scope':'original F over Delta4','bits':BITS})
    for v in vertices:
        point(v)
    first=cell(vertices,None,None,0)
    active[first['id']]=first
    stop=None
    while True:
        lower=points[best]['value'][0]
        for identity in sorted(list(active)):
            c=active[identity]
            if c['upper'] <= lower:
                output({'type':'prune','cell':identity,'best_point':best,'lower':lower,'upper':c['upper']})
                del active[identity]
        upper=max([lower]+[c['upper'] for c in active.values()])
        if upper-lower <= epsilon:
            stop='COMPLETE_EPSILON';break
        if splits >= spec['max_splits']:
            stop='HOLD_SPLIT_CAP';break
        if time.monotonic_ns() >= deadline_ns:
            stop='HOLD_DEADLINE';break
        c=max(active.values(),key=lambda x:(x['upper'],-x['id']))
        require(c['diameter_squared'] > 0, 'ROOT_PRECISION_INSUFFICIENT')
        i,j=c['edge'];vs=c['vertices']
        midpoint=tuple((vs[i][k]+vs[j][k])/2 for k in range(4))
        planned=[len(cells),len(cells)+1]
        output({'type':'split_start','cell':c['id'],'edge':[i,j],'midpoint':midpoint,
                'children':planned,'best_point':best,'lower':lower,'global_upper':upper})
        one,two=list(vs),list(vs)
        one[i]=midpoint;two[j]=midpoint
        left=cell(tuple(one),c['id'],0,c['depth']+1)
        right=cell(tuple(two),c['id'],1,c['depth']+1)
        require([left['id'],right['id']]==planned,'CHILD_IDS')
        output({'type':'split_finish','cell':c['id'],'children':planned})
        del active[c['id']]
        active[left['id']],active[right['id']]=left,right
        splits+=1
    result={'type':'final','id':spec['id'],'status':stop,'selected_point':best,
            'allocation':points[best]['a'],'value':points[best]['value'],
            'lower':lower,'upper':upper,'gap':upper-lower,'epsilon':epsilon,
            'active_cells':sorted(active),'counts':{'points':len(points),'cells':len(cells),
                'splits':splits,'root_constructions':roots,'records_before_final':records},
            'scope':'global original-objective interval over Delta4; no neural-model claim'}
    output(result)
    return wire(result)
