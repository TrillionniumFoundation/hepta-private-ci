"""Exact closed-domain affine envelopes, with explicit finite resource gates."""
from dataclasses import dataclass, fields
from fractions import Fraction as F
from functools import cmp_to_key


class Rejected(ValueError):
    pass


class BudgetRejected(Rejected):
    pass


@dataclass(frozen=True, slots=True)
class Budget:
    max_columns: int = 768
    max_batch_lines_per_column: int = 128
    max_union_lines_per_column: int = 8192
    max_batch_segments_per_column: int = 128
    max_global_segments_per_column: int = 4096
    max_additions: int = 128
    max_tombstones: int = 256
    max_fraction_bits: int = 4096
    max_work_units: int = 5000000
    max_state_bytes: int = 4194304
    max_payload_bytes: int = 2097152
    max_raw_bytes: int = 8388608
    max_tag_bytes: int = 128

    def __post_init__(self):
        hard = dict(max_columns=768,max_batch_lines_per_column=8192,
                    max_union_lines_per_column=65536,max_batch_segments_per_column=8192,
                    max_global_segments_per_column=8192,max_additions=1024,
                    max_tombstones=4096,max_fraction_bits=4096,max_work_units=20000000,
                    max_state_bytes=4194304,max_payload_bytes=2097152,max_tag_bytes=128)
        hard['max_raw_bytes']=8388608
        for field in fields(self):
            value = getattr(self,field.name)
            if type(value) is not int or not 1 <= value <= hard[field.name]:
                raise Rejected('invalid fixed budget: '+field.name)


@dataclass(frozen=True, slots=True)
class Line:
    alpha: F
    beta: F


@dataclass(frozen=True, slots=True)
class Segment:
    start: F
    end: F
    alpha: F
    beta: F


class Work:
    """Counters are high-level operations, not a claim of unit-cost big integers."""
    def __init__(self,budget,trace):
        self.budget=budget
        self.counts=trace['work']={
            'units_attempted':0,'units_completed':0,
            'maximum_fraction_bits_observed':0,'maximum_fraction_bits_accepted':0,
            'encoded_payload_bytes':0,'encoded_state_bytes':0,
            'encoded_raw_bytes':0,
            'hull_lines_pushed':0,'hull_lines_popped':0,'segments_retained':0,
            'columns_completed':0,'active_batches':0,'additions_retained':0,
            'tombstones_retained':0}

    def begin(self,name):
        self.counts['units_attempted']+=1
        key=name+'_attempted'
        self.counts[key]=self.counts.get(key,0)+1
        if self.counts['units_attempted'] > self.budget.max_work_units:
            raise BudgetRejected('work-unit cap exceeded')

    def end(self,name):
        self.counts['units_completed']+=1
        key=name+'_completed'
        self.counts[key]=self.counts.get(key,0)+1

    def fraction(self,value):
        self.begin('fraction_check')
        if type(value) is not F:
            raise Rejected('exact Fraction required')
        bits=max(abs(value.numerator).bit_length(),value.denominator.bit_length())
        self.counts['maximum_fraction_bits_observed']=max(self.counts['maximum_fraction_bits_observed'],bits)
        if bits > self.budget.max_fraction_bits:
            raise BudgetRejected('canonical Fraction bit cap exceeded')
        self.counts['maximum_fraction_bits_accepted']=max(self.counts['maximum_fraction_bits_accepted'],bits)
        self.end('fraction_check')
        return value

    def arithmetic(self,op,a,b):
        self.begin('arithmetic')
        if op=='add': value=a+b
        elif op=='sub': value=a-b
        elif op=='mul': value=a*b
        elif op=='div': value=a/b
        else: raise Rejected('unknown arithmetic operation')
        self.fraction(value)
        self.end('arithmetic')
        return value

    def compare(self,a,b):
        self.begin('comparison')
        result=(a>b)-(a<b)
        self.end('comparison')
        return result

    def value(self,line,x):
        return self.arithmetic('add',line.alpha,self.arithmetic('mul',line.beta,x))


