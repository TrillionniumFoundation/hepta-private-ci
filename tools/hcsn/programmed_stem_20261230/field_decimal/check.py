"""Independent finite-rational and malformed-wire checks for the v9 field."""
import os
for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[k]="1"
import ctypes as C
from collections import Counter
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import random
import sys
import time
import statistics
sys.path.insert(0,str(Path(__file__).resolve().parent))
from decimal_cell import DecimalCell,OPS,prepare,FRAME,OUT


def render(v):
    den=v.denominator
    twos=fives=0
    while den%2==0:
        den//=2
        twos+=1
    while den%5==0:
        den//=5
        fives+=1
    if den!=1:return None,"recurring"
    exponent=max(twos,fives)
    if exponent>63:return None,"finite_scale"
    coefficient=v.numerator*2**(exponent-twos)*5**(exponent-fives)
    if exponent:
        whole,part=divmod(coefficient,10**exponent)
        text=str(whole)+"."+str(part).zfill(exponent)
    else:
        text=str(coefficient)
    if len(text.replace(".",""))>64:return None,"finite_width"
    return text,"exact"


def reference(op,x,y):
    a,b=Fraction(x),Fraction(y)
    if op=="rdiv":a,b=b,a
    if op=="add":return render(a+b)
    if op=="diff":return render(abs(a-b))
    if op=="mul":return render(a*b)
    assert op in ("div","rdiv")
    if not b:return None,"zero"
    return render(a/b)


def expected(tree):
    if isinstance(tree,str):return render(Fraction(tree))[0]
    op,a,b=tree
    left=expected(a)
    if left is None:return None
    right=expected(b)
    if right is None:return None
    return reference(op,left,right)[0]


def paired():
    s=["0","0.0","1","1.0","0.1","0.2","0.25","0.375","0.001","2.4","3","4.50",
       "10","11","12.75","32","70.003","99.99"]
    for x in s:
        for y in s:
            yield "grid",x,y
    nine="9"*64
    tiny="0."+"0"*62+"1"
    for x,y in [
        ("9.999","0.001"),("999.999","0.001"),("1000.0","0.001"),("0.0001","0.02"),
        ("0","0.25"),("1","3"),("1","6"),("10","8"),("5","0.00025"),
        ("2","3.0"),(nine,"1"),(tiny,"1"),(tiny,"2"),(tiny,"0.5"),(tiny,tiny),
        ("0",tiny),(nine,tiny),(tiny,nine),("1",str(2**63)),("1",str(2**64)),
        ("1",str(5**63)),("1",str(5**64)),("0."+"9"*63,tiny),("1"+"0"*63,"0.01")
    ]:yield "boundary",x,y
    rand=random.Random(52031)
    for _ in range(80):
        def gen():
            n=rand.randrange(1,12)
            v=str(rand.randrange(10**(n-1),10**n))
            q=rand.randrange(0,n+1)
            return (v[:q] or "0")+("."+v[q:] if q<n else "")
        yield "generated",gen(),gen()


def nested():
    trees=[
      ("mul",("div","1.25","0.5"),("add","2","3")),
      ("div",("diff",("add","0.125","3.375"),"2"),"0.25"),
      ("rdiv",("mul",("diff","3.00","2.25"),"0.50"),("add","2","1")),
      ("add",("div","1","3"),"2"),
      ("mul",("div","1","3"),"3"),
      ("diff",("add","9"*64,"1"),"9"*64),
      ("rdiv",("diff","7.00","7"),"3")]
    for t in trees:yield t
    for a in OPS:
        for b in OPS:
            for c in OPS:
                yield c,(a,"0.625","1.5"),(b,"0.2","2")


