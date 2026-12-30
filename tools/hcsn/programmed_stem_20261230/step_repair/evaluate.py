"""Read already-scored test as a diagnostic, then the untouched high-order validation subset."""
from hashlib import sha256
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from urllib.request import urlopen
from model import HERE,P,ARMS,BITS,query,vocab,need,proposals,trial,Local
from source import INDEX,ROOT,TEST,verify
import sys,json

FRESH=tuple(f'{mode}/qa{i}_valid.json' for mode in ('clean','noise') for i in range(4,11))


def get(k):
    need(k in FRESH)
    name=ROOT/k
    if name.exists():verify(k,name.read_bytes())
    else:
        name.parent.mkdir(parents=True,exist_ok=True)
        url='https://raw.githubusercontent.com/'+INDEX['repo']+'/'+INDEX['commit']+'/Dataset/CompleteVersion/'+k
        with urlopen(url,timeout=90) as f:b=verify(k,f.read(INDEX['files'][k][1]+1))
        with name.open('xb') as f:f.write(b)
    return k


def one(k,roles):
    need(k in TEST+FRESH)
    b=verify(k,(ROOT/k).read_bytes())
    records=list(json.loads(b).values())
    answers=[]
    masks=Counter()
    activity=Counter()
    for r in records:
        e=proposals(r['story'],roles)
        q=query(r['question'])
        a,m=trial(e,q)
        if a['strict']=='conflict':
            masks[m['mask']]+=1
            activity['max_attempts']=max(activity['max_attempts'],m['attempts'])
            activity['max_paths']=max(activity['max_paths'],m['walks'])
            activity['budget']+=m['budget']
            activity['steps']+=m['attempts']
            v=Local(e)
            need(v.ask(q)==a['unanimous'])
            need(v.ask(q)==a['unanimous'])
            if a['unanimous'] in BITS:
                activity['local_writes']+=1
                need(v.ask(q[::-1])==trial(e,q[::-1])[0]['unanimous'])
        answers.append(a)
    digest=sha256(json.dumps(answers,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    labels=[r['label'] for r in records]
    need(set(labels)<=set(BITS))
    stats={}
    for arm in ARMS:
        right=wrong=extra=errors=0
        for a,y in zip(answers,labels,strict=True):
            hit=a[arm]==y
            err=a[arm] in BITS and a[arm]!=y
            right+=hit
            wrong+=err
            if a[arm]!=a['strict']:
                need(a['strict']=='conflict' and a[arm] in BITS)
                extra+=hit
                errors+=err
        stats[arm]=dict(correct=right,wrong=wrong,new_correct=extra,new_wrong=errors,refused=len(records)-right-wrong)
    return dict(file=k,sha256=sha256(b).hexdigest(),n=len(records),predictions=digest,arms=stats,
                masks=dict(masks),activity=dict(activity))


def run(mode):
    raw=(HERE/'LOCK.json').read_bytes()
    for k,h in json.loads(raw).items():need(sha256((HERE/k).read_bytes()).hexdigest()==h)
    for k,h in json.loads((P/'LOCK.json').read_bytes()).items():need(sha256((P/k).read_bytes()).hexdigest()==h)
    if mode=='fetch':
        with ThreadPoolExecutor(3) as pool:
            for k in pool.map(get,FRESH):print(k,flush=True)
        return
    cases={'replay':TEST,'fresh':FRESH}[mode]
    roles,details=vocab()
    output=[one(k,roles['hia48']) for k in cases]
    if mode=='replay':
        prior=json.loads((P/'TEST.json').read_bytes())
        for r,previous in zip(output,prior['reports'],strict=True):
            base=previous['arms']['hia48']
            need(r['file']==previous['file'] and r['arms']['strict']['correct']==base['correct'])
            need(r['arms']['strict']['refused']==base['refused'] and sum(r['masks'].values())==base['causes'].get('conflict',0))
    print(json.dumps(dict(lock=sha256(raw).hexdigest(),mode=mode,results=output,
        clock=details,external_actions=0),indent=1,sort_keys=True))


if __name__=='__main__':run(sys.argv[1])