def validate_domain(domain,w):
    if type(domain) is not tuple or len(domain)!=2:
        raise Rejected('closed domain must have two exact endpoints')
    left,right=(w.fraction(x) for x in domain)
    if w.compare(left,right)>0:
        raise Rejected('empty domain')
    return left,right


def sorted_unique_lines(lines,w,line_cap):
    if type(lines) not in (tuple,list) or len(lines)>line_cap:
        raise BudgetRejected('input line count cap exceeded')
    unique=set()
    for line in lines:
        w.begin('line_validation')
        if type(line) is not Line:
            raise Rejected('Line required')
        w.fraction(line.alpha);w.fraction(line.beta)
        unique.add(line)
        w.end('line_validation')
    def compare(a,b):
        slope=w.compare(a.beta,b.beta)
        return slope if slope else w.compare(a.alpha,b.alpha)
    return tuple(sorted(unique,key=cmp_to_key(compare)))


def canonical_envelope(lines,domain,w,line_cap,segment_cap):
    """Return unique positive-length pieces; singleton becomes one constant."""
    w.begin('envelope')
    left,right=validate_domain(domain,w)
    checked=sorted_unique_lines(lines,w,line_cap)
    pool=sorted_unique_lines(checked+(Line(F(0),F(0)),),w,line_cap+1)
    if left==right:
        maximum=F(0)
        for line in pool:
            value=w.value(line,left)
            if w.compare(value,maximum)>0:maximum=value
        result=(Segment(left,right,maximum,F(0)),)
        w.counts['segments_retained']+=1
        w.counts['columns_completed']+=1
        w.end('envelope')
        return result
    slopes=[]
    for line in pool:
        if slopes and w.compare(slopes[-1].beta,line.beta)==0:
            slopes[-1]=line
        else:slopes.append(line)
    hull,starts=[],[]
    for line in slopes:
        point=None
        while hull:
            w.begin('intersection')
            numerator=w.arithmetic('sub',hull[-1].alpha,line.alpha)
            denominator=w.arithmetic('sub',line.beta,hull[-1].beta)
            point=w.arithmetic('div',numerator,denominator)
            w.end('intersection')
            if len(hull)==1 or w.compare(point,starts[-1])>0:break
            hull.pop();starts.pop()
            w.counts['hull_lines_popped']+=1
        hull.append(line);starts.append(point if len(hull)>1 else None)
        w.counts['hull_lines_pushed']+=1
    result=[]
    for index,line in enumerate(hull):
        lo=left if starts[index] is None or w.compare(starts[index],left)<0 else starts[index]
        stop=starts[index+1] if index+1<len(starts) else None
        hi=right if stop is None or w.compare(stop,right)>0 else stop
        if w.compare(lo,hi)<0:
            if len(result)>=segment_cap:
                raise BudgetRejected('retained segment cap exceeded')
            result.append(Segment(lo,hi,line.alpha,line.beta))
            w.counts['segments_retained']+=1
    if not result or result[0].start!=left or result[-1].end!=right:
        raise ArithmeticError('closed-domain coverage failed')
    for a,b in zip(result,result[1:]):
        if a.end!=b.start or w.value(a,a.end)!=w.value(b,b.start):
            raise ArithmeticError('canonical envelope continuity failed')
    w.counts['columns_completed']+=1
    w.end('envelope')
    return tuple(result)


def evaluate(envelope,domain,x,w):
    w.fraction(x)
    if w.compare(x,domain[0])<0 or w.compare(x,domain[1])>0:
        raise Rejected('query outside fixed domain')
    for segment in envelope:
        w.begin('segment_visit')
        inside=w.compare(segment.start,x)<=0 and w.compare(x,segment.end)<=0
        w.end('segment_visit')
        if inside:return w.value(segment,x)
    raise ArithmeticError('canonical envelope omitted query point')
