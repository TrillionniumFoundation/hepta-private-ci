"""Exact offline differential checks of the native HIA v9 compile, aggregate and round calls."""
from argparse import ArgumentParser
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from struct import pack,unpack
from tempfile import TemporaryDirectory

from native import FROZEN_Q48_SHA256, HERE, Native, require, state, SIZE, MASS, LIMIT, LENGTHS

COMMIT = 'fafda0b3fd1d593c5483574316be414ce3ef801f'
ROOT = 'positive_weight_q48_20261229/'
PIN = {
    'analytic': ('analytic_target_20261229/RESULTS.portable_v2.json',
                 '51dbefeffef009b093179292f4b20966025ca8ff23e9ccc821912552d5514e1b'),
    'result': (ROOT+'RESULTS.local.v1.json',
               '9ed993e01027ca387e78879a8f4254f1aad82f1fb05fa0cafad2f50dfc9837c3'),
    'protocol': (ROOT+'PROTOCOL.json',
                 'f9fe4d78ccea422ec022613dc583aad96e3cc7335be2311474d7d50f4bfcb415')}
UNIT = 1 << 78
BOUND = MASS*LIMIT


def inputs(folder):
    records = {}
    for key,(path,digest) in PIN.items():
        raw = (folder/path).read_bytes()
        require(sha256(raw).hexdigest()==digest,'input identity '+key)
        records[key] = json.loads(raw)
    return records


def words(values,fmt='Q'):
    return pack('<'+str(len(values))+fmt,*values)


def reference(w):
    """Independent host oracle using rational arithmetic, not native limbs."""
    exact = [Fraction.from_float(v) for v in w]
    total = sum(exact)
    shares = [v*MASS/total for v in exact]
    q = [int(v) for v in shares]
    deficit = MASS-sum(q)
    order = sorted(range(SIZE),key=lambda i:(q[i]-shares[i],i))
    for i in order[:deficit]:
        q[i] += 1
    distance = sum(abs(Fraction(v,MASS)-f) for v,f in zip(q,exact,strict=True))
    aligned = total*UNIT
    require(aligned.denominator==1 and (distance*UNIT).denominator==1,'alignment')
    remainders = [(f*UNIT*MASS)%aligned for f in exact]
    return q,aligned,deficit,distance,remainders


def compiled(machine,w,expected=None):
    wire = words(w,'d')
    # Pass the *native* prefix through to subsequent aggregate calls.
    out = machine.checked('q48_compile',wire)
    values = list(unpack('<457Q',out))
    q,total,deficit,distance,rem = reference(w)
    require(values[:SIZE]==q and min(q)>0 and sum(q)==MASS,'weight mismatch')
    require(distance<=Fraction(1,10**12) and distance<=Fraction(SIZE,MASS)+abs(total/UNIT-1),'L1')
    require(values[-4]+LIMIT*values[-3]==total and values[-2]==deficit
            and values[-1]==distance*UNIT,'compiler summary')
    for i,v in enumerate(rem):
        require(values[SIZE+i]+LIMIT*values[2*SIZE+i]==v,'remainder mismatch')
    if expected is not None:
        require(q==expected['integer_weights'] and expected['all_checks_passed'] is True
                and Fraction(expected['metadata']['exact_l1_distance'])==distance
                and Fraction(expected['metadata']['input_exact_mass'])==total/UNIT,'upstream result')
    prefix = out[:1208]
    if expected is not None:
        require(sha256(prefix).hexdigest()==FROZEN_Q48_SHA256,'frozen Q48 identity')
    return prefix,dict(weights=len(q),sum=sum(q),minimum=min(q),maximum=max(q),deficit=deficit,
        input_mass=str(total/UNIT),distance=str(distance),distance_in_units=int(distance*UNIT),
        remainders_verified=len(rem),weights_le_sha256=sha256(prefix).hexdigest())


def vectors(seed):
    yield [0]*SIZE
    yield [LIMIT]*SIZE
    yield [-LIMIT]*SIZE
    yield [LIMIT if i%2 else -LIMIT for i in range(SIZE)]
    for i in range(SIZE):
        yield [LIMIT if j==i else 0 for j in range(SIZE)]
    rng = Random(seed)
    for _ in range(16):
        yield [rng.randrange(-LIMIT,LIMIT+1) for _ in range(SIZE)]


