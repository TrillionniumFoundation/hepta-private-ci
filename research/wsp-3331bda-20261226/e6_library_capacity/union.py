"""Prove minimum sublibrary size for a finite, already constructed catalog."""
from source import *
from intervals import segment,pierce
from itertools import combinations
from smaller import check_gap

def catalog(tasks,whole=False):
    actors=[]
    table={}
    def add(name,x):
        actor,info=reload_actor(x)
        fingerprint=info['archive']
        if fingerprint in table:
            return
        table[fingerprint]=name
        actors.append((name,actor))
    for k in ((3,4,5,6) if whole else (5,6)):
        path=HERE/('readouts_'+str(k)+'.json')
        if not path.exists():
            continue
        for i,row in enumerate(read(path.name)):
            add('fit'+str(k)+'_'+str(i),np.frombuffer(bytes.fromhex(row['delta']),dtype='<f8').reshape(4,49))
    for i,row in enumerate(read('intervals.json')['hits']):
        add('shift'+str(i),common(F(row['d'])))
    bank=json.loads((ROOT/'e6_static_guard'/'bank.json').read_text())
    for name,group in bank['arms'].items():
        for v in group['offsets']:
            add(name+'_'+str(v),common(v))
    return actors

def choose_masks(masks,total):
    order=sorted(range(len(masks)),key=lambda i:int(masks[i]).bit_count())
    def visit(missing,budget):
        if not missing:
            return []
        if budget<=0:
            return None
        i=next(i for i in order if (missing>>i)&1)
        options=sorted((j for j in range(total) if (masks[i]>>j)&1),
                      key=lambda j:-served[j].bit_count())
        best=max((t&missing).bit_count() for t in served)
        if best*budget<missing.bit_count():
            return None
        for j in options:
            rest=visit(missing&~served[j],budget-1)
            if rest is not None:
                return [j]+rest
    served=[sum(1<<i for i,m in enumerate(masks) if (m>>j)&1) for j in range(total)]
    assert min(masks)>0
    for k in range(1,total+1):
        answer=visit((1<<len(masks))-1,k)
        if answer is not None:
            return answer
    raise AssertionError('not covered')

def study(tasks,whole=False):
    bank=catalog(tasks,whole)
    masks=[]
    for t in tasks:
        mask=0
        for i,(name,actor) in enumerate(bank):
            if physical(t.p,actor,t.tree) is not None and check_gap(t,actor)>=F(GAP):
                mask|=1<<i
        masks.append(mask)
    best=choose_masks(masks,len(bank))
    capacities={name:sum((m>>i)&1 for m in masks) for i,(name,_) in enumerate(bank)}
    return dict(size=len(bank),solution=[bank[j][0] for j in best],masks=[str(m) for m in masks],
                capacities=capacities,order=[k for k,a in bank],jobs=tag([t.key for t in tasks]))

if __name__=='__main__':
    tasks,_=data()
    d=study(tasks,len(sys.argv)>2)
    print(d['size'],d['solution'],d['capacities'],flush=True)
    print(record('catalog_all.json' if len(sys.argv)>2 else 'catalog.json',d,sys.argv[1]))
