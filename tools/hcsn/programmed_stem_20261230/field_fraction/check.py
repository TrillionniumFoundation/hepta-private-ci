"""Independent synthetic cross-check with exact reduced rational arithmetic."""
import os
for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[name]='1'
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from math import gcd
from pathlib import Path
import json
import ctypes as C
import random
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fraction_cell import FractionCell,OPS


def ref(s):
    if "/" in s:
        a,b=s.split("/")
        return Fraction(int(a),int(b))
    return Fraction(s)


def output(x):
    if len(str(abs(x.numerator)))>64 or len(str(x.denominator))>64:return None
    return str(x)


def reference(op,x,y):
    a,b=ref(x),ref(y)
    if op=='add':return output(a+b)
    if op=='sub':return output(a-b)
    if op=='diff':return output(abs(a-b))
    if op=='mul':return output(a*b)
    if op=='div':return output(a/b) if b else None
    if op=='rdiv':return output(b/a) if a else None
    raise ValueError("unrecognized")


def canonical(v):
    if v is None:return
    f=Fraction(v)
    assert str(f)==v
    p,q=(int(z) for z in (v.split('/') if '/' in v else (v,'1')))
    assert q>0 and gcd(abs(p),q)==1


def verify(op,x,y,actual):
    canonical(actual)
    return actual==reference(op,x,y)


def qrem(x,y):
    a,b=ref(x),ref(y)
    if not b:return None
    q,r=divmod(a,abs(b))
    if b<0:q=-q
    pair=output(Fraction(q)),output(r)
    return None if None in pair else pair


def verify_divmod(x,y,pair):
    if pair!=qrem(x,y):return False
    if pair is None:return True
    q,r=pair
    canonical(q);canonical(r)
    quotient=int(q)
    remainder=ref(r)
    return ref(x)==quotient*ref(y)+remainder and 0<=remainder<abs(ref(y))


def as_decimal(v):
    a=ref(v);d=a.denominator
    for places in range(64):
        if 10**places%d==0:
            n=abs(a.numerator)*10**places//d
            digits=str(n).zfill(places+1)
            if len(digits)>64:return None
            if places:digits=digits[:-places]+'.'+digits[-places:]
            return ('-' if a<0 else '')+digits
    return None


def leaf_result(t):
    if type(t) is str:return output(ref(t))
    op,x,y=t
    a,b=leaf_result(x),leaf_result(y)
    return None if a is None or b is None else reference(op,a,b)


def pairs():
    items=['0','-0','0.00','1','-1','-2','3','-0.125','2.5','-4.50',
           '2/6','-1/3','7/-3','-5/-7','-7/11','11/16','4/9','19/15']
    for x in items:
        for y in items:yield 'grid',x,y
    rng=random.Random(71183)
    for _ in range(80):
        def number():
            return f'{rng.randint(-999,999)}/{rng.randint(1,300)}'
        yield 'fresh',number(),number()
    a,b='1'+'0'*63,'1'+'0'*62+'1'
    m,d='9'*64,'9'*63+'8'
    for x,y in [(m+'/'+d,m+'/'+d),('-'+m+'/'+d,m+'/'+d),('-1/'+m,'1/'+d),
                ('9'*64,'1'),('-'+'9'*64,'-1'),(a,b),
                (a+'/'+b,b+'/'+a),(b+'/'+a,'-'+b+'/'+a),('1/'+b,'1/'+a),
                ('0.'+'0'*62+'1','-1'),('0','1/'+a),('1/'+a,'0'),
                ('9'*64,'1/'+a),('-1/'+b,'2/'+a)]:
        yield 'boundary',x,y


