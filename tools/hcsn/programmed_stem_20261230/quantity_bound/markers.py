"""Strict arithmetic certificate parser. It accepts numbers and binary arithmetic exclusively."""
from dataclasses import dataclass
from fractions import Fraction as F
from collections import Counter
import re

TOKEN=re.compile(r'[0-9]+(?:\.[0-9]*)?|\.[0-9]+|[-+*/()]')
NUMBER=re.compile(r'-?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)')
MARKERS=re.compile(r'<<([^<>]*)>>')
FINAL=re.compile(r'#### (\-?[0-9\.\,]+)')
SCALE=str.maketrans({'−':'-', '÷':'/', '×':'*'})

@dataclass(frozen=True)
class Rule:
    value:F
    constants:frozenset
    steps:int

def reference(answer):
    m=FINAL.search(answer)
    assert m and not answer[m.end():].strip() and answer.count('####')==1
    actual=m[1].replace(',','')
    assert NUMBER.fullmatch(actual) and len(actual)<=1024
    return F(actual)

def clean(s):
    s=s.translate(SCALE)
    s=re.sub(r'(?<=[0-9]),(?=[0-9]{3}(?:[^0-9]|$))','',s)
    return s.strip()

def parse_left(s):
    if len(s)>512:raise ValueError
    tokens=TOKEN.findall(s)
    if ''.join(tokens)!=re.sub(r'\s+','',s):raise ValueError
    i=0
    leaves=set()
    ops=0
    def factor():
        nonlocal i
        if i>=len(tokens):raise ValueError
        x=tokens[i];i+=1
        if x=='(':
            v=expr()
            if i>=len(tokens) or tokens[i]!=')':raise ValueError
            i+=1
            return v
        if not NUMBER.fullmatch(x):raise ValueError
        val=F(x)
        leaves.add(val)
        return val
    def term():
        nonlocal i,ops
        x=factor()
        while i<len(tokens) and tokens[i] in ('*','/'):
            op=tokens[i];i+=1;ops+=1
            y=factor()
            x=x*y if op=='*' else x/y
        return x
    def expr():
        nonlocal i,ops
        x=term()
        while i<len(tokens) and tokens[i] in ('+','-'):
            op=tokens[i];i+=1;ops+=1
            y=term()
            x=x+y if op=='+' else x-y
        return x
    value=expr()
    if i!=len(tokens) or not ops:raise ValueError
    return Rule(value,frozenset(leaves),ops)

def validate(body):
    try:
        left,right=map(clean,body.split('='))
        if not NUMBER.fullmatch(right):raise ValueError
        rule=parse_left(left)
        if rule.value!=F(right):return None,'mismatch'
        return rule,'valid'
    except ZeroDivisionError:return None,'zero_division'
    except (ValueError,RecursionError):return None,'unsupported'

def chain(rules,x):
    # All selected calculator operands must be literals or prior justified results.
    seen=set(x)
    for r in rules:
        if r is None or not r.constants<=seen:return False
        seen.add(r.value)
    return bool(rules)

def certificate(rules,x,t):
    if not rules or not rules[-1] or rules[-1].value!=t:return 4
    tail=rules[-1]
    if tail.steps>3:return 4
    usable={frozenset(x):0}
    # Each marker is allowed at most once and in its original position.
    for r in rules[:-1]:
        if not r:continue
        nxt=usable.copy()
        for seen,spent in usable.items():
            proposed=spent+r.steps
            if proposed+tail.steps>3 or not r.constants<=seen:continue
            update=seen|{r.value}
            nxt[update]=min(nxt.get(update,4),proposed)
        usable=nxt
    return min((cost+tail.steps for seen,cost in usable.items() if tail.constants<=seen),default=4)

def audit(answer,xs,t):
    pairs=[validate(m) for m in MARKERS.findall(answer)]
    seq=[p for p,_ in pairs]
    complete=bool(seq) and all(seq)
    last=bool(seq and seq[-1] and seq[-1].value==t)
    summary=dict(markers=len(seq),status=Counter(name for _,name in pairs),
                 complete=int(complete),last=int(last),complete_last=int(complete and last),
                 operations=sum(r.steps for r in seq) if complete else None)
    for mode,values in xs.items():
        summary[mode]=dict(whole=bool(last and chain(seq,values)),witness=certificate(seq,values,t))
    return summary

def test():
    s='<<1.5*(2+1)=4.5>> <<4.50/2=2.25>>'
    rules=[validate(m)[0] for m in MARKERS.findall(s)]
    assert certificate(rules,[F('1.5'),2,1],F('2.25'))==3
    assert certificate(rules,[F('1.5'),2],F('2.25'))==4
    assert certificate(rules,[F('4.5'),2],F('2.25'))==1
    assert validate('2/0=3')[1]=='zero_division'
    assert validate('1+2=8')[1]=='mismatch'
    assert validate('2**4=16')[1]=='unsupported'
    assert validate('3-4=-1')[1]=='valid'
    assert validate('1,200÷5=240')[1]=='valid'
    assert validate('2 3+0=23')[1]=='unsupported'
    return True
