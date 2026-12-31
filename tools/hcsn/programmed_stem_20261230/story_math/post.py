"""After initial scoring: identify simple matching expressions and group sensitivity."""
import sys,json,ast
from pathlib import Path
import numpy as np
from collections import Counter,defaultdict
from decimal import Decimal
sys.path.insert(0,str(Path(__file__).resolve().parent))
from split import h,pack,normalize,capture,divide
def atom(x):
    if type(x)!=ast.Constant or type(x.value) not in [float,int] or int(x.value)!=x.value:raise ValueError
    return int(x.value)
def same(command,expr):
    try:
        s=ast.parse(expr.strip(),mode='eval').body
        if type(s)!=ast.BinOp:return 'composite_or_literal'
        a,b=atom(s.left),atom(s.right)
    except (ValueError,SyntaxError):return 'composite_or_literal'
    op,x,y=command
    u,v=sorted([int(x),int(y)],reverse=True)
    if sorted([a,b],reverse=True)!=[u,v]:return 'other_operands'
    if op!={ast.Add:'add',ast.Sub:'diff',ast.Mult:'mul',ast.Div:'div'}.get(type(s.op)):return 'other_operation'
    if op in ['div','diff'] and (a,b)!=(u,v):return 'other_direction'
    return 'compatible'
def main(raw,pred):
    seal=json.loads(Path(__file__).with_name('HELD.json').read_bytes())
    assert h(pred.read_bytes())==seal['sealed']
    texts=capture(raw);split=divide(texts)
    dev={normalize(b) for (b,q),s in zip(texts,split) if s=='dev'}
    held=[x for x,s in zip(json.loads(raw.read_bytes()),split) if s=='hold']
    decisions=json.loads(pred.read_bytes())['events']
    groups=defaultdict(list);counts=Counter();qdup=0;equal=Counter()
    dq={normalize(q) for (b,q),s in zip(texts,split) if s=='dev'}
    for truth,row in zip(held,decisions,strict=True):
        key=normalize(truth['Body'])
        assert key not in dev
        qdup+=normalize(truth['Question']) in dq
        def score(k):
            a=row[k]['answer']
            return 0 if a is None else 1 if Decimal(a)==Decimal(str(truth['Answer'])) else -4
        groups[key].append([score('guard'),score('broad')])
        if score('guard')!=0:
            v=same(row['guard']['command'],truth['Equation'])
            counts[v+('_correct' if score('guard')==1 else '_wrong')]+=1
        for k in ['flat','reset','broad','bind','weights']:
            equal[k]+=row[k]['answer']==row['guard']['answer']
    ar=np.array([[len(v),*np.sum(v,axis=0)] for v in groups.values()])
    rng=np.random.Generator(np.random.PCG64(1209466))
    samples=[]
    for _ in range(100):
        index=rng.integers(0,len(ar),(100,len(ar)))
        n,a,b=ar[index].sum(axis=1).T
        samples.extend(zip(a/n,(a-b)/n,strict=True))
    rates=np.quantile(samples,[.025,.5,.975],axis=0).round(9).tolist()
    print(json.dumps(dict(events=len(held),groups=len(ar),max_group=int(max(ar[:,0])),
        repeated_question_template=qdup,answered=counts,identical_answer=dict(equal),
        group_positive=int((ar[:,1]>0).sum()),group_negative=int((ar[:,1]<0).sum()),
        cluster_percentiles_guard_and_delta=rates),indent=1,sort_keys=True))
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    main(*map(Path,sys.argv[1:]))
