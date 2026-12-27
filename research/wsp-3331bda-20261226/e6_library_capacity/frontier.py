"""Exhaust independent libraries of one through four pieces from the enlarged list."""
from source import *
from union import catalog,choose_masks
from supported import supported_gap,prune_zero
from smaller import check_gap
from itertools import combinations

def index(tasks):
    bank=catalog(tasks)
    for name,rows in [('partial',read('partial.json')['bank']),('supported',read('supported_4.json'))]:
        for i,r in enumerate(rows):
            d=np.frombuffer(bytes.fromhex(r['delta']),dtype='<f8').reshape(4,49)
            actor,receipt=reload_actor(d)
            assert receipt==r['archive']
            bank.append((name+'_'+str(i),actor))
    return bank

def frontier(masks,n):
    sets=[sum(1<<i for i,m in enumerate(masks) if m>>j&1) for j in range(n)]
    out=[]
    for k in range(1,5):
        win=-1
        choices=None
        tested=0
        count=0
        for g in combinations(range(n),k):
            value=0
            tested+=1
            for i in g:
                value|=sets[i]
            rank=value.bit_count()
            if rank>win:
                choices=g
                count=0
                win=rank
            if rank==win:
                count+=1
        out.append(dict(size=k,best=win,number=count,example=list(choices),tested=tested))
    return out

def study(tasks,bank,supported):
    raw=read('catalog.json')
    positive,counts,ids=prune_zero(tasks)
    tab={t.key:t for t in positive}
    masks=[]
    for i,t in enumerate(tasks):
        if supported and t.key not in tab:
            continue
        alt=tab[t.key] if supported else t
        mask=0
        for j,(name,a) in enumerate(bank):
            if not supported and j<raw['size']:
                assert name==raw['order'][j]
                valid=(int(raw['masks'][i])>>j)&1
            else:
                gap=supported_gap(alt,a) if supported else physical(t.p,a,t.tree)
                valid=gap is not None and check_gap(alt,a)>=F(GAP)
            if valid:
                mask|=1<<j
        masks.append(mask)
    return dict(n=len(masks),masks=[str(m) for m in masks],answer=choose_masks(masks,len(bank)),
                frontier=frontier(masks,len(bank)))

if __name__=='__main__':
    tasks,_=data()
    bank=index(tasks)
    out=dict(order=[name for name,actor in bank])
    for label in ('full','supported'):
        out[label]=study(tasks,bank,label=='supported')
        print(label,out[label]['answer'],out[label]['frontier'],flush=True)
    print(record('frontier.json',out,sys.argv[1]))
