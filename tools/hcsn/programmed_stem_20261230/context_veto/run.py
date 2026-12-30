"""Verify previous receipts, freeze current predictions, then score."""
from collections import Counter,defaultdict
from hashlib import sha256
from pathlib import Path
import argparse,json,sys
import numpy as np

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from context_veto import model as V
from context_veto import dev
from context_transfer import later as L
from context_transfer import model as M
from context_transfer import score
from context_transfer.run import encoded
from context_transfer.model import need

SECOND='e5683b069923422b140d4c0417608211a0fdd25eeee62ce98be34756e31ab965'


def save(name,v,mode):
    raw=encoded(v)
    path=ROOT/(name+'.json')
    if mode=='collect' and not path.exists():
        with path.open('xb') as file:
            file.write(raw)
    need(path.read_bytes()==raw)
    digest=sha256(raw).hexdigest()
    print(name,len(raw),digest,flush=True)
    return digest


def evaluate(raw):
    rows=[]
    digest=sha256()
    for text,frame,p,out in raw:
        choices,features=V.evaluate(text,p)
        row=[choices[k] for k in V.ARMS]
        need(all(j==-1 or j in p for j in row))
        need(choices['veto'] in (-1,choices['child']))
        if choices['veto']!=choices['child']:
            need(choices['compensation']==-1 and choices['child']!=-1)
        if choices['compensation']!=choices['veto']:
            need(choices['child']==-1 and choices['compact'] in (0,1,2,6))
        digest.update(encoded([row,features]))
        rows.append((text,frame,out,row,features))
    return digest.hexdigest(),rows


def summarize(rows,old=None):
    y,tags=[],[]
    labels=list(M.LABELS)
    marks=Counter()
    groups=defaultdict(Counter)
    explicit=Counter()
    for i,(text,f,out,values,features) in enumerate(rows):
        marks.update(features)
        if old is not None:
            t,tag=old[0][i]
            y.append(t)
            tags.append(tag)
            continue
        name=f['service']+'.'+f['state']['active_intent']
        truth=M.SPEC['actions'].get(name,-1)
        y.append(truth)
        tags.append(name)
        key=L.group(name)
        g=groups[key]
        g['n']+=1
        gold=score.tagged(text,f) if truth>=0 else set()
        if gold:
            explicit['n']+=1
        for arm,guess in zip(V.ARMS,values,strict=True):
            if arm in ('compact','field','child','veto','compensation'):
                if truth<0:
                    g[arm+'_false']+=int(guess>=0)
                else:
                    g[arm+'_correct']+=int(guess==truth)
            if gold:
                explicit[arm]+=int(guess==truth and set(out[guess][0])==gold)
    truth=np.array(y,dtype='i1')
    matrix=np.array([r[3] for r in rows],dtype='i1').T
    if old is not None and old[1] is not None:
        labels=['alarm','calendar_or_reminder','weather']
        matrix=matrix//3
    pred=dict(zip(V.ARMS,matrix,strict=True))
    analyze=lambda x,b:M.A.metrics(truth,pred[x],pred[b],labels,tags)
    stats={a:analyze(a,'child') for a in V.ARMS}
    primary={k:analyze('compensation',k) for k in ('compact','field','veto')}
    return dict(n=len(rows),labels=labels+['reject'],support=[int((truth==k).sum()) for k in [*range(len(labels)),-1]],
                relative_child=stats,primary_vs=primary,evidence=marks,groups=groups,exact_explicit=explicit)


def earlier(folder,parents):
    for name,rows,scope in M.A.panels(folder):
        raw=[(s,None,M.predict(s,parents),None) for _,s,_ in rows]
        h,out=evaluate(raw)
        mapping=scope or {label:k for k,label in enumerate(M.LABELS)}
        old=[(mapping.get(t,-1),t) for _,_,t in rows]
        for i,k in enumerate(M.NAMES):
            table=bytes((r[2][i]//(3 if scope else 1))%256 for r in raw)
            need(sha256(table).hexdigest()==M.SPEC['decisions'][name][k])
        yield name,h,summarize(out,(old,scope))


def run(folder,pin,mode):
    need(V.verify()==pin)
    L.check(SECOND)
    known,other,excluded,parents=L.source_rows(folder)
    d,later=L.propose(other,excluded,parents)
    old=L.R.record('SECOND_DECISIONS',dict(lock=SECOND,arms=M.NAMES,panels=d,
                                           authority='DENY_ALL',executed=False),'verify')
    need(old=='3c215b13d9f8963cf4fbc153ebac34f4dc80921b46807ab1d6774f5faf29c433')
    del other
    hashes={}
    metrics={}
    for name,h,stat in earlier(folder,parents):
        hashes[name]=h
        metrics[name]=stat
    for name,raw in {**known,**later}.items():
        h,rows=evaluate(raw)
        hashes[name]=h
        metrics[name]=summarize(rows)
    need(V.verify()==pin)
    old_digest=save('KNOWN',dict(lock=pin,arms=V.ARMS,decisions=hashes,panels=metrics,
                                 authority='DENY_ALL',executed=False),mode)
    # Open the previously unused split only after the old decisions are bound.
    hidden,source=dev.panel(excluded,parents)
    digest,rows=evaluate(hidden)
    need(V.verify()==pin)
    test_digest=save('DEV_DECISIONS',dict(lock=pin,previous=old_digest,source=source,
                                         decisions=digest,authority='DENY_ALL',executed=False),mode)
    result=summarize(rows)
    save('DEV_RESULTS',dict(lock=pin,previous=old_digest,receipt=test_digest,
                            panel=result,authority='DENY_ALL',executed=False),mode)
    for name,p in {**metrics,'dev':result}.items():
        totals=p['relative_child']
        print(name,p['n'],[(k,totals[k]['known_correct'],totals[k]['external_accepted'])
                           for k in ('compact','child','veto','compensation')],
              'explicit',p['exact_explicit'].get('compensation'),flush=True)


if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('data',type=Path)
    a.add_argument('--lock',required=True)
    a.add_argument('--collect',action='store_true')
    args=a.parse_args()
    run(args.data,args.lock,'collect' if args.collect else 'verify')
