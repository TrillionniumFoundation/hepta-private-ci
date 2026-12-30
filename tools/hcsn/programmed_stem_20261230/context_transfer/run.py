"""One external replay. Writes aggregate receipts only, refusing replacement."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import argparse
import sys

HERE=Path(__file__).resolve().parent
ENGINE=HERE.parent
sys.path.insert(0,str(ENGINE))
from context_transfer import model as M
from context_transfer import source as S
from context_transfer import score as R
from context_transfer.model import need


def encoded(data):
    return (json.dumps(data,sort_keys=True,allow_nan=False,separators=(',',':'))+'\n').encode()


def record(name,data,mode):
    raw=encoded(data)
    destination=HERE/(name+'.json')
    if mode=='collect' and not destination.exists():
        with destination.open('xb') as h:
            h.write(raw)
    need(destination.read_bytes()==raw)
    h=sha256(raw).hexdigest()
    print(name,len(raw),h,flush=True)
    return h


def verify(lock):
    raw=(HERE/'LOCK.json').read_bytes()
    need(sha256(raw).hexdigest()==lock)
    for name,digest in json.loads(raw)['sha256'].items():
        need(sha256((ENGINE/name).read_bytes()).hexdigest()==digest)
    M.pin()
    return lock


def preflight(data,lock,mode):
    verify(lock)
    old=M.control(data)
    return record('CONTROL',dict(lock=lock,**old),mode)


def infer(part,items,parents,old,seen):
    digest=sha256()
    inputs=sha256()
    count=Counter()
    coverage=set()
    hd,schema=S.load(items[0])
    inputs.update(encoded([items[0][0],hd]))
    valid={s['service_name']+'.'+i['name'] for s in schema for i in s['intents']}
    rows=[]
    for path,h,ids,values,skipped in S.batches(items[1:]):
        need(not (coverage&ids))
        coverage.update(ids)
        inputs.update(encoded([path,h]))
        count.update(skipped)
        for i,uid,text,f in values:
            need(f['service']+'.'+f['state']['active_intent'] in valid)
            key=M.key(text)
            if not key:
                count['empty_key']+=1
                continue
            if key in old:
                count['previously_seen']+=1
                continue
            if key in seen:
                count['duplicate']+=1
                continue
            seen.add(key)
            p=M.predict(text,parents)
            outputs={j:M.params(j,text) for j in sorted(set(p)) if j>=0}
            digest.update(encoded([path,i,p,outputs]))
            rows.append((text,f,p,outputs))
    need(len(coverage)==sum(count.values())+len(rows))
    return dict(partition=part,shards=len(items)-1,dialogues=len(coverage),excluded=count,
                n=len(rows),inputs=inputs.hexdigest(),decisions=digest.hexdigest()),rows


def run(data,lock,control,mode):
    verify(lock)
    raw=(HERE/'CONTROL.json').read_bytes()
    need(sha256(raw).hexdigest()==control)
    old=json.loads(raw)
    need(old['lock']==lock and old['decisions']==M.SPEC['decisions'] and old['replayed']==18808)
    seen=set()
    exclude=M.exclude(data)
    need(len(exclude)==old['excluded_keys'])
    summaries={}
    pending={}
    parents=M.A.compact()
    for split,items in S.manifest().items():
        summaries[split],pending[split]=infer(split,items,parents,exclude,seen)
        print(split,len(pending[split]),flush=True)
    verify(lock)
    decisions=record('DECISIONS',dict(lock=lock,control=control,panels=summaries,arms=M.NAMES,
                                     authority='DENY_ALL',executed=False),mode)
    reports={k:R.score(v) for k,v in pending.items()}
    verify(lock)
    record('RESULTS',dict(lock=lock,decisions=decisions,panels=reports,
                          authority='DENY_ALL',executed=False),mode)


if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('stage',choices=('check','test'))
    a.add_argument('data',type=Path)
    a.add_argument('--lock',required=True)
    a.add_argument('--control')
    a.add_argument('--collect',action='store_true')
    args=a.parse_args()
    mode='collect' if args.collect else 'verify'
    if args.stage=='check':
        preflight(args.data,args.lock,mode)
    else:
        need(args.control is not None)
        run(args.data,args.lock,args.control,mode)
