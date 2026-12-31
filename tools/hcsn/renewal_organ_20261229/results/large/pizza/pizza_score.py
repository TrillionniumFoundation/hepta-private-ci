"""Ordered comparisons of private nested outputs. No per-example artifacts."""
from pathlib import Path
from collections import Counter,defaultdict
import sys,json
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from pizza_fetch import get,sha
from pizza_dev import put,serial,src
INIT='53132c6a0f3867e8c76724e2f89cc060030f6b60980300858f8b1d366924e77e'


def tree(flat):
    if not isinstance(flat,str):return (),Counter()
    words=[];nodes=Counter();stack=[]
    for item in flat.split():
        if item.startswith('('):
            stack.append((item[1:],len(words)))
        elif item==')':
            if not stack:return (),Counter()
            name,left=stack.pop()
            nodes[name,left,len(words)]+=1
        elif not stack:return (),Counter()
        else:words.append(item)
    if stack or not nodes:return (),Counter()
    return tuple(words),nodes


def labels(split):
    return [json.loads(line)[split+'.TOP']for line in get('data/PIZZA_'+split+'.json').splitlines()]


def projections(split,rec):
    result={}
    for a,r in rec['arms'].items():
        data=(ROOT/'private'/(split+'_'+a+'.jsonl')).read_bytes()
        if sha(data)!=r['outputs']:raise ValueError('unsealed')
        result[a]=[json.loads(x)for x in data.splitlines()]
        if len(result[a])!=rec['n']:raise ValueError('count')
    return result


def counts(a,b):
    c=a&b
    return sum(a.values()),sum(b.values()),sum(c.values())


def report(pred,truth,text):
    groups=defaultdict(Counter)
    sums=defaultdict(Counter)
    exact=[]
    for p,t,x in zip(pred,truth,text,strict=True):
        u,a=tree(p);v,b=tree(t)
        sx=x.split()
        ok=isinstance(p,str)and p.split()==t.split()
        exact.append(int(ok))
        n=sum(m for (k,_,_),m in b.items()if k in ('PIZZAORDER','DRINKORDER'))
        kinds={k for k,_,_ in b}
        tags=['all','single'if n==1 else 'multiple','two'if n==2 else 'many'if n>2 else'single_or_none',
              'both'if {'PIZZAORDER','DRINKORDER'}<=kinds else 'drink'if 'DRINKORDER'in kinds else'pizza',
              'neg'if 'NOT'in kinds else'nonneg','complex'if 'COMPLEX_TOPPING'in kinds else'simple']
        if any('HALF'in k or k in ('LEFT','RIGHT')for k in kinds):tags.append('side')
        for key in set(tags):
            z=groups[key]
            z.update(n=1,valid=int(bool(a)),ref_valid=int(bool(b)),restore=int(list(u)==sx),
                     ref_restore=int(list(v)==sx),exact=int(ok),same_spans=int(a==b and u==v and bool(a)))
            pr,re,hit=counts(a,b)
            z.update(pred=pr,ref=re,hit=hit)
        for k in {name for name,_,_ in a+b}:
            pa=Counter({span:m for span,m in a.items()if span[0]==k})
            pb=Counter({span:m for span,m in b.items()if span[0]==k})
            count=counts(pa,pb)
            sums[k].update(pred=count[0],ref=count[1],hit=count[2],rows=int(bool(pb)))
    def finish(q):
        return {k:dict(z,f1=2*z['hit']/max(1,z['pred']+z['ref']))for k,z in q.items()}
    return dict(groups=finish(groups),labels=finish(sums)),exact


def evaluate(split,receipt):
    texts=src(split)
    if sha(serial(texts))!=receipt['projection']:raise ValueError('projection')
    outputs=projections(split,receipt)
    ref=labels(split)
    measures={};hits={}
    for k,v in outputs.items():measures[k],hits[k]=report(v,ref,texts)
    changes={}
    for a in hits:
        for b in hits:
            if a==b:continue
            changes[a+'/'+b]=dict(gain=sum(x>y for x,y in zip(hits[a],hits[b])),loss=sum(x<y for x,y in zip(hits[a],hits[b])))
    conflict=defaultdict(set)
    for x,t in zip(texts,ref):conflict[x].add(t)
    return dict(n=len(texts),unique=len(conflict),conflicted=sum(len(v)>1 for v in conflict.values()),results=measures,pairs=changes)


def stable(value):
    return (json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n').encode()


def develop(check):
    b=(ROOT/'pizza_initial.json').read_bytes()
    if sha(b)!=INIT:raise ValueError('initial seal')
    result=evaluate('dev',json.loads(b))
    print(put('pizza_development.json',stable(result),check))
    for k,v in result['results'].items():print(k,v['groups']['all'])
    print(result['results']['catalog']['labels'])


if __name__=='__main__':develop('--check'in sys.argv)
