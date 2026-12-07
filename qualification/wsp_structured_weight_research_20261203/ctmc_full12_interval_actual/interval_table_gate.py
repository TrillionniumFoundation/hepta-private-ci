"""Original cce6 raw/Q/T interval qualification; no Torch, NN, fit or policy DP.

This file is a review draft. It must only run with an approved frozen protocol.
Every scientific interval is an integer outward enclosure. Original inputs are
read-only. Stored F64 values are exact dyadics, not decimal approximations.
"""
import time
ENTRY_WALL = time.perf_counter()
import argparse
import gzip
import hashlib
import json
import math
from pathlib import Path
import resource
import struct
import sys
from fractions import Fraction

PHYS_P = 2048
MATRIX_P = 192
N = 33
GRID = 31
DRIVES = (-1, 0, 1)
TIMES = ((1, 4, '025'), (1, 2, '050'), (3, 4, '075'), (3, 2, '150'))
COUNTS = {
    'physical_exp_series': 0, 'uniformization_scalar_exp_series': 0,
    'exp_included_terms': 0, 'exp_tail_terms': 0, 'atan_series': 0,
    'atan_included_terms': 0, 'normal_cdf_series': 0,
    'normal_cdf_included_terms': 0, 'normal_cdf_tail_terms': 0,
    'ideal_generator_constructions': 0, 'generator_entries_checked': 0,
    'matrix_multiplications': 0, 'matrix_dot_product_terms': 0,
    'matrix_endpoint_integer_products': 0, 'uniformization_series': 0,
    'uniformization_included_matrix_terms': 0, 'base_squarings': 0,
    'semigroup_derived_multiplications': 0, 'tables_checked': 0,
    'table_entries_checked': 0, 'neural_forward': 0, 'backward': 0,
    'optimizer_updates': 0, 'policy_value_dp': 0, 'candidate_models': 0,
    'world_generation': 0, 'entropy_draws': 0,
}


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def ceil_div(a, b):
    need(type(a) is int and type(b) is int and b > 0, 'integer division domain')
    return -((-a) // b)


def raw_pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def pin(path):
    return {'path': str(path), **raw_pin(Path(path).read_bytes())}


def word(x):
    need(type(x) is float and math.isfinite(x), 'finite original F64 word required')
    return struct.pack('>d', x).hex()


def exact_scaled_f64(x, p):
    word(x)
    num, den = x.as_integer_ratio()
    scaled, rem = divmod(num * (1 << p), den)
    need(rem == 0, 'requested exact grid cannot hold F64')
    return scaled


def typed(x):
    if type(x) is float:
        return ['f64', word(x)]
    if isinstance(x, dict):
        return ['dict', [[k, typed(x[k])] for k in sorted(x)]]
    if isinstance(x, list):
        return ['list', [typed(v) for v in x]]
    return [type(x).__name__, x]


class I:
    """Closed integer interval divided by 2**p. All bounds are outward."""
    __slots__ = ('l', 'u', 'p')

    def __init__(self, l, u, p=PHYS_P):
        need(type(l) is int and type(u) is int and type(p) is int and l <= u, 'interval construction')
        self.l, self.u, self.p = l, u, p

    @classmethod
    def ratio(cls, num, den=1, p=PHYS_P):
        need(type(num) is int and type(den) is int and den > 0, 'ratio construction')
        s = 1 << p
        return cls((num*s)//den, ceil_div(num*s, den), p)

    @classmethod
    def f64(cls, x, p=PHYS_P):
        word(x)
        a, b = x.as_integer_ratio()
        return cls.ratio(a, b, p)

    def coerce(self, other):
        if type(other) is int:
            return I.ratio(other, p=self.p)
        need(isinstance(other, I) and other.p == self.p, 'common interval grid required')
        return other

    def __add__(self, other):
        other = self.coerce(other)
        return I(self.l + other.l, self.u + other.u, self.p)

    __radd__ = __add__

    def __neg__(self):
        return I(-self.u, -self.l, self.p)

    def __sub__(self, other):
        return self + (-self.coerce(other))

    def __rsub__(self, other):
        return self.coerce(other) - self

    def __mul__(self, other):
        other = self.coerce(other)
        v = (self.l*other.l, self.l*other.u, self.u*other.l, self.u*other.u)
        s = 1 << self.p
        return I(min(v)//s, ceil_div(max(v), s), self.p)

    __rmul__ = __mul__

    def __truediv__(self, other):
        other = self.coerce(other)
        need(other.l > 0 or other.u < 0, 'division interval contains zero')
        if other.u < 0:
            return (-self) / (-other)
        s = 1 << self.p
        pairs = ((self.l*s,other.l), (self.l*s,other.u), (self.u*s,other.l), (self.u*s,other.u))
        return I(min(a//b for a,b in pairs), max(ceil_div(a,b) for a,b in pairs), self.p)

    def square(self):
        s = 1 << self.p
        low = 0 if self.l <= 0 <= self.u else min(self.l*self.l, self.u*self.u)
        high = max(self.l*self.l, self.u*self.u)
        return I(low//s, ceil_div(high,s), self.p)

    def sqrt(self):
        need(self.l >= 0, 'sqrt negative lower bound')
        s = 1 << self.p
        low = math.isqrt(self.l*s)
        high = math.isqrt(self.u*s)
        if high*high != self.u*s:
            high += 1
        return I(low,high,self.p)

    def convert(self, p):
        if p >= self.p:
            return I(self.l << (p-self.p), self.u << (p-self.p), p)
        den = 1 << (self.p-p)
        return I(self.l//den, ceil_div(self.u,den), p)

    def probability_intersection(self):
        # The call site must separately establish that the real target is a probability.
        return I(max(0,self.l), min(1 << self.p,self.u), self.p)

    def record(self):
        return [str(self.l), str(self.u)]


def exp_interval(x, kind):
    need(x.p == PHYS_P and max(abs(x.l),abs(x.u)) <= 4*(1 << PHYS_P), 'fixed exp domain')
    need(kind in ('physical', 'uniformization'), 'exp counter domain')
    COUNTS[kind + '_exp_series' if kind == 'physical' else 'uniformization_scalar_exp_series'] += 1
    term = I.ratio(1)
    total = term
    for k in range(1,513):
        term = (term*x)/k
        total = total+term
    omitted = (term*x)/513
    radius = 2*max(abs(omitted.l),abs(omitted.u))
    result = I(total.l-radius, total.u+radius)
    need(result.l > 0, 'exp interval must prove positivity')
    COUNTS['exp_included_terms'] += 513
    COUNTS['exp_tail_terms'] += 1
    return result


def atan_inverse(integer):
    need(integer in (5,239), 'fixed Machin argument')
    x = I.ratio(1,integer)
    x2 = x.square()
    power, total = x, I.ratio(0)
    for k in range(1024):
        term = power/(2*k+1)
        total = total+term if k%2 == 0 else total-term
        power = power*x2
    remainder = power/2049
    radius = max(abs(remainder.l),abs(remainder.u))
    COUNTS['atan_series'] += 1
    COUNTS['atan_included_terms'] += 1024
    return I(total.l-radius,total.u+radius)


def normal_cdf_interval(z, inverse_sqrt_two_pi):
    need(z.p == PHYS_P and max(abs(z.l),abs(z.u)) <= 32*(1 << PHYS_P), 'fixed normal argument domain')
    square, power, total = z.square(), z, I.ratio(0)
    for k in range(2048):
        term = power/(2*k+1)
        total = total+term if k%2 == 0 else total-term
        power = (power*square)/(2*(k+1))
    omitted = power/4097
    radius = max(abs(omitted.l),abs(omitted.u))
    series = I(total.l-radius,total.u+radius)
    result = (I.ratio(1,2)+inverse_sqrt_two_pi*series).probability_intersection()
    COUNTS['normal_cdf_series'] += 1
    COUNTS['normal_cdf_included_terms'] += 2048
    COUNTS['normal_cdf_tail_terms'] += 1
    return result


def sigmoid(x):
    return I.ratio(1)/(1+exp_interval(-x,'physical'))


def tanh(x):
    e = exp_interval(2*x,'physical')
    return (e-1)/(e+1)


def physical_and_reset(raw):
    need(len(raw) == 8, 'eight raw parameters')
    xs = [I.f64(x) for x in raw]
    need(all(max(abs(x.l),abs(x.u)) <= 2*(1 << PHYS_P) for x in xs), 'raw parameter fixed domain')
    c = lambda x: I.f64(x)
    b = c(.8)+c(.4)*sigmoid(xs[0])
    physical = {
        'boundary':b, 'diffusion':c(.35)+c(.45)*sigmoid(xs[1]),
        'gain':c(.9)*tanh(xs[2]), 'drift_bias':c(.2)*tanh(xs[3]),
        'reset_plus':c(.6)*b*tanh(xs[4]), 'reset_minus':c(.6)*b*tanh(xs[5]),
        'recovery_rate':c(.25)+c(1.75)*sigmoid(xs[6]),
        'reset_sd':b*(c(.06)+c(.06)*sigmoid(xs[7])),
    }
    need(physical['boundary'].l > 0 and physical['reset_sd'].l > 0 and physical['recovery_rate'].l > 0, 'physical positive domains')
    for name,minimum,maximum in (('boundary',.8,1.2),('diffusion',.35,.8),('recovery_rate',.25,2.)):
        need(physical[name].l >= c(minimum).u and physical[name].u <= c(maximum).l, 'original physical interval envelope '+name)
    reset_cap=c(.6)*b
    need(all(max(abs(physical[name].l),abs(physical[name].u)) <= reset_cap.l for name in ('reset_minus','reset_plus')), 'original reset mean envelope')
    need(physical['reset_sd'].u <= (c(.12)*b).l, 'original reset sd envelope')
    pi = 16*atan_inverse(5)-4*atan_inverse(239)
    need(pi.l > 3*(1 << PHYS_P) and pi.u < 4*(1 << PHYS_P), 'Machin pi domain')
    inv = I.ratio(1)/(2*pi).sqrt()
    grid = [I.ratio(i-15,16) for i in range(31)]
    edges = [I.ratio(-1)]+[(grid[i]+grid[i+1])/2 for i in range(30)]+[I.ratio(1)]
    need(len(edges) == 32 and all(edges[i].u < edges[i+1].l for i in range(31)), 'complete strictly ordered Voronoi partition')
    sd = physical['reset_sd']/b
    weights, evidence = [], []
    for side in ('reset_minus','reset_plus'):
        mean = physical[side]/b
        zs = [(edge-mean)/sd for edge in edges]
        cdfs = [normal_cdf_interval(z,inv) for z in zs]
        denominator = cdfs[-1]-cdfs[0]
        need(denominator.l > 0, 'truncated Gaussian positive denominator')
        # Phi is increasing, so every true numerator and ratio is a probability.
        bins = [(cdfs[i+1]-cdfs[i]).probability_intersection() for i in range(31)]
        row = [(x/denominator).probability_intersection() for x in bins]
        weights.append(row)
        evidence.append({'side':side,'mean':mean.record(),'sd':sd.record(),
            'z': [x.record() for x in zs], 'cdf':[x.record() for x in cdfs],
            'denominator':denominator.record(),'weights':[x.record() for x in row],
            'ideal_sum_one_reason':'The exact common CDF edge differences telescope to the exact same denominator; the ideal real ratios sum to one. Endpoint interval sums are not asserted to equal one.',
            'ideal_weights_strictly_positive_reason':'Finite Gaussian endpoints and strictly increasing bins with positive sd give positive integrals.'})
    return physical,weights,{'pi':pi.record(),'inverse_sqrt_two_pi':inv.record(),'reset':evidence}


def ideal_generator(physical, reset, drive):
    need(drive in DRIVES, 'fixed drive')
    dx = (2*physical['boundary'])/32
    mu = physical['drift_bias']+drive*physical['gain']
    need(max(abs(mu.l),abs(mu.u)) <= I.f64(1.1).l, 'original drift physical envelope')
    diffusion = physical['diffusion'].square()/(2*dx.square())
    drift = mu/(2*dx)
    right,left = diffusion+drift,diffusion-drift
    need(right.l > 0 and left.l > 0, 'ideal generator strictly positive active rates')
    zero = I.ratio(0)
    q = [zero for _ in range(N*N)]
    for i in range(GRID):
        q[i*N+i] = -(right+left)
        q[i*N+(i+1 if i<GRID-1 else GRID+1)] = right
        q[i*N+(i-1 if i>0 else GRID)] = left
    gamma = physical['recovery_rate']
    for side in range(2):
        i = GRID+side
        for j in range(GRID):
            q[i*N+j] = gamma*reset[side][j]
        q[i*N+i] = -gamma
    COUNTS['ideal_generator_constructions'] += 1
    return q,{'dx':dx.record(),'drift':mu.record(),'right_rate':right.record(),'left_rate':left.record(),
        'ideal_Metzler':True,'ideal_row_sum_zero_algebraic':True,
        'refractory_waiting_law':'exponential, gamma; current 33-state distribution retains lower/upper mass',
        'multi_reset_positive_path_indices':[30,32,30,32,30],
        'multi_reset_reason':'Strictly positive right active rate and strictly positive Gaussian upper-to-last-active bin give a positive rate product for the four-jump path. Every t>0 has a positive uniformization term. This is not an empirical event-count estimate.',
        'first_passage_boundary_warning':'Full endpoint refractory occupancy is not cumulative first passage; recovered mass may return to active states.'}


def matrix_rows(flat):
    need(len(flat) == N*N, 'matrix shape')
    return [flat[i*N:(i+1)*N] for i in range(N)]


def matrix_record(matrix):
    return {'fractional_bits':MATRIX_P,'shape':[N,N],
        'lower_rows':matrix_rows([str(x) for x in matrix[0]]),
        'upper_rows':matrix_rows([str(x) for x in matrix[1]])}


def matrix_mul(a,b):
    al,au = a; bl,bu = b
    need(len(al)==len(au)==len(bl)==len(bu)==N*N, 'matrix multiplication shape')
    need(all(0<=x<=y for x,y in zip(al,au)) and all(0<=x<=y for x,y in zip(bl,bu)), 'nonnegative interval matrix multiplication domain')
    s = 1 << MATRIX_P
    cl,cu = [0]*(N*N),[0]*(N*N)
    for i in range(N):
        ii = i*N
        for j in range(N):
            low,high = 0,0
            for k in range(N):
                low += al[ii+k]*bl[k*N+j]
                high += au[ii+k]*bu[k*N+j]
            cl[ii+j] = low//s
            cu[ii+j] = -((-high)//s)
    COUNTS['matrix_multiplications'] += 1
    COUNTS['matrix_dot_product_terms'] += N*N*N
    COUNTS['matrix_endpoint_integer_products'] += 2*N*N*N
    return cl,cu


def matrix_add(a,b):
    return [x+y for x,y in zip(a[0],b[0])],[x+y for x,y in zip(a[1],b[1])]


def matrix_scale(a,coefficient):
    need(coefficient.p==MATRIX_P and coefficient.l>=0 and all(x>=0 for x in a[0]), 'positive matrix scale')
    s=1<<MATRIX_P
    return ([x*coefficient.l//s for x in a[0]], [ceil_div(x*coefficient.u,s) for x in a[1]])


def matrix_exp_tables(q_f64, alpha):
    s=1<<MATRIX_P
    b=[(I.f64(q,MATRIX_P)/512)+(1 if i//N==i%N else 0) for i,q in enumerate(q_f64)]
    need(all(x.l>=0 for x in b), 'outward uniformization lower matrix nonnegative')
    bm=([x.l for x in b],[x.u for x in b])
    identity=[s if i//N==i%N else 0 for i in range(N*N)]
    power=identity.copy(),identity.copy()
    total=identity.copy(),identity.copy()
    coefficient=I.ratio(1,p=MATRIX_P)
    xi=I.ratio(1,4,MATRIX_P)
    for k in range(1,33):
        power=matrix_mul(power,bm)
        coefficient=(coefficient*xi)/k
        total=matrix_add(total,matrix_scale(power,coefficient))
    truncated=matrix_scale(total,alpha.convert(MATRIX_P))
    tail=I.ratio(2,(1<<33)*math.factorial(33),MATRIX_P)
    current=truncated[0].copy(),[u+tail.u for u in truncated[1]]
    trace=[{'name':'exp_h_enclosure','h_numerator':1,'h_denominator':2048,
        'tail_row_infinity_upper':tail.record(),'matrix':matrix_record(current)}]
    COUNTS['uniformization_series']+=1
    COUNTS['uniformization_included_matrix_terms']+=33
    for step in range(1,10):
        current=matrix_mul(current,current)
        trace.append({'name':'squaring_'+str(step),'matrix':matrix_record(current)})
        COUNTS['base_squarings']+=1
    quarter=current
    half=matrix_mul(quarter,quarter)
    three_quarters=matrix_mul(quarter,half)
    three_halves=matrix_mul(three_quarters,three_quarters)
    COUNTS['semigroup_derived_multiplications']+=3
    for label,m in (('050',half),('075',three_quarters),('150',three_halves)):
        trace.append({'name':'semigroup_'+label,'matrix':matrix_record(m)})
    return {'025':quarter,'050':half,'075':three_quarters,'150':three_halves},trace


def fraction_record(num,den=1):
    f=Fraction(num,den)
    return {'numerator':str(f.numerator),'denominator':str(f.denominator),'approx':float(f)}


def finite_matrix(value):
    need(isinstance(value,list) and len(value)==N and all(isinstance(r,list) and len(r)==N for r in value),'original matrix 33x33 shape')
    flat=[x for row in value for x in row]
    for x in flat:word(x)
    return flat


def write_json(path,value):
    raw=(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    payload=gzip.compress(raw,mtime=0) if path.suffix=='.gz' else raw
    with path.open('xb') as f:f.write(payload)
    return {'path':str(path),**raw_pin(payload),'uncompressed_bytes':len(raw)}


def input_paths(protocol):
    return {k:Path(v['path']) for k,v in protocol['inputs'].items()}


def verify_inputs(protocol):
    need(protocol['review_status']=='APPROVED_FIXED_METHOD','scientific execution not approved')
    need(protocol['method_id']=='ctmc-original-full12-rational-interval-v1','fixed method id')
    need(protocol['science_source']==pin(Path(__file__)),'science source pin')
    need(protocol['fixed_counts']==expected_counts(),'fixed numerical counts not changed')
    need(protocol['numeric_constants']==numeric_constants(),'fixed precision or threshold not changed')
    paths=input_paths(protocol)
    for k,p in paths.items():
        need(pin(p)==protocol['inputs'][k],'input pin '+k)
    original=json.loads(paths['original_model'].read_bytes())
    current=json.loads(paths['current_model'].read_bytes())
    need(raw_pin(paths['original_model'].read_bytes())['sha256']=='84c4386d0c8725959da10862cdfaad73b654b80e908f3de8d2383530767a38ac','original complete model')
    need(raw_pin(paths['current_model'].read_bytes())['sha256']=='cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b','current complete model')
    need(typed(original['core'])==typed(current['core']),'original/current physical core bit identity')
    need(current['family']=='renewal' and current['fit']==11 and current['n_grid']==31 and current['core']['kind']=='full_distribution_ctmc','actual core family')
    started=json.loads(paths['original_started'].read_bytes())
    complete=json.loads(paths['original_complete'].read_bytes())
    need(started['versions']=={'python':'3.12.14','numpy':'2.3.5','torch':'2.15.0+cpu'},'historical declared versions')
    need(started['sources']==complete['source_sha256'],'original training source identity')
    need(complete['model']['sha256']==protocol['inputs']['original_model']['sha256'],'original completion model binding')
    need(started['published_source_commit']==complete['published_source_commit']=='36e9ddd099e09688593bccf2c32d1dfabc39ac99','original source commit')
    for name in ('joint_kernel.py','joint_model.py','joint_law.py','joint_protocol.json','joint_train.py','joint_campaign.py'):
        need(started['sources']['tools/hcsn/digital_joint_20261102/'+name]==protocol['inputs'][name]['sha256'],'historical constructor source '+name)
    need(started['protocol_sha256']==complete['protocol_sha256']==protocol['inputs']['joint_protocol.json']['sha256'],'original protocol binding')
    old_protocol=json.loads(paths['joint_protocol.json'].read_bytes())
    exported_durations=old_protocol['train_domain']['durations']+old_protocol['ood_domain']['durations']
    need({Fraction(*float(x).as_integer_ratio()) for x in exported_durations}=={Fraction(a,b) for a,b,_ in TIMES},'original export duration union')
    core=current['core']
    need(set(core['generators'])=={'-1','0','1'},'complete generator set')
    need(isinstance(core['tables'],list) and len(core['tables'])==12,'complete table count')
    tables={}
    for row in core['tables']:
        need(set(row)=={'dt','drive','matrix'} and type(row['drive']) is int and row['drive'] in DRIVES,'table schema')
        dt=Fraction(*row['dt'].as_integer_ratio()) if type(row['dt']) is float and math.isfinite(row['dt']) else None
        need(dt in [Fraction(a,b) for a,b,_ in TIMES],'fixed dt set')
        key=row['drive'],dt
        need(key not in tables,'no duplicate original table')
        tables[key]=finite_matrix(row['matrix'])
    need(set(tables)=={(d,Fraction(a,b)) for d in DRIVES for a,b,_ in TIMES},'all dt drive pairs')
    need(set(core['physical'])=={'boundary','diffusion','gain','drift_bias','reset_plus','reset_minus','recovery_rate','reset_sd'},'physical payload schema')
    for x in core['physical'].values():word(x)
    return current,paths,tables


def expected_counts():
    return {
        'physical_exp_series':8,'uniformization_scalar_exp_series':1,
        'exp_included_terms':9*513,'exp_tail_terms':9,
        'atan_series':2,'atan_included_terms':2048,
        'normal_cdf_series':64,'normal_cdf_included_terms':64*2048,
        'normal_cdf_tail_terms':64,'ideal_generator_constructions':3,
        'generator_entries_checked':3*N*N,'matrix_multiplications':132,
        'matrix_dot_product_terms':132*N*N*N,
        'matrix_endpoint_integer_products':264*N*N*N,
        'uniformization_series':3,'uniformization_included_matrix_terms':99,
        'base_squarings':27,'semigroup_derived_multiplications':9,
        'tables_checked':12,'table_entries_checked':12*N*N,
        'neural_forward':0,'backward':0,'optimizer_updates':0,'policy_value_dp':0,
        'candidate_models':0,'world_generation':0,'entropy_draws':0,
    }


def numeric_constants():
    return {'physical_fractional_bits':2048,'matrix_fractional_bits':192,'uniformization_rate':512,
        'base_horizon':[1,2048],'uniformization_max_index':32,'base_squarings':9,
        'raw_abs_max':2,'exp_abs_max':4,'exp_max_index':512,'atan_terms':1024,
        'normal_abs_max':32,'normal_terms':2048,'physical_width_exponent':-400,
        'physical_error_exponent':-45,'Q_width_exponent':-400,'Q_error_exponent':-38,
        'exp_width_exponent':-120,'table_mass_exponent':-36,'table_stored_Q_error_exponent':-36,
        'table_ideal_Q_error_exponent':-35}


def check_bound(value,maximum,name,gates):
    need(isinstance(value,Fraction) and isinstance(maximum,Fraction),'exact gate operands')
    passed=value<=maximum
    gates.append({'name':name,'pass':passed,'value':fraction_record(value.numerator,value.denominator),
        'maximum':fraction_record(maximum.numerator,maximum.denominator)})
    return passed


def run(protocol_path,out):
    protocol_raw=protocol_path.read_bytes()
    protocol=json.loads(protocol_raw)
    current,paths,tables=verify_inputs(protocol)
    need(not out.exists(),'scientific output already exists')
    out.mkdir()
    artifacts={}
    artifacts['input_bindings']=write_json(out/'INPUT_BINDINGS.json',{'inputs':protocol['inputs'],
        'science_source':pin(Path(__file__)),'protocol':{'path':str(protocol_path),**raw_pin(protocol_raw)},
        'historical_profile_declared_only':True,'historical_backend_binary_replay':False})
    core=current['core']
    physical,reset,physical_evidence=physical_and_reset(core['raw'])
    pscale=1<<PHYS_P
    physical_gates=[]
    physical_entries={}
    for name,x in physical.items():
        stored=exact_scaled_f64(core['physical'][name],PHYS_P)
        width=Fraction(x.u-x.l,pscale)
        error=Fraction(max(abs(stored-x.l),abs(stored-x.u)),pscale)
        check_bound(width,Fraction(1,1<<400),'physical_width_'+name,physical_gates)
        check_bound(error,Fraction(1,1<<45),'physical_error_'+name,physical_gates)
        physical_entries[name]={'interval':x.record(),'stored_word':word(core['physical'][name]),
            'width':fraction_record(width.numerator,width.denominator),
            'stored_error_upper':fraction_record(error.numerator,error.denominator)}
    artifacts['physical']=write_json(out/'PHYSICAL_REFERENCE.json',{'fractional_bits':PHYS_P,
        'raw_words':[word(x) for x in core['raw']],'physical':physical_entries,
        'source_binary64_literals':{repr(x):word(x) for x in (.8,.4,.35,.45,.9,.2,.6,.25,1.75,.06,.12,1.2,2.,1.1)},
        **physical_evidence,'gates':physical_gates,'all_gates_pass':all(g['pass'] for g in physical_gates)})
    # Domain and width gates protect both proof meaning and finite execution cost.
    need(all(g['pass'] for g in physical_gates),'physical interval/reference gate failure; prefix retained')
    alpha=exp_interval(I.ratio(-1,4),'uniformization')
    summaries=[]
    generator_summaries=[]
    for drive in DRIVES:
        qstar,structure=ideal_generator(physical,reset,drive)
        qstored=finite_matrix(core['generators'][str(drive)])
        qs=[exact_scaled_f64(x,PHYS_P) for x in qstored]
        need(all(v>=0 for k,v in enumerate(qs) if k//N!=k%N),'stored generator offdiagonal negative')
        need(all(qs[i*N+i]>=-512*pscale for i in range(N)),'stored generator diagonal uniformization bound')
        # Every F64/512 is exactly representable on the 2048-bit grid.
        need(all(v%512==0 for v in qs),'stored generator divided exact grid')
        bb=[v//512+(pscale if k//N==k%N else 0) for k,v in enumerate(qs)]
        need(all(v>=0 for v in bb),'stored uniformization matrix nonnegative')
        bnorm=max(sum(bb[i*N:(i+1)*N]) for i in range(N))
        need(bnorm<=2*pscale,'stored uniformization matrix row norm')
        row_width=[sum(qstar[i*N+j].u-qstar[i*N+j].l for j in range(N)) for i in range(N)]
        entry_error=[max(abs(qs[k]-x.l),abs(qs[k]-x.u)) for k,x in enumerate(qstar)]
        row_error=[sum(entry_error[i*N:(i+1)*N]) for i in range(N)]
        eps=Fraction(max(row_error),pscale)
        rowsum=[sum(qs[i*N:(i+1)*N]) for i in range(N)]
        eta=Fraction(max(0,max(qs[i*N+i]+sum(abs(qs[i*N+j]) for j in range(N) if j!=i) for i in range(N))),pscale)
        gg=[]
        check_bound(Fraction(max(row_width),pscale),Fraction(1,1<<400),'Qstar_row_width',gg)
        check_bound(eps,Fraction(1,1<<38),'Qstored_to_Qstar_row_error',gg)
        need(Fraction(3,2)*eta<1,'Duhamel denominator positive')
        COUNTS['generator_entries_checked']+=N*N
        gsummary={'drive':drive,'epsilon_Q_norm_inf_upper':fraction_record(eps.numerator,eps.denominator),
            'eta_log_norm_nonnegative':fraction_record(eta.numerator,eta.denominator),
            'exact_stored_row_sum_max_abs':fraction_record(max(map(abs,rowsum)),pscale),
            'gates':gg,'all_gates_pass':all(x['pass'] for x in gg)}
        generator_summaries.append(gsummary)
        artifacts['generator_'+str(drive)]=write_json(out/('GENERATOR_'+str(drive)+'.json.gz'),{
            **gsummary,'fractional_bits':PHYS_P,'structure':structure,
            'Qstored_words':matrix_rows([word(x) for x in qstored]),
            'Qstar_lower_rows':matrix_rows([str(x.l) for x in qstar]),
            'Qstar_upper_rows':matrix_rows([str(x.u) for x in qstar]),
            'entry_error_upper_scaled_rows':matrix_rows(list(map(str,entry_error))),
            'row_width_scaled':list(map(str,row_width)),'row_error_scaled':list(map(str,row_error)),
            'exact_Qstored_row_sum_scaled':list(map(str,rowsum))})
        need(gsummary['all_gates_pass'],'generator interval/reference gate failure; prefix retained')
        references,trace=matrix_exp_tables(qstored,alpha)
        artifacts['trace_'+str(drive)]=write_json(out/('EXPONENTIAL_TRACE_'+str(drive)+'.json.gz'),{
            'drive':drive,'matrix_fractional_bits':MATRIX_P,'alpha_physical_grid':alpha.record(),
            'physical_fractional_bits':PHYS_P,'finite_series_max_index':32,'trace':trace})
        for tn,td,label in TIMES:
            t=Fraction(tn,td)
            stored=tables[drive,t]
            ts=[exact_scaled_f64(x,PHYS_P) for x in stored]
            low,high=references[label]
            shift=PHYS_P-MATRIX_P
            lower=[x<<shift for x in low]
            upper=[x<<shift for x in high]
            need(all(0<=l<=u for l,u in zip(lower,upper)),'nonnegative valid exponential interval')
            widths=[sum(upper[i*N+j]-lower[i*N+j] for j in range(N)) for i in range(N)]
            errors=[max(abs(ts[k]-lower[k]),abs(ts[k]-upper[k])) for k in range(N*N)]
            errorrows=[sum(errors[i*N:(i+1)*N]) for i in range(N)]
            table_error=Fraction(max(errorrows),pscale)
            mass=[sum(ts[i*N:(i+1)*N])-pscale for i in range(N)]
            perturbation=t*eps/(1-t*eta)
            gates=[]
            check_bound(Fraction(max(widths),pscale),Fraction(1,1<<120),'exp_reference_row_width',gates)
            gates.append({'name':'stored_entries_nonnegative','pass':all(v>=0 for v in ts),
                'negative_count':sum(v<0 for v in ts),'minimum':fraction_record(min(ts),pscale)})
            check_bound(Fraction(max(map(abs,mass)),pscale),Fraction(1,1<<36),'stored_table_row_mass_defect',gates)
            check_bound(table_error,Fraction(1,1<<36),'stored_table_to_exp_stored_Q',gates)
            check_bound(table_error+perturbation,Fraction(1,1<<35),'stored_table_to_exp_raw_ideal_Q',gates)
            COUNTS['tables_checked']+=1
            COUNTS['table_entries_checked']+=N*N
            summary={'drive':drive,'duration':{'numerator':tn,'denominator':td},
                'gates':gates,'all_gates_pass':all(g['pass'] for g in gates),
                'Duhamel_generator_perturbation_bound':fraction_record(perturbation.numerator,perturbation.denominator)}
            summaries.append(summary)
            artifacts['table_'+str(drive)+'_'+label]=write_json(out/('TABLE_'+str(drive)+'_'+label+'.json.gz'),{
                **summary,'stored_words':matrix_rows([word(x) for x in stored]),
                'reference':matrix_record(references[label]),'comparison_fractional_bits':PHYS_P,
                'entry_error_upper_scaled_rows':matrix_rows(list(map(str,errors))),
                'row_error_upper_scaled':list(map(str,errorrows)),'exact_row_mass_defect_scaled':list(map(str,mass)),
                'row_reference_width_scaled':list(map(str,widths))})
    need(COUNTS==expected_counts(),'complete scientific operation counts')
    for k,path in paths.items():need(pin(path)==protocol['inputs'][k],'input changed '+k)
    need(protocol_raw==protocol_path.read_bytes(),'frozen protocol changed')
    need(pin(Path(__file__))==protocol['science_source'],'scientific source changed')
    all_pass=all(g['pass'] for g in physical_gates) and all(g['all_gates_pass'] for g in generator_summaries) and all(t['all_gates_pass'] for t in summaries)
    result={'schema':'ctmc-original-full12-interval-result-v1',
        'status':'COMPLETE_ALL12_WITHIN_FIXED_INTERVAL_GATES' if all_pass else 'COMPLETE_WITH_FAILED_FIXED_GATES',
        'all_gates_pass':all_pass,'source':pin(Path(__file__)),'protocol':{'path':str(protocol_path),**raw_pin(protocol_raw)},
        'input_bindings':protocol['inputs'],'work':dict(COUNTS),'physical_gates':physical_gates,
        'generators':generator_summaries,'tables':summaries,'artifacts':artifacts,
        'scope':{'original_f64_model_and_tables_unchanged':True,'actual_historical_backend_replayed':False,
            'reference':'Ideal finite CTMC real functions at original binary64 raw and source constants; rigorous integer intervals',
            'stored_Q_exactly_stochastic_claim':False,'stored_T_exactly_stochastic_claim':False,
            'continuum_Brownian_first_passage_accuracy_claim':False,'policy_gain_or_action_invariance_claim':False,
            'arbitrary_age_dependent_refractory_claim':False,'market_state_sufficiency_claim':False}}
    result_pin=write_json(out/'RESULT.json',result)
    usage=resource.getrusage(resource.RUSAGE_SELF)
    write_json(out/'COMPLETE_COST.json',{'status':'COMPLETE','result':result_pin,
        'source':pin(Path(__file__)),'protocol':{'path':str(protocol_path),**raw_pin(protocol_raw)},
        'work':dict(COUNTS),'self_CPU_seconds':usage.ru_utime+usage.ru_stime,
        'wall_from_entry_seconds':time.perf_counter()-ENTRY_WALL,
        'scope':'Self snapshot after complete scientific output and checks; final cost serialization and exit excluded. External owner must charge full waited process plus own overhead.'})
    print(json.dumps({'status':result['status'],'all_gates_pass':all_pass,'result':result_pin,'work':COUNTS},sort_keys=True))


def main():
    if sys.flags.optimize != 0:
        raise RuntimeError('optimization flags disable source guards; refuse')
    parser=argparse.ArgumentParser()
    parser.add_argument('--protocol',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    try:
        run(args.protocol,args.out)
    except BaseException as exc:
        # A failure cannot be promoted to COMPLETE, even if some tables passed.
        print(json.dumps({'status':'FAILED_PARTIAL_NOT_COMPLETE','error_type':type(exc).__name__,
            'error':str(exc),'work_prefix':COUNTS,'wall_from_entry_seconds':time.perf_counter()-ENTRY_WALL},sort_keys=True),file=sys.stderr)
        raise


if __name__=='__main__':
    main()