def malformed(cell):
    cases=[(op,x,"1") for op,x in [
      ("+","1"),("DIV","1"),("sub","1"),("add",None),("add",2),("add",1.2),
      ("add","1e-2"),("add","-0"),("add","+3"),("add",".0"),("add","1."),
      ("add","01"),("add","00.0"),("add",""),("mul"," 2"),("mul","2\n"),
      ("mul","３"),("mul","1"+"0"*64),("mul","0."+"0"*64),("div","1,000")]]
    before=cell.stats()['native_calls']
    assert cell.batch(cases)==[None]*len(cases)
    assert cell.stats()['native_calls']==before
    assert cell.stats()['last_batch']['by_reason']['invalid']==len(cases)
    msg,_=prepare("add","1","2")
    bad=[(0,0),(8,5),(9,191),(9,0),(10,191),(11,1),(12,10),(204,10),(13,1),(205,1)]
    for i,v in bad:
        wire=bytearray(msg)
        wire[i]=v
        C.memmove(cell._src,bytes(wire),len(wire))
        assert cell._image.fieldcalc(cell._src,FRAME,cell._dst,OUT)==1
    C.memmove(cell._src,msg,len(msg))
    for size,out in ((FRAME-1,OUT),(FRAME,OUT-1)):
        assert cell._image.fieldcalc(cell._src,size,cell._dst,out)==1
    wire=bytearray(msg);wire[8]=2;wire[9]=65
    C.memmove(cell._src,bytes(wire),len(wire))
    assert cell._image.fieldcalc(cell._src,FRAME,cell._dst,OUT)==1
    assert cell.run("add","1","2")=="3"
    cycle=["add","1","2"]
    cycle[1]=cycle
    assert cell.evaluate(cycle) is None
    assert cell.evaluate(("add",None,"1")) is None
    return dict(invalid_text=len(cases),invalid_wire=len(bad)+3,invalid_tree=2)


def evaluate(cell):
    rows=list(paired())
    requests=[(op,x,y) for _,x,y in rows for op in OPS]
    actual=cell.batch(requests)
    batch=cell.stats()["last_batch"]
    counter={op:Counter() for op in OPS}
    kinds=Counter(k for k,x,y in rows)
    for args,result in zip(requests,actual,strict=True):
        value,kind=reference(*args)
        assert result==value,(args,value,result)
        counter[args[0]][kind]+=1
    assert batch["calls"]==len(actual)==batch["native_calls"]
    assert batch["by_reason"]["fault"]==0
    examples=[]
    trees=list(nested())
    counts=Counter()
    for i,tree in enumerate(trees):
        value=expected(tree)
        result=cell.evaluate(tree)
        assert value==result,(tree,value,result)
        counts['ok' if value is not None else 'refused']+=1
        if i<7:examples.append(dict(tree=tree,result=result))
    invalid=malformed(cell)
    assert cell.stats()['by_reason']['fault']==0
    return dict(cases=dict(kinds),expressions=len(requests),categories=counter,batch=batch,invalid=invalid,
       nested=dict(n=len(trees),outcomes=counts,examples=examples),
       aggregate=cell.stats(),identity=cell.identity,
       results_digest=hashlib.sha256(json.dumps(actual,separators=(',',':')).encode()).hexdigest())


def timing(cell):
    tests=[("add","9.999","0.001"),("div","1","3"),("rdiv","0.002","1"),
           ("mul","9"*32,"9"*32),("div","9"*64,"0."+"0"*62+"1")]
    records=[]
    for args in tests:
        result=cell.run(*args)
        samples=[]
        for _ in range(9):
            start=time.perf_counter_ns()
            assert cell.run(*args)==result
            samples.append((time.perf_counter_ns()-start)/1000)
        records.append(dict(args=args,result=result,median_us=statistics.median(samples)))
    return records


if __name__=='__main__':
    if not __debug__:raise RuntimeError("tests require assertions")
    path,archive=map(Path,sys.argv[1:3])
    reports=[]
    for mode in (None,archive):
        with DecimalCell(path,mode) as handle:
            reports.append(timing(handle) if "--timing" in sys.argv else evaluate(handle))
    if "--timing" not in sys.argv:
        assert {k:v for k,v in reports[0].items() if k!="identity"}=={k:v for k,v in reports[1].items() if k!="identity"}
    print(json.dumps(reports,sort_keys=True,indent=1))
