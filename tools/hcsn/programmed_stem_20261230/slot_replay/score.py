"""Retrospective exact label and character-level evaluation. Never write original requests."""
from collections import Counter
from pathlib import Path
import json,sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from slot_replay.app import HERE,Interpreter,TASKS,check,consume,LABELS
from request_organ.score import MAP,digest,tokenize,verify,ROOT
from request_organ.organ import consume as old
from hashlib import sha1,sha256

LOWER=str.maketrans('ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz')
MODES=('both','base','given','lower','projection','old_projection')


def samples(part,folder):
    rows=[]
    for f in json.loads((ROOT/part/'SOURCES.json').read_bytes())['files']:
        b=(folder/Path(f['path']).name).read_bytes()
        check(len(b)==f['size'] and sha1(b'blob %d\0'%len(b)+b).hexdigest()==f['sha'])
        j=json.loads(b.decode('utf-8-sig','surrogatepass').encode('utf-16-le','surrogatepass').decode('utf-16-le'))
        task=Path(f['path']).parent.name
        check([task]==list(j))
        for record in j[task]:
            text=''
            gold=[]
            for seg in record['data']:
                s=seg['text']
                a=len(text)
                text+=s
                if 'entity' in seg:
                    start=a+len(s)-len(s.lstrip())
                    end=a+len(s.rstrip())
                    check(start<end)
                    gold.append((task,seg['entity'],start,end))
            check(len(gold)==len(set(gold)))
            rows.append((text,task,set(gold)))
    return rows


def project(items):
    return {(t,MAP[t][k],i,j) for t,k,i,j in items if k in MAP[t]}


def measure(t,gold,result,text,proj=False):
    task=result['task']
    check(result['authority']=='DENY_ALL' and result['executed'] is False)
    got=set()
    for s in result['spans']:
        check(s['value']==text[s['start']:s['end']])
        got.add((task,s['slot'],s['start'],s['end']))
    check(len(got)==len(result['spans']))
    review=result['review']
    if proj:
        got=project(got)
        review=[k for k in review if k in MAP.get(task,{})]
    exact=t==task and got==gold and not review
    return dict(n=1,intent=int(task==t),annotated=len(gold),predicted=len(got),
         matched=len(got&gold),exact=int(exact),review=int(bool(review)),nonempty=int(exact and bool(gold)))


def summary(x):
    p,r,h=x['predicted'],x['annotated'],x['matched']
    return {**dict(x),'precision':h/p if p else None,'recall':h/r if r else None,'f1':2*h/(p+r) if p+r else None}


def run(valid,full=None):
    verify()
    model=Interpreter()
    rows=samples('intent',valid)
    if full:
        seen={tuple(tokenize(x)) for x,_,_ in rows}
        rows=[row for row in samples('intent_field',full) if tuple(tokenize(row[0])) not in seen]
    prefix=b'new-commands-v1\0' if full else b'hepta-intent-order-v1\0'
    rows.sort(key=lambda r:digest(prefix+r[0].encode()))
    oldref=json.loads((ROOT/'request_organ'/('FULL.json' if full else 'VALIDATION.json')).read_bytes())
    ref=json.loads((ROOT/'intent_field'/('RESULTS.json' if full else 'DEVELOPMENT.json')).read_bytes())['stats']
    counts={k:{t:Counter() for t in (*TASKS,'total')} for k in MODES}
    moved=Counter()
    unknown=Counter()
    repeated=0
    calls=0
    preds=[]
    h=sha256()
    for text,t,gold in rows:
        ids,n=model.route(text)
        calls+=n
        preds.append(ids)
        tb,tp=[TASKS[j] if j>=0 else None for j in (ids[0],ids[-1])]
        out=consume(tp,text)
        check(out==consume(tp,text,'dict'))
        h.update(json.dumps(out,sort_keys=True,separators=(',',':')).encode()+b'\n')
        lower=text.translate(LOWER)
        pred=dict(both=out,base=out if tb==tp else consume(tb,text),
              given=out if t==tp else consume(t,text),lower=consume(tp,lower),
              projection=out,old_projection=old(tp,text))
        repeated+=int(len(gold)>len({g[1] for g in gold}))
        unknown.update(t+'.'+s for _,s,_,_ in gold if s not in LABELS[t])
        perf={}
        for k,r in pred.items():
            subset=project(gold) if k.endswith('projection') else gold
            stats=measure(t,subset,r,lower if k=='lower' else text,proj=k=='projection')
            perf[k]=stats['exact']
            counts[k]['total'].update(stats)
            counts[k][t].update(stats)
        for left,right in [('old_projection','projection'),('base','both'),('both','lower')]:
            delta=perf[right]-perf[left]
            moved[left+'_to_'+right+('_gain' if delta>0 else '_loss' if delta<0 else '_same')]+=1
    for i,k in enumerate(('base','reserve','screen','both')):
        check(digest(np.array(preds,dtype='i1')[:,i].tobytes())==ref['outcomes']['hia48'][k]['prediction_digest'])
    check(oldref['versions']['both']['total']['exact_mapped']==counts['old_projection']['total']['exact'])
    check(oldref['versions']['both']['total']['annotated_all']==counts['both']['total']['annotated'])
    check(calls==oldref['hia_calls'])
    return dict(rows=len(rows),results={k:{t:summary(c) for t,c in v.items()} for k,v in counts.items()},
        previous_looser_exact=oldref['versions']['both']['total']['exact_all'],unknown=unknown,
        multiple_occurrences=repeated,hias=calls,dict_replays=len(rows),edited_digest=h.hexdigest(),
        comparisons=moved,authority='DENY_ALL',executed=False)


if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=1,allow_nan=False))
