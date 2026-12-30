"""Independent saved rational parser and interval checker; no producer imports."""
from fractions import Fraction as Q
from hashlib import sha256
import itertools
import json
import re

CHECKS=0
MAX_CHECKS=2000000
MAX_BYTES=32*1024*1024
MAX_BITS=12000


def check(ok,label):
    global CHECKS
    CHECKS+=1
    if CHECKS>MAX_CHECKS or not ok:raise ValueError(label)


def rational(x):
    check(type(x) is Q and x.numerator.bit_length()<=MAX_BITS and x.denominator.bit_length()<=MAX_BITS,
          'Bounded exact saved rational')
    return x


def interval(a,b=None):
    b=a if b is None else b
    check(rational(a)<=rational(b),'Ordered saved interval')
    return (a,b)


def plus(a,b):return interval(a[0]+b[0],a[1]+b[1])
def minus(a,b):return interval(a[0]-b[1],a[1]-b[0])
def times(a,b):
    corners=[x*y for x,y in itertools.product(a,b)]
    return interval(min(corners),max(corners))
def scaled(a,b):return times(a,interval(b))
def divide(a,b):
    check(b[1]<0 or b[0]>0,'Saved denominator separated from zero')
    return times(a,interval(1/b[1],1/b[0]))
def squared(a):
    return interval(Q(0) if a[0]<=0<=a[1] else min(a[0]*a[0],a[1]*a[1]),max(a[0]*a[0],a[1]*a[1]))
def intersection(a,b):return interval(max(a[0],b[0]),min(a[1],b[1]))
def sum_intervals(items):
    lo=hi=Q(0)
    for a,b in items:lo+=a;hi+=b
    return interval(lo,hi)


def equal(actual,expected,label):
    check(type(actual) is type(expected),'Exact saved type: '+label)
    if type(expected) is dict:
        check(set(actual)==set(expected),'Exact saved fields: '+label)
        for k in expected:equal(actual[k],expected[k],label+'.'+k)
    elif type(expected) in (tuple,list):
        check(len(actual)==len(expected),'Exact saved length: '+label)
        for i,(a,b) in enumerate(zip(actual,expected)):equal(a,b,label+'.'+str(i))
    else:check(actual==expected,label)


def square_bracket(root,operand,label):
    check(type(root) is tuple and len(root)==2 and Q(1)<=root[0]<=root[1],label+' positive root')
    for x in (*root,*operand):rational(x)
    unit=Q(1,1<<96)
    check(all((x/unit).denominator==1 for x in root),label+' dyadic96 endpoints')
    check(root[0]*root[0]<=operand[0]<(root[0]+unit)**2,label+' exact lower square/floor')
    check((root[1]-unit)**2<operand[1]<=root[1]*root[1],label+' exact upper square/ceil')


def raw(value):
    count=[0]
    def convert(x,depth):
        count[0]+=1
        check(depth<=32 and count[0]<=1500000,'Saved object size/depth')
        if type(x) is Q:
            rational(x);return {'$r':[str(x.numerator),str(x.denominator)]}
        if type(x) is tuple:return {'$t':[convert(a,depth+1) for a in x]}
        if type(x) is list:return [convert(a,depth+1) for a in x]
        if type(x) is dict:
            check(all(type(k) is str and not k.startswith('$') and len(k)<=1024 for k in x),'Saved dictionary keys')
            return {k:convert(v,depth+1) for k,v in x.items()}
        check(x is None or type(x) in (int,str,bool),'No floating point saved value')
        if type(x) is int:check(x.bit_length()<=63,'Metadata integer bound')
        if type(x) is str:check(len(x)<=16384,'Metadata string bound')
        return x
    out=(json.dumps(convert(value,0),sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    check(len(out)<=MAX_BYTES,'Whole logical cap')
    return out


def pin(value):
    data=raw(value)
    return {'bytes':len(data),'sha256':sha256(data).hexdigest()}


def load(data):
    check(type(data) is bytes and len(data)<=MAX_BYTES,'Complete input bytes')
    def pairs(items):
        out={}
        for k,v in items:
            check(k not in out,'Duplicate JSON field');out[k]=v
        return out
    def reject(text):raise ValueError('Forbidden JSON numeric token '+text[:32])
    value=json.loads(data,object_pairs_hook=pairs,parse_float=reject,parse_constant=reject)
    count=[0]
    def restore(x,depth):
        count[0]+=1
        check(depth<=32 and count[0]<=1500000,'Decoded saved structure bound')
        if type(x) is dict:
            if set(x)=={'$r'}:
                a=x['$r']
                check(type(a) is list and len(a)==2 and all(type(v) is str and len(v)<=4096 for v in a),
                      'Rational text pair')
                n,d=a
                check(re.fullmatch(r'0|-?[1-9][0-9]*',n) is not None
                      and re.fullmatch(r'[1-9][0-9]*',d) is not None,'Canonical rational integer text')
                q=rational(Q(int(n),int(d)))
                check((str(q.numerator),str(q.denominator))==(n,d),'Reduced rational text')
                return q
            if set(x)=={'$t'}:
                check(type(x['$t']) is list,'Tuple list payload')
                return tuple(restore(v,depth+1) for v in x['$t'])
            check(all(not k.startswith('$') for k in x),'Unknown or mixed reserved tags')
            return {k:restore(v,depth+1) for k,v in x.items()}
        if type(x) is list:return [restore(v,depth+1) for v in x]
        return x
    result=restore(value,0)
    check(raw(result)==data,'Canonical exact whole-file EOF')
    return result
