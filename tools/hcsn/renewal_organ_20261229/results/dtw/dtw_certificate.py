"""Certificate for the fixed-window context kernel and integer masked choice.

Query and key each consist of (left_frames, right_frames). Inputs are the
20-component frames *after* averaging and normalization; the key frames
are signed integer codes with scale 32767. No input contains true labels.
"""
from fractions import Fraction as F
from functools import lru_cache
from numbers import Integral
from math import isfinite

D = 32767
S = 1 << 32
U = 1 << 149              # every finite binary32 is an integer multiple
MAX32 = ((1<<24)-1)<<253
OMIT = 1 << 58


def need(v,why):
    if not v:
        raise ValueError(why)


def _even(a,b):
    x,r = divmod(a,b)
    return x+int(2*r>b or (2*r==b and x&1))


def _rn(a,b=1,mode=0):
    """Correct binary32 rounding of (a/b)*2^-149 returned in units 2^-149.
    mode -1,0,+1 means downward, nearest/even, upward. No host FP operations."""
    if a<0:
        return -_rn(-a,b,-mode)
    if a==0:
        return 0
    e = a.bit_length()-b.bit_length()
    shift = max(0,e-23-int(e>=0 and a<(b<<e)))
    step = b << shift
    tick = _even(a,step) if not mode else a//step if mode<0 else -((-a)//step)
    value = tick << shift
    need(value<=MAX32,'nonfinite operation')
    return value


def _f(x):
    v = float(x)
    need(isfinite(v) and abs(v)<=1.0001,'normalized frame expected')
    a,b = v.as_integer_ratio()
    value = _rn(a*U,b)
    need(abs(value)*10000<=10001*U,"normalized float32 frame expected")
    return value


def _const(a,b):
    return _rn(a*U,b)


GAP = _const(14,100)
EMPTY = _const(7,10)
INF = 100000000*U


def encode(frame):
    """Reference crop quantizer; the frame is already normalized binary32."""
    need(len(frame)==20,'frame length')
    out = []
    for x in map(_f,frame):
        q = _even(max(-U,min(U,x))*D,U)
        need(2*abs(D*x-U*q)<=U,'clipped input violates residual contract')
        out.append(q)
    return tuple(out)


@lru_cache(maxsize=65535)
def _decode(q):
    need(-D<=q<=D,'not a signed 32767-scale code')
    # Smallest and largest binary32 in the quantizer's inverse bin.
    # A tie rounds to the even code. The +/-1 adjustment excludes an
    # exact endpoint for an odd code without discarding an interior float.
    a = _rn((2*q-1)*U+(q&1),2*D,1)
    b = _rn((2*q+1)*U-(q&1),2*D,-1)
    z = _rn(q*U,D)
    need(a<=z<=b,'decoder not in its bin')
    return a,z,b


def _frame(row,coded):
    need(len(row)==20,'frame dimension')
    if coded:
        need(all(isinstance(z,Integral) and type(z) is not bool for z in row),'integer frame')
        return tuple(_decode(int(z)) for z in row)
    return tuple(map(_f,row))


def _cost(a,b,side=None):
    """side=0,1,2: smallest, decoded, largest local cost, respectively."""
    lanes = [0]*4
    for i,x in enumerate(a):
        if x==0:
            continue
        y = b[i] if side is None else b[i][2-side if x>0 else side]
        lanes[i%4] = _rn(lanes[i%4]+_rn(x*y,U))
    dot = _rn(_rn(lanes[0]+lanes[1])+_rn(lanes[2]+lanes[3]))
    return max(0,_rn(U-dot))


def _path(x,y,side=None,trace=False):
    n,m=len(x),len(y)
    if not n or not m:
        return _rn(EMPTY*(n+m)),()
    row = [0]+[INF]*m
    back = {}
    for i,a in enumerate(x,1):
        diag = row[0]
        row[0] = INF
        for j,b in enumerate(y,1):
            old = row[j]
            choices = diag,_rn(old+GAP),_rn(row[j-1]+GAP)
            z = min(choices)
            row[j] = _rn(z+_cost(a,b,side))
            if trace:
                back[i,j] = choices.index(z)
            diag = old
    path = []
    if trace:
        i,j = n,m
        while i or j:
            path.append((i-1,j-1))
            way = back[i,j]
            i -= (way!=2)
            j -= (way!=1)
    return row[-1],tuple(reversed(path))


def _context(query,key,coded):
    need(len(query)==len(key)==2,'left and right')
    x = [tuple(_frame(a,False) for a in part) for part in query]
    y = [tuple(_frame(a,coded) for a in part) for part in key]
    size = sum(map(len,x+y))
    need(sum(map(len,x))<=4096 and sum(map(len,y))<=4096,'window length')
    vals = []
    for j in ((0,1,2) if coded else (None,)):
        costs = [_path(a,b,j)[0] for a,b in zip(x,y)]
        vals.append(_rn(2*_rn(costs[0]+costs[1]),size) if size else 2*U)
    return tuple(vals)


