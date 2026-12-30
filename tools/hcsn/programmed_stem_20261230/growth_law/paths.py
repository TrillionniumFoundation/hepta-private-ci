"""Time, batching, inversion and ambiguity witnesses for role_growth, all synthetic."""
from fractions import Fraction as F
from itertools import permutations
from collections import Counter
import re
from common import output,g,ht,np

K='praised'
A='Miro was praised by Alba.'
B='Dara was praised by Miro.'
C='Vera was praised by Miro.'
D='Nile was praised by Vera.'
E='Alba was praised by Dara.'
FIVE='Iris was praised by Juno.'
U,V,W='Blue.','Green.','Gold.'
Q='Who did Miro praise?'
UNIT=65536
ADDR=len(g.KNOWN)


def doc(i=1,j=0):
    return 'Alba praised Miro. Miro '+'quietly '*i+'praised '+'only '*j+'Dara.'


def tick(x):
    return int(np.rint(min(1.,float(x)*2.)*UNIT))


def single(level,key=K):return g.Field(((key,ADDR,level),))


def ask(view,text,q=Q):
    (a,b),k,used=g.read(g.Relation(text),q,view)
    return dict(answer=text[a:b],span=[a,b],address=k,used=used,
                q16=view.weights.get(k),version=view.version)


def alternative(blocks,original,unit):
    # The same discovered families, address order and frozen grammar. One
    # selected event cannot promote, remove or reassign a different predicate.
    per=[]
    seen=set()
    for block in blocks:
        if unit:
            batch=set()
            for p in block:
                batch.update(s for s in re.split(r'(?<=[.!?])\s+',g.fold(p)) if s)
            fresh=sorted(batch-seen)
            seen.update(fresh)
            for fragment in fresh:per.append(g.evidence([fragment]))
        else:
            fresh={}
            for p in block:
                if g.fold(p) not in seen:fresh.setdefault(g.fold(p),p)
            seen.update(fresh)
            per.append(g.evidence(fresh.values()))
    final=[]
    calls=0
    for key,index,_ in original.rows:
        x=ht.ThetaMemory(backend='hia')
        level=0
        for c in per:
            if c[key]>0:
                level=tick(x.step(.5 if unit else min(c[key],2)/2,dt=.27))
        final.append((key,index,level))
        calls+=x.native_calls
    return g.Field(tuple(final)),calls


def lower(x,strict):
    return x.numerator//x.denominator+1 if strict else -((-x.numerator)//x.denominator)


def retention(text,q,view):
    obj=g.Relation(text)
    query=g.parse(q,view)
    _,scores=obj.scores(q)
    p=scores[g.PARENT]
    z=obj.add(query,view)[0][4]
    k=query[1]
    prior=view.weights[k]
    i=int((p+z*(prior/UNIT)).argmax())
    exact=lambda v:F.from_float(float(v))
    lo,hi=0,UNIT
    for j in range(len(p)):
        # A smaller candidate index wins ties and must lose strictly.
        a=exact(z[i])-exact(z[j])
        b=(exact(p[j])-exact(p[i]))*UNIT
        strict=j<i
        if a>0:lo=max(lo,lower(b/a,strict))
        elif a<0:hi=min(hi,-lower(-b/a,strict))
        elif not (b<0 if strict else b<=0):raise ArithmeticError()
    assert lo<=prior<=hi
    # Check actual NumPy rounded additions on every discrete Q16 tick here.
    y=np.arange(UNIT+1,dtype='f8')/UNIT
    real=(p[None,:]+z[None,:]*y[:,None]).argmax(1)==i
    assert np.array_equal(np.flatnonzero(real),np.arange(lo,hi+1))
    return [lo,hi]


