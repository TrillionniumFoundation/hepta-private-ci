from collections import Counter
from hashlib import sha1,sha256
import json
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from cross_intent.scope import MAP,SELECTED,predict,scope,tokenize
from intent_field.evaluate import full
from intent.evaluate import read


def grade(gold,guess):
    perf={}
    for k in [*SELECTED,'rest','oos']:
        counts=Counter(p or 'refuse' for y,p in zip(gold,guess,strict=True) if y==k)
        perf[k]=dict(n=sum(counts.values()),outcomes=counts,
              correct=counts[k] if k in SELECTED else counts['refuse'])
    correct=sum(perf[k]['correct'] for k in SELECTED)
    first=sum(perf[k]['correct'] for k in SELECTED[:3])
    abstain=sum(perf[k]['outcomes']['refuse'] for k in SELECTED)
    return dict(crosswalk=perf,correct_first_three=first,correct=correct,abstain=abstain,
             wrong_positive=120-correct-abstain,accepted_rest=4380-perf['rest']['correct'],
             accepted_oos=1000-perf['oos']['correct'],macro=sum(v['correct']/v['n'] for v in perf.values())/6,
             digest=sha256(json.dumps(guess,separators=(',',':')).encode()).hexdigest())


def evaluate(folder,valid,large):
    assets={}
    for row in json.loads((HERE/'SOURCES.json').read_bytes())['files']:
        b=(folder/Path(row['path']).name).read_bytes()
        if len(b)!=row['size'] or sha1(b'blob %d\0'%len(b)+b).hexdigest()!=row['sha']:
            raise ValueError('source mismatch')
        assets[Path(row['path']).name]=json.loads(b)
    source=assets['data_full.json']
    inside=source['test']
    outside=source['oos_test']
    labels={k for g in assets['domains.json'].values() for k in g}
    if not (len(labels)==150 and set(MAP)<=labels and Counter(k for x,k in inside)=={k:30 for k in labels}
            and len(outside)==1000 and all(v=='oos' for u,v in outside)):
        raise ValueError('unexpected split')
    old=set(tuple(tokenize(s)) for s,j in read(valid)[0]+full(large))
    rows=inside+outside
    keys=Counter()
    pred={}
    n=0
    nn=0
    for s,_ in rows:
        result,calls,hit=predict(s)
        n+=calls
        nn+=int(hit)
        for key,two in result.items():
            for i,item in enumerate(two):
                pred.setdefault(key+('_gate' if i else ''),[]).append(item)
        yes=[k for k,(obj,act,no) in scope(s).items() if obj and act and not no]
        pred.setdefault('gate_only',[]).append(yes[0] if len(yes)==1 else None)
        keys[tuple(tokenize(s))]+=1
    target=[MAP.get(k,'rest') for s,k in inside]+['oos']*len(outside)
    results={k:grade(target,p) for k,p in pred.items()}
    a,b,c=[results[k] for k in ('hia48','hia48_gate','gate_only')]
    return dict(n=len(rows),overlaps=sum(keys[k] for k in old),distinct=len(keys),hits=nn,
            calls=n,results=results,authority='DENY_ALL',executed=False,
            passed=bool(b['accepted_oos']<a['accepted_oos'] and b['accepted_rest']<a['accepted_rest']
                       and 10*b['correct']>=9*a['correct'] and b['macro']>c['macro']))

if __name__=='__main__':
    print(json.dumps(evaluate(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