def _mix(r,v,t):
    return _rn(_rn(_rn(r,2)+_rn(v,4))+_rn(t,4))


def _ticks(v):
    need(0<=v<4096*U,'Q32 input')
    return _even(v*S,U)


def context_box(query,codes):
    """One mode. Return lower, decoded, upper costs in Q32 integer ticks."""
    return tuple(map(_ticks,_context(query,codes,True)))


def mixed_box(queries,codes):
    """Three modes in exact evaluation order raw, renewal, theta."""
    need(len(queries)==len(codes)==3,'three views')
    vals = [_context(q,c,True) for q,c in zip(queries,codes)]
    return tuple(_ticks(_mix(*triplet)) for triplet in zip(*vals))


def reference_cost(query,original):
    return _ticks(_context(query,original,False)[0])


def reference_mixed(queries,originals):
    need(len(queries)==len(originals)==3,'three views')
    return _ticks(_mix(*(_context(q,c,False)[0] for q,c in zip(queries,originals))))


def _gamma(k):
    return F(k,(1<<24)-k)


def _parameters(unit_verified):
    # Conservative arithmetic bounds using either verified norm<=1 in
    # both source and query up to 2^-19 normalization drift, or just
    # the componentwise bound 1.0001.
    eps = F(1,2*D)+F(1,1<<25)
    l1 = F(448,100) if unit_verified else F(20002,1000)
    z = 1+F(1,1<<19)
    xy = z*(z+l1*eps) if unit_verified else F(21)
    u,v = F(1,1<<24),F(1,1<<150)
    dot_error = _gamma(7)*xy + 43*(1+_gamma(7))*v
    upper = (1+u)*(1+xy+dot_error)+v
    local = l1*eps+2*(dot_error+u*(1+xy+dot_error)+v)
    return local,upper


@lru_cache(maxsize=8192)
def _envelope(a,b,c,d,unit_verified):
    need(type(unit_verified) is bool and all(type(v) is int and v>=0 for v in (a,b,c,d))
         and a+c<=4096 and b+d<=4096,'invalid context geometry')
    size = a+b+c+d
    if not size or not (a*b or c*d):
        return F(0),F(0),F(0)
    local,cost = _parameters(unit_verified)
    high = F(0)
    cells = longest = 0
    for i,j in ((a,b),(c,d)):
        if i*j:
            cells += i+j-1
            longest = max(longest,2*(i+j)-3)
            high += (i+j-1)*cost+(i+j-2)*F(GAP,U)
        else:
            high += F(_rn(EMPTY*(i+j)),U)
    return 2*local*cells/size,2*high/size,_gamma(longest+5)


def coarse_box(decoded_ticks,lengths,*,unit_verified=False):
    """O(1) envelope using Q32 output, no DTW recomputation.
    lengths = (query left, key left, query right, key right) in frames.
    Geometry must be shared across all modes. unit_verified=True requires
    both original L2 norms <=1+2^-19 (see the unit-operation proof).
    False uses |coordinate| <= 1.0001. Only the source key is recoded."""
    need(isinstance(decoded_ticks,Integral) and type(decoded_ticks) is not bool and
         0<=decoded_ticks<4096*S and type(unit_verified) is bool,'Q32 input')
    q = int(decoded_ticks)
    B,high,g = _envelope(*lengths,unit_verified)
    if not g:
        return q,q,q
    tiny = F(1,1<<120)
    lower = max(F(0),(F(2*q-1,2*S)-tiny)/(1+g))
    upper = min(high,(F(2*q+1,2*S)+tiny)/(1-g))
    need(lower<=upper,'impossible nominal score under requested bound')
    a = max(F(0),(1-g)*(lower-B)-tiny)
    b = (1+g)*min(high,upper+B)+tiny
    lo = _even(a.numerator*S,a.denominator)
    hi = _even(b.numerator*S,b.denominator)
    need(lo<=q<=hi,'nominal not enclosed')
    return lo,q,hi