def adverse():
    blocks=[[A],[U],[V]]
    views,_,_=g.grow(blocks,backend='hia')
    rows=[]
    for text in (doc(0),doc(1),doc(5),doc(6),doc(3,4)):
        reported=[]
        for s in views:
            item=ask(s,text)
            item['safe']=retention(text,Q,s)
            reported.append(item)
        rows.append(dict(text=text,readings=reported))
    lo,hi=rows[1]['readings'][0]['safe']
    discounted=views[1].weights[ADDR]
    safe=min(hi,max(lo,discounted))
    assert safe>discounted and ask(single(safe),doc())['answer']=='Dara'
    assert ask(single(safe-1),doc())['answer']=='Alba'
    return dict(queries=rows,reduced=discounted,projected=safe,
            protected=ask(single(safe),doc()),one_lower=ask(single(safe-1),doc()))


def trials():
    cases={
        'old_zero':([[A],[],[]],doc()),
        'old_duplicate':([[A],['   MIRO  WAS praised BY Alba.'],[]],doc()),
        'old_unrelated':([[A],[U],[V]],doc()),
        'new_unrelated_predicate':([[A],['Juno was thanked by Iris.'],[V]],doc()),
        'order_late':([[U],[V],[A]],doc()),
        'block_left':([[U],[V,A],[W]],doc()),
        'block_right':([[U],[V],[A,W]],doc()),
        'paragraph_two':([[U],[V],[A,B]],doc(6)),
        'paragraph_one':([[U],[V],[A+' '+B]],doc(6)),
        'more_positive':([[A,B],[C],[]],doc(3,4)),
        'unicode_lower':([[],[],[A,A.replace('praised','praiſed')]],doc()),
        'unicode_long':([[],[],[A.replace('praised','praiſed'),A]],doc()),
    }
    fields={}
    out={}
    for name,(blocks,text) in cases.items():
        states,_,meta=g.grow(blocks,'hia')
        fields[name]=states
        paths=[]
        for i,f in enumerate(states):
            local,c1=alternative(blocks[:i+1],f,False)
            canonical,c2=alternative(blocks[:i+1],f,True)
            routes={'global':f,'positive':local,'sentence':canonical}
            entry={k:ask(v,text) for k,v in routes.items()}
            entry['native_calls']=[meta['stages'][i]['native_calls'],c1,c2]
            entry['fresh']=meta['stages'][i]['fresh']
            paths.append(entry)
        out[name]=dict(blocks=blocks,text=text,paths=paths)
    def extract(key,mode='global',kind='answer'):
        return [p[mode][kind] for p in out[key]['paths']]
    for key in ('old_zero','old_duplicate','old_unrelated','new_unrelated_predicate'):
        assert extract(key)==['Dara','Alba','Alba']
        assert extract(key,'global','q16')==[25823,6120,3679]
        for k in ('positive','sentence'):
            assert extract(key,k)==['Dara']*3 and extract(key,k,'q16')==[25823]*3
    for before,after in [('old_unrelated','order_late'),('block_left','block_right'),
                         ('paragraph_two','paragraph_one'),('unicode_lower','unicode_long')]:
        assert extract(before)[-1]!=extract(after)[-1]
    for k in ('global','positive'):
        assert extract('more_positive',k)[:2]==['Dara','Alba']
    for left,right in [('old_unrelated','order_late'),('block_left','block_right'),('paragraph_two','paragraph_one')]:
        assert extract(left,'sentence','q16')[-1]==extract(right,'sentence','q16')[-1]
    assert fields['old_zero']==fields['old_duplicate']==fields['old_unrelated']
    return out


