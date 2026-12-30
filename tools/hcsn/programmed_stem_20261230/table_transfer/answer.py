"""Independent public-answer checks. Typed exact sets are primary."""
from fractions import Fraction
from math import isfinite
import re,unicodedata
from finite import cast,Ineligible


def strict(x):
    if isinstance(x,Fraction):
        return x
    try:
        return cast(x,'real')
    except Ineligible:
        return cast(x,'text')


def exact_set(items):
    return frozenset(map(strict,items))


def readable(x):
    if isinstance(x,Fraction):
        return str(x.numerator) if x.denominator==1 else str(float(x))
    return x


# A secondary local approximation to the published matching principles.
def clean(s):
    z=''.join(c for c in unicodedata.normalize('NFKD',s) if not unicodedata.combining(c))
    z=z.translate(str.maketrans({c:y for group,y in
                    [('‒–‐‑—−','-'),('‘’´' + chr(96),"'"),('“”','"')] for c in group}))
    while True:
        t=z.strip()
        t=t.rstrip('•♦†‡*#+')
        t=re.sub(r'\[[^\[\]]+\]$','',t)
        t=re.sub(r'\s+\([^()]*\)$','',t)
        if len(t)>1 and t[0]==t[-1]=='"':
            t=t[1:-1]
        if z==t:break
        z=t
    return ' '.join(z.removesuffix('.').lower().split())


def typed(x,canon=None):
    actual=readable(x)
    token=canon or actual
    try:
        z=float(token)
    except (ValueError,OverflowError):
        z=float('inf')
    if isfinite(z):
        return ('num',round(z) if abs(z-round(z))<1e-6 else z)
    if re.fullmatch(r'(?i)(?:x{2,4}|[0-9]+)-(?:xx|[0-9]+)-(?:xx|[0-9]+)',token):
        a,b,c=tuple(-1 if s.lower().startswith('x') else int(s) for s in token.split('-'))
        if (a,b,c)!=(-1,-1,-1) and (b==-1 or 1<=b<=12) and (c==-1 or 1<=c<=31):
            return ('num',a) if b==c==-1 else ('date',(a,b,c))
    return 'text',clean(actual)


def canon_set(values,canonical=None):
    if canonical is None:
        canonical=[None]*len(values)
    result={}
    for v,c in zip(values,canonical,strict=True):
        k=typed(v,c)
        result.setdefault(k,clean(readable(v)))
    return result


def loose(expected,predicted):
    if len(expected)!=len(predicted):return False
    for (kind,z),name in expected.items():
        if name in predicted.values():continue
        if (kind,z) in predicted:continue
        if kind=='num' and any(k=='num' and abs(w-z)<1e-6 for k,w in predicted):continue
        return False
    return True


def selftest():
    cases=[
        strict('1,234.50')==Fraction(2469,2),
        strict('123,45')!=12345,
        strict('−3')!=-3,
        strict(' １００ ')==100,
        exact_set(['ABC','abc','2.00'])==exact_set(['2','ＡＢＣ']),
        exact_set(['2','3'])!=exact_set(['2']),
        not loose(canon_set(['34']),canon_set(['34','35'])),
        loose(canon_set(['third'],['3']),canon_set([Fraction(3)])),
        loose(canon_set(['2001-xx-xx']),canon_set([Fraction(2001)])),
        not loose(canon_set(['xx-01-05']),canon_set(['1988-01-05'])),
        loose(canon_set(['École (old) [3]']),canon_set(['ecole'])),
        loose(canon_set(['0.3333333']),canon_set([Fraction(1,3)])),
        not loose(canon_set(['0.333']),canon_set([Fraction(1,3)]))
    ]
    if not all(cases):
        raise ValueError('answer checks failed')
    return len(cases)
