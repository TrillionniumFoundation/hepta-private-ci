"""Exhaustive small graph comparison and stronger diagnostic histories."""
from itertools import product,permutations
import json,random
from field import Field,Journal,direct,describe,compile_field
from lex import N,W,label,vocab
from source import need


def check(a,facts,n):
    for q in product(range(n),repeat=2):
        z=direct(facts,q)
        need(a.offset(*q)==z and describe(z)==a.predict(q))


def main():
    roles,diagnostic=vocab()
    need(not any(diagnostic['differs_last'][m] for m in ('hia48','f64','no_theta','last','attention')))
    for x,y in product(range(-25,26),repeat=2):need(label(x,y)==describe((x,y)))
    panels=0
    pairs=((0,1),(1,2),(2,0))
    options=[None,*product((-1,0,1),repeat=2)]
    for xyz in product(options,repeat=3):
        edges=[(*pair,*v) for pair,v in zip(pairs,xyz,strict=True) if v is not None]
        for perm in permutations(edges):
            a=compile_field(perm)
            check(a,perm,3)
            panels+=1
    rng=random.Random(812)
    full=0
    for n in range(40):
        edges=[(i,i+1,1,1) if n==0 else (i,i+1,rng.randrange(-1,2),rng.randrange(-1,2)) for i in range(25)]
        if n%3==1:edges.append((3,23,-1,0))
        if n%3==2:edges.pop(rng.randrange(25))
        rng.shuffle(edges)
        a=compile_field(edges)
        check(a,edges,26)
        need(a.writes<=6*325)
        full+=1
    j=Journal()
    origin=j.stamp()
    history=[]
    for op,k,e in [('add','a',(0,1,1,0)),('add','b',(1,2,0,1)),('add','c',(0,2,1,1)),
                   ('withdraw','b',None),('add','d',(1,2,0,-1)),('add','u',(3,4,1,0)),
                   ('withdraw','c',None),('replace','d',(1,2,-1,0)),('withdraw','d',None)]:
        history.append(j.stamp())
        j.apply(j.stamp(),op,k,e)
        check(j.field,[v for _,v in j.items],5)
        if k=='u':need(j.field.predict((0,2))=='conflict' and j.field.predict((3,4))=='right')
        if k=='b' and op=='withdraw':need(j.field.predict((0,2))=='upper-right')
    for prev in history[::-1]:
        need(j.apply(j.stamp(),'undo')[1:]==prev[1:])
    need(j.stamp()[1:]==origin[1:] and j.stamp()[0]==18)
    refusals=0
    for snap,op,k,e in [(origin,'add','q',(0,1,1,1)),(j.stamp(),'withdraw','wrong',None),
                         (j.stamp(),'add','x',(True,1,0,0)),(j.stamp(),'add','x',(0,2,1,9))]:
        try:j.apply(snap,op,k,e)
        except ValueError:refusals+=1
    need(refusals==4 and j.stamp()[1:]==origin[1:])
    return dict(triangles=1000,orders=panels,triangle_reads=panels*9,graphs26=full,
        wide_reads=full*676,signs=51**2,clock=diagnostic,transactions=18,refusals=refusals)


if __name__=='__main__':print(json.dumps(main(),indent=1,sort_keys=True))