def replay():
    source=[[A],[U],['Iris was thanked by Juno.']]
    states,_,_=g.grow(source,'hia')
    root=g.Family()
    original=root.bind()
    sequence=[ask(g.EMPTY,doc())]
    for v in states:
        root.accept(root.draft(v))
        sequence.append(ask(root.views[-1],doc()))
    child=root.split()
    stale=root.draft(states[-1])
    old=root.bind()
    for v in (states[1],states[0],g.EMPTY):
        root.undo(root.bind())
        assert root.views[-1]==v
        sequence.append(ask(root.views[-1],doc()))
    assert sequence==list(reversed(sequence))
    assert root.bind()[1]==original[1] and root.bind()[0]!=original[0]
    for v in states:root.accept(root.draft(v))
    assert root.bind()[1]==old[1] and root.bind()[0]!=old[0]
    rejected=0
    for f in (lambda:root.accept(stale),lambda:root.undo(old)):
        try:f()
        except ValueError:rejected+=1
    assert rejected==2 and root.views[-1]==states[-1] and child.views[-1]==states[-1]
    # The version API validates address prefixes, not the generation law.
    changed=g.Field(tuple((p,k,0) for p,k,_ in states[-1].rows))
    child.accept(child.draft(changed))
    assert child.views[-1]==changed and root.views[-1]==states[-1]
    child.undo(child.bind())
    assert child.views[-1]==states[-1]
    return dict(forward_reverse=sequence,rejected_stale=rejected,parent_epoch=root.epoch,
            child_epoch=child.epoch,arbitrary_zero_gains_admitted=True,child_restored=True)


def ambiguity():
    mid='Miro was zapped.'
    other='Vera was zaped.'
    desc='Alba zapped Miro. Miro zapped Dara.'
    query='Who was zapped by Miro?'
    rows=[]
    for blocks in ([[U],[mid],[other]],[[U],[other],[mid]]):
        states,_,_=g.grow(blocks,'hia')
        f=states[-1]
        local,_=alternative(blocks,f,True)
        rows.append(dict(blocks=blocks,rows=f.rows,global_answer=ask(f,desc,query),
            local_answer=ask(local,desc,query)))
    assert rows[0]['local_answer']['answer']!=rows[1]['local_answer']['answer']
    return dict(alias_intersection=sorted(set(g.family('zapped')) & set(g.family('zaped'))),
                text=desc,q=query,versions=rows)


def continuation():
    tests=[]
    for first in ([A],[A,B]):
        blocks=[first,[C,D],[E,FIVE]]
        f=g.grow(blocks,'hia')[0][-1]
        counts=[len(row) for row in blocks]
        t=ht.ThetaMemory(backend='hia')
        for c in counts:level=tick(t.step(c/2,dt=.27))
        assert level==f.weights[ADDR]==UNIT
        hidden=t._state.tolist()
        following=single(tick(t.step(0.,dt=.27)))
        tests.append(dict(counts=counts,published=f.version,state=hidden,next=ask(following,doc(5))))
    assert tests[0]['published']==tests[1]['published']
    assert tests[0]['state']!=tests[1]['state']
    assert tests[0]['next']['answer']!=tests[1]['next']['answer']
    return dict(steps_supported_by_grow=3,hypothetical_zero_step=tests,text=doc(5),q=Q)


def exhaustive():
    # 24 orders x 3 nonempty contiguous three-block cuts of four distinct records.
    stats=Counter()
    addresses=Counter()
    for order in permutations([A,B,U,V]):
        for i,j in ((1,2),(1,3),(2,3)):
            blocks=[order[:i],order[i:j],order[j:]]
            snapshots=g.grow(blocks,'hia')[0]
            final=snapshots[-1]
            positive,_=alternative(blocks,final,False)
            sentence,_=alternative(blocks,final,True)
            values=(final,positive,sentence)
            for key,f in zip(('global','positive','sentence'),values):
                answer=ask(f,doc(6))
                stats[key,answer['q16']]+=1
                addresses[key,answer['answer']]+=1
    names=('global','positive','sentence')
    assert sum(stats.values())==216
    def pack(d):return {key:{item:v for (k,item),v in d.items() if k==key} for key in names}
    assert len(pack(stats)['sentence'])==1
    return dict(paths=72,gains=pack(stats),answers=pack(addresses),text=doc(6),q=Q)


def run():
    return dict(query=Q,paths=trials(),margin=adverse(),replay=replay(),ambiguity=ambiguity(),
                continuation=continuation(),permutations=exhaustive())


if __name__=='__main__':output(run)
