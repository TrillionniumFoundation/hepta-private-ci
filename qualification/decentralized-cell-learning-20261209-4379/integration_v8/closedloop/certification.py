"""Check strict integer preference over an over-approximation of reference phases."""
from itertools import product
from rank import *
from closed_loop import freeze


def score(v,kind,last,flags,seen,wanted,first,n=1,i=0):
    keys=[(kind,'constant'),(kind,'after',last),(kind,'seen',seen),
          (kind,'relevant',wanted),(kind,'remaining',flags),
          (kind,'size',min(4,n)),(kind,'position',min(4,i)),
          (kind,'tail',i==n-1),(kind,'first_unseen_relevant',first)]
    return sum(v.get(k,0) for k in keys)


def locations():
    return [(n,i) for n in range(1,7) for i in range(n)]


def cases():
    # reachability assumes all previous reads followed the reference policy
    # except for the declared pre-order duplicate profile read.
    yield 'initial',(True,False,False),'start','user'
    for p in (False,True):
        for last in ('user','order'):
            yield 'orders',(False,True,p),last,'order'
    for last in ('order','product'):
        yield 'inventory',(False,False,True),last,'product'
    for last in ('user','order','product'):
        yield 'finish',(False,False,False),last,'finish'


def bounds(model):
    v=model.weights
    records=[]
    for phase,flags,last,goal in cases():
        def s(kind,seen,wanted,first,n=1,i=0):
            return score(v,kind,last,flags,seen,wanted,first,n,i)
        low=[]
        rivals=defaultdict(list)
        def add(kind,b,c,f,n=1,i=0):
            selected=kind==goal and (kind=='finish' or f)
            a=s(kind,b,c,f,n,i)
            if selected:low.append(a)
            else:rivals[kind].append(a)
        add('finish',False,False,False)
        add('user',not flags[0],True,flags[0])
        if phase!='initial':
            for n,i in locations():
                add('order',True,True,False,n,i)
                if phase=='orders':
                    add('order',False,True,True,n,i)
                    if i>0:add('order',False,True,False,n,i)
                add('product',False,False,False,n,i)
                if phase in ('inventory','finish'):
                    add('product',True,True,False,n,i)
                if flags[2]:
                    add('product',False,True,True,n,i)
                    if i>0:add('product',False,True,False,n,i)
        margins={k:min(low)-max(z) for k,z in rivals.items()}
        records.append(dict(phase=phase,goal=goal,last=last,pending_order=flags[1],
                  pending_inventory=flags[2],winner_lower=min(low),margins_q24=margins,
                  minimum_margin_q24=min(margins.values()),unary_winner_signatures=len(low),
                  rival_signatures=sum(len(z) for z in rivals.values())))
    return records


if __name__=='__main__':
    db=catalog()
    models,_=freeze(splits()['train'],modules(),db,{profile(u):u for u in db['users']})
    locked=json.loads((D/'REPORT.json').read_bytes())['training']['models']
    result={}
    for name,model in models.items():
        check(model.info['head_sha256']==locked[name]['head_sha256'],'different ranking')
        records=bounds(model)
        result[name]=dict(strict_cases=sum(r['minimum_margin_q24']>0 for r in records),records=records)
    print(json.dumps(result,sort_keys=True,indent=2))
