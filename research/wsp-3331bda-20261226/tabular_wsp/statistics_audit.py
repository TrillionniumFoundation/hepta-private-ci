"""Published point scores only. No upstream method calls."""
from itertools import product
import json
import numpy as np
from scipy.stats import rankdata
import data
from data import check

PAIRS=[
 ('wsp','wsp_blind'),('wsp','tabpfn_v2'),('wsp','random_forest'),
 ('llm_direct','llm_direct_blind'),('llm_direct','wsp@sub'),
 ('llm_direct','tabpfn@sub'),('llm_direct_blind','tabpfn@sub_blind'),
 ('featllm','featllm_blind'),('featllm','wsp'),('featllm','tabpfn_v2'),
 ('llm_direct','featllm@sub'),('distill_lr@rest','wsp@rest'),
 ('distill_lr@rest','tabpfn_v2@rest'),('distill_lr@rest','featllm@rest')]

def receipt():
    out={}
    p=data.ROOT/'bench/results/results.jsonl'
    for line in p.read_text().splitlines():
        row=json.loads(line)
        if row['suite']!='fresh':
            continue
        key=(row['dataset'],row['split'],row['method'])
        check(key not in out,'dup')
        out[key]=row
    check(len(out)==1540,'rows')
    return out

def signed_rank(v):
    x=np.array(v)
    x=x[x!=0]
    check(0<len(x)<=10,'signed rank size')
    w=rankdata(np.abs(x))
    observed=abs(np.sign(x)@w)
    values=np.array(list(product([-1.,1.],repeat=len(x))))@w
    return float(np.mean(np.abs(values)>=observed))

def pair(v):
    d=np.array(v)
    return dict(delta=float(d.mean()),median=float(np.median(d)),
                wins=int(sum(d>0)),n=len(d),two_sided=signed_rank(v))

def holm(p):
    s=np.argsort(p)
    ordered=np.maximum.accumulate(np.array(p)[s]*np.arange(len(s),0,-1))
    return np.minimum(1.,ordered[np.argsort(s)])

def summary(allrows):
    def score(task,m):
        ds=data.name(task,m.endswith('_blind'))
        m=m.removesuffix('_blind')
        n=3 if '@' in m or m=='llm_direct' else 5
        return np.mean([allrows[ds,i,m]['roc_auc'] for i in range(n)])
    report=[]
    for a,b in PAIRS:
        d=[score(task,a)-score(task,b) for task in data.STUDY]
        report.append(dict(a=a,b=b,**pair(d)))
    for item,z in zip(report,holm([v['two_sided'] for v in report])):
        item['holm']=float(z)
    return report

if __name__=='__main__':
    data.chain()
    print(json.dumps(summary(receipt()),indent=2,sort_keys=True))
