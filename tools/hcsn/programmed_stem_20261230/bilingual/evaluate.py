"""Grade after inference. The frozen cell never receives row id, locale or label."""
from collections import Counter
from pathlib import Path
from hashlib import sha256
import json,gzip,sys
import numpy as np
if __package__:
    from .cell import compare,LABELS,ARMS,HERE
    from .split import LANG
else:
    from cell import compare,LABELS,ARMS,HERE
    from split import LANG


def fail_if(bad):
    if bad:
        raise ValueError('invalid source or replay')


def load(path):
    raw=gzip.decompress(path.read_bytes())
    fail_if(sha256(raw).hexdigest()!=json.loads((HERE/'SOURCE.json').read_bytes())['view'])
    return json.loads(raw)


def grade(pred,gold):
    cm=np.zeros((8,8),int)
    np.add.at(cm,(gold,pred),1)
    support=cm.sum(1)
    fail_if((support==0).any())
    exact=int(np.trace(cm[:7,:7]))
    n=int(support[:7].sum())
    bad=int(cm[7,:7].sum())
    wrong=n-exact-int(cm[:7,7].sum())
    refuse=int(cm[:7,7].sum())
    return dict(n=n,negative=int(support[-1]),correct=exact,wrong=wrong,missed=refuse,
        false_positive=bad,macro=float(np.mean(np.diag(cm)/support)),
        digest=sha256(np.array(pred,dtype='i1').tobytes()).hexdigest(),cm=cm.tolist())


def evaluate(data):
    res={}
    for loc in LANG:
        rows=data[loc]
        p={a:[] for a in ARMS}
        total=Counter()
        for _,s,_ in rows:
            result,stats=compare(s)
            total.update(stats)
            for a in ARMS:
                p[a].append(result[a])
        g=[LABELS.index(t) if t in LABELS else -1 for _,_,t in rows]
        pairs={i:(y,q) for (i,s,y),q in zip(rows,p['hia48'],strict=True)}
        fail_if(len(pairs)!=len(rows))
        res[loc]=dict(n=len(rows),stats=total,unique=len({s for _,s,_ in rows}),
                      all_labels=len({y for _,s,y in rows}),outcomes={a:grade(p[a],g) for a in ARMS})
        r=res[loc]['outcomes']
        h=r['hia48']
        res[loc]['criteria']=dict(coverage=10*h['correct']>=7*h['n'],
             rejection=100*h['false_positive']<=h['negative'],
             advantage=h['macro']>max(r[a]['macro'] for a in ('flat','peak','sum','transformer','no_theta')))
        if loc==LANG[0]:
            ref=pairs
    shared=set(ref)&set(pairs)
    same=[i for i in shared if ref[i][0]==pairs[i][0]]
    positive=[i for i in same if pairs[i][0] in LABELS]
    same_call=sum(ref[i][1]==pairs[i][1] for i in positive)
    paired=Counter()
    for i in positive:
        k=LABELS.index(pairs[i][0])
        paired['both' if ref[i][1]==k==pairs[i][1] else 'en' if ref[i][1]==k else
               'zh' if pairs[i][1]==k else 'neither']+=1
    return dict(order=[*LABELS,'unsupported_or_rejected'],language=res,
          pairing=dict(overlap=len(shared),same_label=len(same),positive=len(positive),
               same_prediction=same_call,joint_correct=paired),
          passed=all(all(x['criteria'].values()) for x in res.values()),
          authority='DENY_ALL',executed=False)


if __name__=='__main__':
    print(json.dumps(evaluate(load(Path(sys.argv[1]))),sort_keys=True,indent=1))