def rounding():
    for sign in (-1,1):
        for v in (MASS//2-1,MASS//2,MASS//2+1,3*MASS//2-1,3*MASS//2,3*MASS//2+1):
            yield sign*v


class Tests:
    def __init__(self,engine):
        self.h = engine
        self.cases = Counter()
        self.errors = {}
        self.io = sha256()
        self.max_raw = self.max_result = 0

    def reject(self,label,fn,packet,expected,outsize=None):
        status,result = self.h.invoke(fn,packet,outsize)
        require(status==expected and result is None and label not in self.errors,'wrong rejection '+label)
        self.errors[label] = status

    def check_round(self,group,a):
        y = round(Fraction(a,MASS))
        require(self.h.rounded(a)==(a,y) and abs(y)<=LIMIT,'round '+group)
        self.cases[group] += 1
        self.io.update(a.to_bytes(16,'little',signed=True)+state(y))

    def check_sum(self,group,w,x,original=False):
        q = unpack('<151Q',w)
        pairs = list(zip(q,x,strict=True))
        a = sum(t*s for t,s in pairs)
        y = round(Fraction(a,MASS))
        if original:
            independent = sum(Fraction(t,MASS)*s for t,s in pairs)
            require(y==round(independent) and independent*MASS==a,'original fraction')
        require(self.h.aggregate(w,x)==(a,y) and abs(a)<=BOUND and abs(y)<=LIMIT,'aggregate '+group)
        self.io.update(w+b''.join(state(v) for v in x)+a.to_bytes(16,'little',signed=True)+state(y))
        self.cases[group] += 1
        self.max_raw = max(self.max_raw,abs(a))
        self.max_result = max(self.max_result,abs(y))

    def original(self,records):
        w = records['analytic']['weights']['final_positive']
        expected = records['result']
        meta = records['protocol']
        prefix,detail = compiled(self.h,w,expected)
        self.cases['original_compiler'] += 1
        for x in vectors(meta['random_seed']):
            self.check_sum('original_aggregate',prefix,x,True)
        for v in rounding():
            self.check_round('original_rounding',v)
        self.reject('source_short','q48_compile',words(w[:-1],'d'),1)
        for name,bad in [('zero',0.),('nan',float('nan')),('negative',-1.)]:
            self.reject('source_'+name,'q48_compile',words([bad]+w[1:],'d'),6)
        zeros = bytes(151*24)
        self.reject('over_state','q48_aggregate',prefix+words([0,1,1])+zeros[24:],3)
        q = list(unpack('<151Q',prefix))
        q[0]+=1
        self.reject('over_mass','q48_aggregate',words(q)+zeros,2)
        for k,v in [('aggregate_cases','original_aggregate'),('signed_rounding_cases','original_rounding')]:
            require(self.cases[v]==meta['gates'][k],k)
        require(len(self.errors)==meta['gates']['invalid_input_cases']==6,'original invalid count')
        require(self.max_raw==BOUND and self.max_result==LIMIT,'endpoint')
        self.cases['original_invalid'] = len(self.errors)
        return detail

    def extra(self):
        h = self.h
        # All remainders equal. Lower indices must get the extra units.
        equal,detail = compiled(h,[1/SIZE]*SIZE)
        k = MASS%SIZE
        require(k and unpack('<151Q',equal)==tuple(MASS//SIZE+int(i<k) for i in range(SIZE)),'tie order')
        small = 2.**-26
        # Most concentrated admitted synthetic weight bank, large high limb.
        w = [1-150*small]+[small]*150
        peak,details = compiled(h,w)
        require(details['deficit']==0 and details['distance_in_units']==0,'exact binary weights')
        self.cases['extra_compiler'] += 2
        # Move a near-one F64 in steps of 2^-53. The other F64 near
        # 2^-26 resolves the remaining single units of 2^-78 exactly.
        cap = UNIT//10**12
        coarse = (cap>>25)<<25
        for exact_units in (cap-1,cap,cap+1):
            border = [w[0]+coarse/UNIT,w[1]+(exact_units-coarse)/UNIT]+w[2:]
            require(reference(border)[3]*UNIT==exact_units,'L1 boundary construction')
            if exact_units<=cap:
                compiled(h,border)
                self.cases['accepted_l1_boundary'] += 1
            else:
                self.reject('l1_one_unit_over','q48_compile',words(border,'d'),7)
        rng = Random(2026122904)
        for _ in range(16):
            integers = [rng.randrange(32,1<<16) for _ in range(SIZE)]
            total = sum(integers)
            compiled(h,[i/total for i in integers])
            self.cases['extra_compiler'] += 1
        # Exact half-integers and their neighbours realized through complete dot products.
        unit = words([1,MASS-150]+[1]*149)
        levels = sorted({k for bit in range(65) for k in [(1<<bit)-1,1<<bit] if k<LIMIT})
        for n in levels:
            for d in (-1,0,1):
                base = n if n+MASS//2+1<=LIMIT else n+1
                first = base+(n-base)*MASS+MASS//2+d
                for sign in (-1,1):
                    self.check_sum('constructed_half_neighbours',unit,[first*sign]+[base*sign]*150)
                    self.check_round('extra_half_neighbours',sign*(n*MASS+MASS//2+d))
        for v in [0,1,-1,BOUND,-BOUND,BOUND-1,1-BOUND]:
            self.check_round('extra_round_endpoints',v)
        for i in range(512):
            choices = [-LIMIT,1-LIMIT,-1,0,1,LIMIT-1,LIMIT]
            xs = [rng.choice(choices) if (i+j)%4==0 else rng.randrange(-LIMIT,LIMIT+1) for j in range(SIZE)]
            self.check_sum('extra_random_aggregate',(equal,peak,unit)[i%3],xs)
        self.check_sum('cancellation',words([MASS//2,MASS//2-149]+[1]*149),[LIMIT]+[-LIMIT]*150)
        zero = bytes(151*24)
        raww = words(w,'d')
        for key,val in [('negative_zero',-0.),('inf',float('inf')),('negative_inf',float('-inf')),
                        ('subnormal',2.**-1074),('too_small',2.**-27),('one',1.)]:
            self.reject('float_'+key,'q48_compile',raww[:-8]+pack('<d',val),6)
        self.reject('failed_l1','q48_compile',words([.125]*151,'d'),7)
        for name,triple in [('negative_zero',[1,0,0]),('wrong_sign',[2,0,1]),
                            ('high_limb',[0,2,0]),('negative_overshoot',[1,1,1])]:
            self.reject('state_'+name,'q48_aggregate',equal+zero[:-24]+words(triple),3)
        for name,val,status in [('under_mass',0,4),('zero_weight',0,2),('u64_max',LIMIT-1,2)]:
            weights = list(unpack('<151Q',peak))
            weights[-1] = weights[-1]-1 if name=='under_mass' else val
            self.reject(name,'q48_aggregate',words(weights)+zero,status)
        for i,value in enumerate((BOUND+1,-BOUND-1,2**127-1,-2**127)):
            self.reject('round_extent_'+str(i),'q48_round',value.to_bytes(16,'little',signed=True),5)
        for fn,packet in [('q48_aggregate',equal+zero),('q48_round',bytes(16)),('q48_compile',raww)]:
            for i,raw in enumerate([b'',packet[:-1],packet+b'0']):
                self.reject(fn+'_input_length_'+str(i),fn,raw,1)
            for n in (0,LENGTHS[fn]-1,LENGTHS[fn]+1):
                self.reject(fn+'_output_length_'+str(n),fn,packet,1,n)
        self.cases['extra_invalid'] = len(self.errors)-self.cases['original_invalid']


def run(folder,synthetic=False):
    inputs_data = None if synthetic else inputs(folder)
    with TemporaryDirectory(dir=HERE) as temp:
        h = Native(temp)
        tests = Tests(h)
        bank = None if synthetic else tests.original(inputs_data)
        tests.extra()
        require(sum(h.calls.values())==sum(tests.cases.values()),'unaccounted native calls')
        return dict(schema='hepta.positive-spectrum.hia-q48.v1',commit=COMMIT,synthetic_only=synthetic,
            inputs=None if synthetic else PIN,bank=bank,build=h.build,native_calls=h.calls,
            counts=dict(tests.cases),checks=sum(tests.cases.values()),rejections=tests.errors,
            max_abs_accumulator=tests.max_raw,max_abs_output=tests.max_result,
            exact_aggregate_and_round_io_sha256=tests.io.hexdigest(),native_matches_oracle=True,
            gpu_used=False,external_actions=0)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--inputs',type=Path,default=HERE.parent,help='pinned checkout tools/hcsn directory')
    parser.add_argument('--synthetic-only',action='store_true')
    args = parser.parse_args()
    print(json.dumps(run(args.inputs,args.synthetic_only),indent=2,sort_keys=True,allow_nan=False))