def trees():
    for item in [
        ('mul',('div','1','3'),'3'),
        ('sub',('add','1/3','1/6'),'1/2'),
        ('mul',('rdiv','-7','11'),('sub','-3','4')),
        ('div',('mul',('div','-1','3'),'9'),'-4'),
        ('mul',('div','-1','0'),'0'),
        ('sub',('add','9'*64,'1'),'9'*64),
        ('add',('div','0.1','0.3'),'-1/3'),
        ('sub',('div','1','3'),('div','1','2'))]:
        yield item
    for a in OPS:
        for b in OPS:
            for c in OPS:
                yield c,(a,'-1.25','1/3'),(b,'2/3','-0.125')


def ablation(cell):
    # Private single-threaded fixture. Only the in-memory assembled source frame changes.
    memory=cell._engine.src
    start=12+2*192
    stop=start+18*10*128*4
    address=C.addressof(memory)+start
    live=memory.raw[start:stop]
    assert sha256(live).hexdigest()==cell.identity["model"]
    neutral=(1<<31).to_bytes(4,"little")
    def probe():
        return [cell.evaluate(('mul',('div','1','3'),'3')),cell.run('sub','1','3'),
                cell.divmod('-7','3'),cell.canonical('6/9'),cell.canonical('1/3')]
    original=probe()
    assert original==['1','-2',('-3','2'),'2/3','1/3']
    trials={}
    try:
        for label,lo,hi in [('mul',10,18),('sub',5,10),('add',0,5),('all',0,18)]:
            C.memmove(address,live,len(live))
            plane=lo*10*128*4
            blank=neutral*((hi-lo)*10*128)
            C.memmove(address+plane,blank,len(blank))
            before=cell.stats()
            result=probe()
            after=cell.stats()
            assert result[-1]=='1/3'
            for v,o in zip(result,original,strict=True):assert v is None or v==o
            assert after['native']-before['native']==result.count(None)>0
            trials[label]={'rejected':result.count(None),'values':result}
        assert trials['all']['rejected']==4
    finally:
        C.memmove(address,live,len(live))
        assert memory.raw[start:stop]==live
    assert probe()==original
    return dict(original=original,neutralized=trials,restored=True)