def coarse_radius(lengths,*,unit_verified=False):
    B,high,g = _envelope(*lengths,unit_verified)
    return ((B+2*g*high+F(2,1<<120))*S//1)+1 if g else 0


def global_radius(max_combined_frames=4096,*,unit_verified=False):
    """Worst-case score change in Q32 ticks if left+right combined size
    never exceeds max_combined_frames (all three modes of one comparison)."""
    need(type(unit_verified) is bool and type(max_combined_frames) is int and 1<=max_combined_frames<=8192,
         'invalid total length bound')
    local,cost = _parameters(unit_verified)
    g = _gamma(2*max_combined_frames+2)
    return (S*(2*local+4*g*(cost+F(GAP,U))+F(2,1<<120))//1)+1


@lru_cache(maxsize=16384)
def fast_parameters(max_combined_frames=4096,*,unit_verified=False):
    """ceil-intercept, ceil-slope numerator, right shift, absolute cap.
    For nonnegative Q32 tick q use min(cap,intercept+((slope*q)>>shift)).
    The product and sum fit signed int64 for 0<=q<4096*2**32."""
    cap = global_radius(max_combined_frames,unit_verified=unit_verified)
    local,_ = _parameters(unit_verified)
    g = _gamma(2*max_combined_frames+2)
    intercept = (1+F(2*S,1<<120))/(1-g)+(1+g)*2*local*S
    slope = (2*g)/(1-g)
    b = -((-intercept)//1)
    k = -((-(slope*(1<<24)))//1)
    need(b+k*4096*S < (1<<63),'unsafe fast coefficient')
    return b,k,24,cap


@lru_cache(maxsize=16384)
def _geo_coeff(a,b,c,d,unit_verified):
    bound,high,g = _envelope(a,b,c,d,unit_verified)
    if not g:
        return 0,0,24,0
    cap = coarse_radius((a,b,c,d),unit_verified=unit_verified)
    intercept = (1+F(2*S,1<<120))/(1-g)+(1+g)*bound*S
    slope = (2*g)/(1-g)
    z = -((-intercept)//1)
    k = -((-(slope*(1<<24)))//1)
    need(z+k*4096*S < (1<<63),'unsafe coefficient')
    return z,k,24,cap


def geometry_parameters(lengths,*,unit_verified=False):
    """Same return convention as fast_parameters, using both context sides."""
    return _geo_coeff(*lengths,unit_verified)


def fast_box(decoded_ticks,max_combined_frames=4096,*,unit_verified=False):
    need(isinstance(decoded_ticks,Integral) and type(decoded_ticks) is not bool and
         0<=decoded_ticks<4096*S,'Q32 score')
    q = int(decoded_ticks)
    b,k,r,cap = fast_parameters(max_combined_frames,unit_verified=unit_verified)
    delta = min(cap,b+((k*q)>>r))
    return max(0,q-delta),q,q+delta


def _options(records):
    # Pass only certainly legal, unmasked, non-omitted options.
    seen = set()
    for i,j,edge,bias,bounds in records:
        vals = (i,j,edge,bias,*bounds)
        need(len(bounds)==3 and all(isinstance(x,Integral) and type(x) is not bool
             and x>=0 for x in vals),'integer costs and indices required')
        i,j,edge,bias,lo,v,hi = map(int,vals)
        need(lo<=v<=hi<4096*S and edge+bias+hi<OMIT,'omit or domain boundary')
        need((i,j) not in seen,'duplicate priority address')
        seen.add((i,j))
        yield (i,j),(edge+bias+lo,edge+bias+v,edge+bias+hi)


def stable_choice(records,classes=None):
    """One fixed query, list of (entity_position, column_position, fixed_edge,
    fixed_bias, (lo,nominal,hi)). Only prevalidated legal candidates allowed.
    Optional classes[(row,col)] can identify identical semantic actions."""
    rows = dict(_options(records))
    need(rows,'no legal decisions')
    def label(idx):
        return idx if classes is None else classes[idx]
    winner = min(rows,key=lambda key:(rows[key][1],key))
    target = label(winner)
    strongest = min((cost[2],k) for k,cost in rows.items() if label(k)==target)
    others = [(cost[0],k) for k,cost in rows.items() if label(k)!=target]
    rival = min(others) if others else None
    penalties = [(k,max(0,strongest[0]-x+int(k<strongest[1]))) for x,k in others]
    return dict(nominal=winner,certified=rival is None or strongest<rival,
                target_upper=strongest,other_lower=rival,
                independent_patches=sorted((k,z) for k,z in penalties if z))


def run_example():
    x = lambda a,b:(a,b)+(0,)*18
    q = ((x(.95,0),),())
    keys = [((x(.500002,0),),()),((x(.500024,0),),())]
    codes = [((encode(k[0][0]),),()) for k in keys]
    old = [reference_cost(q,k) for k in keys]
    z = [context_box(q,k) for k in codes]
    records = [(0,j,0,0,b) for j,b in enumerate(z)]
    need(old[1]<old[0] and z[0]==z[1] and not stable_choice(records)['certified'],
         'collapsed tie')
    return dict(old=old,boxes=z,choice=stable_choice(records))
