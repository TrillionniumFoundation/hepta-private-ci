"""Interval and polynomial check of the pinned HIA box predicate, no solver imports."""
from hashlib import sha256
from pathlib import Path
import json,sys
from fractions import Fraction
from collections import Counter

CORE='fea99d354f9c46a94c1dbb68c55ec58dcf86e65c82fe1801dee147d656f971ea'
NAMES=('n','b','d','m','delta')
ZERO=(0,)*5

def need(v,m):
    if not v:raise ValueError(m)

def add(p,q,s=1):
    z=p.copy()
    for k,c in q.items():z[k]=z.get(k,0)+s*c
    return {k:v for k,v in z.items() if v}

def multiply(p,q):
    z=Counter()
    for a,c in p.items():
        for b,d in q.items():z[tuple(x+y for x,y in zip(a,b))]+=c*d
    return {k:v for k,v in z.items() if v}

def verify(path):
    raw=path.read_bytes()
    need(sha256(raw).hexdigest()==CORE,'subject bytes')
    f=json.loads(raw)['functions'][0]
    blocks={b['id']:b for b in f['blocks']}
    start=blocks['entry']
    calc=blocks['calculate']
    names=[t['name'] for t in f['params']]
    need(tuple(names)==NAMES and start['term']['then']==dict(target='calculate',args=names)
           and start['term']['else']==dict(target='invalid',args=[]),'edge')
    const={}
    guard={}
    for row in start['ops']:
        op,args=row['op'],row['args']
        k=row['out'][0]['name']
        if op=='const':
            const[k]=row['attrs']['value']
            need(0<=const[k]<2**64,'constant')
        elif op=='bool.and':guard[k]=guard[args[0]]+guard[args[1]]
        else:
            need(op in ('compare.le','compare.gt') and args[0] in names,'guard')
            guard[k]=[(args[0],op,const[args[1]])]
    ranges={n:[0,2**64-1] for n in names}
    for n,op,v in guard[start['term']['cond']]:
        if op=='compare.le':ranges[n][1]=min(ranges[n][1],v)
        else:ranges[n][0]=max(ranges[n][0],v+1)
    need(list(ranges.values())==[[1,256],[0,256],[1,65535],[0,256],[1,256]],'domain')
    vals={}
    polynomials={}
    for i,p in enumerate(calc['params']):
        vals[p['name']]=ranges[names[i]]
        polynomials[p['name']]={tuple(int(j==i) for j in range(5)):1}
    for row in calc['ops']:
        op,args=row['op'],row['args']
        k=row['out'][0]['name']
        if op=='const':
            v=row['attrs']['value']
            vals[k]=[v,v]
            polynomials[k]={ZERO:v}
            continue
        a,b=args
        if op=='compare.le':
            need(k==calc['term']['cond'] and args==['left','right'],'test')
            continue
        p,q=polynomials[a],polynomials[b]
        (u,v),(r,s)=vals[a],vals[b]
        if op=='int.mul.checked':
            interval=[u*r,v*s]
            poly=multiply(p,q)
        elif op=='int.add.checked':
            interval=[u+r,v+s]
            poly=add(p,q)
        elif op=='int.sub.checked':
            interval=[u-s,v-r]
            poly=add(p,q,-1)
        else:raise ValueError(op)
        need(0<=interval[0]<=interval[1]<2**64,'possible trap '+k)
        vals[k]=interval
        polynomials[k]=poly
    need(polynomials['left']=={(2,2,0,2,1):1,(1,2,0,2,1):-2,(0,2,0,2,1):1},'left')
    need(polynomials['right']=={(2,0,2,0,1):1,(1,0,2,2,0):1,(0,0,2,2,0):-1},'right')
    need(calc['term']['then']==dict(target='pass',args=[]) and
         calc['term']['else']==dict(target='fail',args=[]),'direction')
    for name,code in [('invalid',2),('pass',1),('fail',0)]:
        b=blocks[name]
        out,=b['ops']
        need(out['op']=='const' and out['attrs']['value']==code and b['term']==dict(op='ret',
              values=[out['out'][0]['name']]),'terminal')
    def gap(m,beta):
        p=Fraction(1,128)
        return 1+p*(1-p)*m*m-(beta*(1-p)*m)**2
    boxes={}
    for label,beta in [('nominal',Fraction(1,10)),('stored',Fraction.from_float(.1)),('upper',Fraction(101,1000))]:
        boxes[label]={str(m):str(gap(m,beta)) for m in [4,20,21,22]}
    need(gap(21,Fraction.from_float(.1))>0 and gap(22,Fraction.from_float(.1))<0,'threshold')
    need(gap(20,Fraction(101,1000))>0,'conservative bound')
    return dict(subject=CORE,bounds=ranges,arithmetic=vals,largest_intermediate=max(x[1] for x in vals.values()),
                pass_and_fail_polynomials_checked=True,uniform_128_margin=boxes,
                all_u64_inputs_have_defined_core_result=True)
if __name__=='__main__':
    print(json.dumps(verify(Path(sys.argv[1])),sort_keys=True,indent=2))