def run(cell):
    cases=list(pairs())
    tasks=[(op,x,y) for _,x,y in cases for op in OPS]
    z=cell.batch(tasks)
    batch=cell.stats()['last_batch']
    tally={k:Counter() for k in OPS}
    for args,result in zip(tasks,z,strict=True):
        assert verify(*args,result),(args,result,reference(*args))
        tally[args[0]][celltype(result)]+=1
    divs=Counter()
    record=[]
    for _,x,y in cases:
        pair=cell.divmod(x,y)
        assert verify_divmod(x,y,pair),(x,y,pair,qrem(x,y))
        if pair is not None:
            divs['exact' if pair[1]=='0' else 'remainder']+=1
        else:divs['capacity' if ref(y) else 'zero']+=1
        record.append(pair)
    examples=[];nested=Counter()
    for k,t in enumerate(trees()):
        v=cell.evaluate(t)
        assert v==leaf_result(t),(t,v,leaf_result(t))
        nested[celltype(v)]+=1
        if k<8:examples.append([t,v])
    malformed=['',' ','--2','+1','2/','/3','1/0','0/0','1/-0','1//2','1/-','1/2.0',
               '1.0/2','-00.1','01/2','1/01','０/1','2e6','2\n','0.'+'0'*64,
               '1'+'0'*64,'-1/'+'3'*65,None,b'1',1,1.0]
    for t in malformed:assert cell.canonical(t) is None,t
    assert cell.run('pow','1','2') is None
    assert cell.run('div','1','0') is None
    assert cell.evaluate(('add',('div','1','0'),'3')) is None and cell.last_status=='zero'
    cyc=['mul','1','2'];cyc[1]=cyc
    assert cell.evaluate(cyc) is None
    wide=('add','1','2')
    for _ in range(6):wide=('add',wide,wide)
    assert cell.evaluate(wide) is None
    sizes=Counter()
    display=['-0','1/-2','-3/-6','-1/3','0.125','-7/8','9'*64,'1/'+str(2**63),
             '1/'+str(2**64),'1/'+str(5**64),'1/20','2/3','12.000','-1/7']
    for s in display:
        actual=cell.as_decimal(s)
        assert actual==as_decimal(s),(s,actual,as_decimal(s))
        sizes['exact' if actual is not None else 'refusal']+=1
    # Selected examples of division direction and sign.
    signed=[dict(x=x,y=y,answer=cell.divmod(x,y)) for x,y in
            [('-7','3'),('7','-3'),('-7','-3'),('7','3'),('-1/3','3/2'),('-0.5','-2/3')]]
    for item in signed:assert verify_divmod(item["x"],item["y"],item["answer"])
    # Exact limits of the public expression budget, then a refusal beyond each.
    branch=("div","1","3")
    for _ in range(5):branch=("add",branch,branch)
    assert cell.evaluate(branch)=="32/3"
    chain="1/3"
    for _ in range(12):chain=("mul",chain,"-1")
    assert cell.evaluate(chain)=="1/3"
    assert cell.evaluate(("mul",chain,"-1")) is None and cell.last_status=="invalid"
    # No computing the other branch or the parent after a failed left branch.
    fail=("mul",("div","-5","0"),("div","2","3"))
    before=cell.stats()
    assert cell.evaluate(fail) is None and cell.last_status=="zero"
    after=cell.stats()
    assert after["rational_nodes"]==before["rational_nodes"]+1
    assert before["mul"]==after["mul"] and after["skipped_nodes"]==before["skipped_nodes"]+1
    # A decimal-only display rejection must not invalidate the exact value.
    third=cell.run("div","1","3")
    assert third=="1/3" and cell.as_decimal(third) is None and cell.last_status=="nondecimal"
    assert cell.run("mul",third,"3")=="1"
    # Distinguish excessive width before and after cancellation.
    m,d="9"*64,"9"*63+"8"
    large=cell.run("add",m+"/"+d,m+"/"+d)
    assert large==str(Fraction(int(m),int(d)//2)) and len(str(2*int(m)*int(d)))==129
    assert cell.divmod("-1/"+m,"1/"+d) is None and cell.last_status=="capacity"
    assert cell.evaluate(("sub",("add",m,"1"),m)) is None and cell.last_status=="capacity"
    limits=dict(cancellation_digits=129,reduced=large,accepted_depth=12,accepted_operations=63,
                left_refusal_skipped_sibling=True,large_remainder_refused=True)
    # Worst-case-shaped adjacent Fibonacci terms at the representation limit.
    x,y=0,1
    while len(str(x+y))<=64:x,y=y,x+y
    start=cell.stats()['euclidean_divisions']
    fib=cell.canonical(f'{x}/{y}')
    assert fib==str(Fraction(x,y))
    count=cell.stats()['euclidean_divisions']-start
    totals=cell.stats()
    assert totals['native']==0
    return dict(identity=cell.identity,batch=batch,cases=Counter(r[0] for r in cases),operations=tally,
        divmod=divs,nested=nested,examples=examples,display=sizes,invalid_literals=len(malformed),
        limits=limits,ablation=ablation(cell),signed_divmod=signed,fibonacci_euclidean_divisions=count,aggregate=totals,
        digest=sha256(json.dumps([z,record],separators=(',',':')).encode()).hexdigest())


def celltype(result):
    if result is None:return "refused"
    return "fraction" if '/' in result else "integer"


if __name__=='__main__':
    if not __debug__:raise RuntimeError("checks required")
    deps,tier=map(Path,sys.argv[1:3])
    reports=[]
    for model in (None,tier):
        with FractionCell(deps,model) as h:
            reports.append(run(h))
    assert {k:v for k,v in reports[0].items() if k!="identity"}=={k:v for k,v in reports[1].items() if k!="identity"}
    print(json.dumps(reports,sort_keys=True,indent=1))
