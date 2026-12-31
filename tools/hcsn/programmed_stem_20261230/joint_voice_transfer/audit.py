"""Verify rows independently and tabulate paired changes. No recognition or audio dependencies."""
from pathlib import Path
from collections import Counter
import json,hashlib,re

HERE=Path(__file__).resolve().parent
DIGITS='zero one two three four five six seven eight nine'.split()
STATES=['wait','held','void','denied']


def must(condition):
    if not condition:
        raise ValueError('inconsistent evidence')


def distance(x,y):
    table=[[i+j for j in range(len(y)+1)] for i in range(len(x)+1)]
    for i in range(1,len(x)+1):
        for j in range(1,len(y)+1):
            table[i][j]=min(table[i][j-1]+1,table[i-1][j]+1,
                            table[i-1][j-1]+int(x[i-1]!=y[j-1]))
    return table[-1][-1]


def summary(ref,hyp):
    pairs={'to':'two','too':'two','for':'four','fore':'four','won':'one',
           'weight':'wait','ate':'eight'}
    keep=lambda seq:[x for x in seq if x in DIGITS]
    q=Counter()
    for target,heard in zip(ref,hyp,strict=True):
        r,h=target.split(),heard.split()
        q.update(dict(n=1,exact=int(target==heard),first=int(r[:1]==h[:1]),
                      digit_string=int(keep(r)==keep(h)),edits=distance(r,h),
                      tokens=len(r),empty=int(not h),
                      homophone_exact=int(r==[pairs.get(a,a) for a in h])))
    return q


def changed(ref,before,after):
    counts=[0]*4
    for r,a,b in zip(ref,before,after,strict=True):
        counts[2*int(a!=r)+int(b!=r)]+=1
    # both right / before only / after only / neither.
    return dict(outcomes=counts,changed=sum(a!=b for a,b in zip(before,after)),
                tokens_before=sum(len(a.split()) for a in before),
                tokens_after=sum(len(a.split()) for a in after))


def check(lane,record):
    ref=record['reference']
    primary=lane=='status'
    if primary:
        expected=[' '.join([s]+[DIGITS[int(c)] for c in str(n)])
                  for n in (0,6,10,23,34,55,67,89) for s in STATES]
    else:
        expected=[prefix+DIGITS[i]+' days' for i in (2,3,4,6,7,8,9) for prefix in ('','wait ')]
    must(expected==ref)
    items=record['items']
    names={'page','release','flow_sum'}|({'flow','compact'} if primary else set())
    must(set(items)==names)
    goal='flow_sum' if primary else 'release'
    splits={}
    group={}
    pairs={}
    for tag,r in items.items():
        must(r['voice']==tag and re.fullmatch('[0-9a-f]{64}',r['hash']))
        texts=r['texts']
        scores=r['scores']
        modes={'full'}
        if tag==goal:
            modes.add('light')
        if primary and tag in ('page','release','flow_sum'):
            modes.add('narrow')
        must(set(texts)==set(scores)==modes)
        for k,rows in texts.items():
            must(dict(summary(ref,rows))==scores[k])
            if k!='full':
                pairs[tag+'_full_to_'+k]=changed(ref,texts['full'],rows)
        full=texts['full']
        pairs['page_to_'+tag]=changed(ref,items['page']['texts']['full'],full)
        group[tag]=[ref[i] for i,t in enumerate(full) if ref[i]==t]
        parts=STATES if primary else ['digit_first','wait_first']
        splits[tag]={}
        for j,k in enumerate(parts):
            s=summary(ref[j::len(parts)],full[j::len(parts)])
            splits[tag][k]=[s['exact'],s['first'],s['digit_string'],s['n']]
    return dict(exact_references=group,transitions=pairs,full_split=splits)


def run():
    for manifest in ('LOCK.sha256','FREEZE.sha256'):
        for line in (HERE/manifest).read_text().splitlines():
            h,name=line.split()
            must(hashlib.sha256((HERE/name).read_bytes()).hexdigest()==h)
    results={lane:check(lane,json.loads((HERE/(lane.upper()+'.json')).read_bytes()))
             for lane in ('status','days')}
    status=json.loads((HERE/'STATUS.json').read_bytes())
    cold=json.loads((HERE/'DEFAULTS.json').read_bytes())['status_compact']
    s=summary(status['reference'],cold['texts']['full'])
    must(dict(s)==cold['scores']['full'])
    results['cold_compact']=dict(counts=s,versus_short_gaps=changed(status['reference'],
        status['items']['compact']['texts']['full'],cold['texts']['full']))
    return results


if __name__=='__main__':
    print(json.dumps(run(),indent=1,sort_keys=True))
