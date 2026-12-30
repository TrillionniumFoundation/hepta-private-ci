"""Strict offline routing, span, recall and coverage checks against existing human annotations."""
from collections import Counter
from pathlib import Path
from hashlib import sha1
import json,sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from request_organ.organ import HERE,RequestOrgan,consume,require,TASKS,encode,sha256
from intent.weights import tokenize
from task_memory import SLOTS
ROOT=HERE.parent
MAP=json.loads((HERE/'MAPPING.json').read_bytes())
require(list(MAP)==list(TASKS))
for task,labels in MAP.items():
    require(set(labels.values())<=set(SLOTS[task]))


def digest(b):
    return sha256(b).hexdigest()


def verify():
    lock=(ROOT/'task_parse/LOCK.json').read_bytes()
    require(digest(lock)=='28e2c00ea9ce35035d9c8ea44fa60928f1c6530853dfd5bcd49068d7edb3fcf7')
    for k,v in json.loads(lock)['source_sha256'].items():
        require(digest((ROOT/k).read_bytes())==v)


def load(part,data):
    rows=[]
    for f in json.loads((ROOT/part/'SOURCES.json').read_bytes())['files']:
        b=(data/Path(f['path']).name).read_bytes()
        require(len(b)==f['size'] and sha1(b'blob %d\0'%len(b)+b).hexdigest()==f['sha'])
        raw=b.decode('utf-8-sig','surrogatepass').encode('utf-16-le','surrogatepass').decode('utf-16-le')
        src=json.loads(raw)
        name=Path(f['path']).parent.name
        require(list(src)==[name])
        for row in src[name]:
            text=''
            gold=[]
            unmatched=[]
            for z in row['data']:
                v=z['text']
                at=len(text)
                text+=v
                if 'entity' not in z:
                    continue
                entity=z['entity']
                if entity not in MAP[name]:
                    unmatched.append(entity)
                    continue
                start=at+len(v)-len(v.lstrip())
                end=at+len(v.rstrip())
                require(start<end)
                gold.append((name,MAP[name][entity],start,end))
            require(len(gold)==len(set(gold)))
            rows.append((text,name,set(gold),unmatched))
    return rows


def score(result,name,gold,unmatched):
    predicted={(result['task'],x['slot'],x['start'],x['end']) for x in result['spans']}
    correct=gold & predicted
    ok=(result['task']==name)
    joint=ok and predicted==gold and not result['review']
    return Counter(n=1,intent_correct=int(ok),mapped_gold=len(gold),predicted=len(predicted),matched=len(correct),
            intent_abstain=int(result['task'] is None),annotated_all=len(gold)+len(unmatched),
            any_reference=int(bool(gold)),unmapped=len(unmatched),requires_review=int(bool(result['review'])),
            exact_mapped=int(joint),exact_nonempty=int(joint and bool(gold)),
            exact_all=int(joint and not unmatched),exact_all_nonempty=int(joint and not unmatched and bool(gold)))


def summary(c):
    def frac(a,b):
        return a/b if b else None
    return {**dict(c),'precision':frac(c['matched'],c['predicted']),
        'recall':frac(c['matched'],c['mapped_gold']),
        'f1':frac(2*c['matched'],c['predicted']+c['mapped_gold'])}


def grade(data,full=None):
    verify()
    old=load('intent',data)
    if full is not None:
        skip={tuple(tokenize(row[0])) for row in old}
        rows=[row for row in load('intent_field',full) if tuple(tokenize(row[0])) not in skip]
        prefix=b'new-commands-v1\0'
        ref='RESULTS.json'
    else:
        rows=old
        prefix=b'hepta-intent-order-v1\0'
        ref='DEVELOPMENT.json'
    rows.sort(key=lambda row:digest(prefix+row[0].encode()))
    original=json.loads((ROOT/'intent_field'/ref).read_bytes())['stats']
    organ=RequestOrgan()
    sums={k:{t:Counter() for t in (*TASKS,'total')} for k in ('base','both','supplied_task')}
    calls=0
    record=sha256()
    indices=[]
    changes=Counter()
    missing=Counter()
    slots={}
    for text,t,gold,unmatched in rows:
        ids,n=organ.read(text)
        calls+=n
        chosen=[TASKS[i] if i>=0 else None for i in (ids[0],ids[-1])]
        out={k:consume(j,text) for k,j in zip(('base','both'),chosen,strict=True)}
        require(consume(chosen[1],text,'dict')==out['both'])
        record.update(encode(out['both'])+b'\n')
        indices.append(ids)
        out['supplied_task']=consume(t,text)
        evo={}
        for k,result in out.items():
            stats=score(result,t,gold,unmatched)
            evo[k]=stats
            sums[k]['total'].update(stats)
            sums[k][t].update(stats)
        for k in ['intent_correct','exact_mapped','exact_all','exact_all_nonempty']:
            delta=evo['both'][k]-evo['base'][k]
            changes[k+('_gain' if delta>0 else '_loss' if delta<0 else '_same')]+=1
        missing.update(t+'.'+key for key in unmatched)
        pred={(out['both']['task'],s['slot'],s['start'],s['end']) for s in out['both']['spans']}
        for k in gold | pred:
            label=k[0]+'.'+k[1]
            a=slots.setdefault(label,Counter())
            a.update(dict(mapped_gold=int(k in gold),predicted=int(k in pred),matched=int(k in pred and k in gold)))
    for i,k in enumerate(('base','reserve','screen','both')):
        require(digest(np.array(indices,dtype='i1')[:,i].tobytes())==
                original['outcomes']['hia48'][k]['prediction_digest'])
    require(calls==original['hia_calls'])
    return dict(rows=len(rows),versions={k:{s:summary(c) for s,c in v.items()} for k,v in sums.items()},
        changes=changes,unsupported_entities=missing,edited_by_slot={k:summary(v) for k,v in slots.items()},
        hia_calls=calls,dict_matches=len(rows),edited_report_digest=record.hexdigest(),
        mapping=digest((HERE/'MAPPING.json').read_bytes()),source='seen_full' if full else 'seen_validation',
        executed=False,authority='DENY_ALL')


if __name__=='__main__':
    print(json.dumps(grade(*map(Path,sys.argv[1:])),indent=1,sort_keys=True,allow_nan=False))
