"""Compare old Strict64 with dictionary, morphology and relation-field fallbacks. Offline only."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

import semantic_tree as data
import semantic_field as field
import semantic_native as native
import desktop_verify
from desktop_measure import baseline,changes,need,digest,status,hit,tree,hia_action

HERE=Path(__file__).resolve().parent
SLOTS={'Dictionary':(0,0,2048),'Morphology':(1,2,2368),'Relation':(2,2,2368),
       'LowThreshold':(2,2,2048),'NoStateVeto':(2,3,2368)}
MODELS=('Strict64',*SLOTS)


def source_guard(vm):
    baseline.check(vm)
    desktop_verify.check_sources()
    lock=(HERE/'SEMANTIC_FROZEN.sha256').read_bytes()
    for line in lock.decode().splitlines():
        pin,name=line.split('  ',1)
        need(Path(name).name==name and sha256((HERE/name).read_bytes()).hexdigest()==pin,
             'invalid semantic lock '+name)
    return sha256(lock).hexdigest()


def events(items,dictionary):
    result=[]
    for obs in items:
        need(set(obs)=={'q','nodes'} and len(obs['nodes'])<=64,'observation contract')
        q,nodes=obs['q'],obs['nodes']
        direct=[field.dictionary_row(q,node,dictionary) for node in nodes]
        lexical=[field.row(q,node,False) for node in nodes]
        semantic=[field.row(q,node,True) for node in nodes]
        need(not any(r[9] for r in lexical+semantic) and not any(any(r[10:]) for r in direct),
             'dictionary cross-feed')
        result.append((direct,lexical,semantic))
    return result


def gate(values,threshold):
    if not values:
        return -1
    index,scores=hia_action.choose([[x] for x in values],[1],threshold,1)
    need(scores==values and index==tree.pick(values,threshold),'HIA selection')
    return index


def predict(items,encoded,w,c):
    patterns=sorted({row for sample in encoded for batch in sample for row in batch})
    values,info=native.score(w,c,patterns)
    lookup=dict(zip(patterns,values,strict=True))
    gates={}
    uses=0
    def choose(scores,threshold):
        nonlocal uses
        if not scores:
            return -1
        uses+=1
        key=(tuple(scores),threshold)
        if key not in gates:
            gates[key]=gate(scores,threshold)
        return gates[key]
    out={k:[] for k in MODELS}
    counts=Counter()
    for obs,rows in zip(items,encoded,strict=True):
        nodes=obs['nodes']
        distinct=[[lookup[x] for x in group] for group in rows]
        strict=[s[1] for s in distinct[2]]
        need(all([s[1] for s in group]==strict for group in distinct),'baseline drift')
        ix=choose(strict,2048)
        blocked=any(n[3][0] for n in nodes)
        if ix>=0:
            counts['prior_proposal']+=1
        elif blocked:
            counts['preserved_title_stop']+=1
        else:
            counts['fallback_attempt']+=1
        proposals={'Strict64':ix}
        for k,(batch,col,threshold) in SLOTS.items():
            proposals[k]=ix if ix>=0 or blocked else choose([s[col] for s in distinct[batch]],threshold)
        for k,v in proposals.items():
            out[k].append(None if v<0 else [*nodes[v][2],None])
    info.update(candidates=sum(len(o['nodes']) for o in items),
                logical_event_uses=sum(len(batch) for sample in encoded for batch in sample),
                hia_uses=uses,hia_executions=len(gates),dispatch=counts,
                patterns_digest=digest(patterns))
    return out,info


def summarize(items,predictions,labels,seal):
    n=len(items)
    need(tuple(predictions)==MODELS and len(labels)==n and n>0 and
         all(len(v)==n for v in predictions.values()),'incomplete denominator')
    need(seal==digest([digest(items),predictions]),'changed predictions')
    results={name:[status(a,b,True) for a,(_,b) in zip(pred,labels,strict=True)]
             for name,pred in predictions.items()}
    reachable=[any(hit([*node[2],None],box,True) for node in item['nodes'])
               for item,(_,box) in zip(items,labels,strict=True)]
    def group(idx):
        p=sum(labels[i][1] is not None for i in idx)
        m=len(idx)-p
        ceiling=sum(reachable[i] for i in idx)
        models={}
        for name,out in results.items():
            ct=Counter(out[i] for i in idx)
            h,miss,wrong=ct['correct_action'],ct['missed_action'],ct['wrong_action']
            false,stop=ct['false_action'],ct['correct_reject']
            need(h+wrong+miss==p and false+stop==m and h<=ceiling,'invalid outcomes')
            models[name]=dict(hit=h,miss=miss,wrong=wrong,false_activation=false,stopped=stop,
                              correct=h+stop,unreachable=p-ceiling,reachable_failures=ceiling-h)
        return dict(n=len(idx),present=p,absent=m,centre_coverage=ceiling,models=models)
    return dict(all_cases=group(range(n)),
                by_kind={k:group([i for i,(kind,_) in enumerate(labels) if kind==k])
                         for k in sorted({row[0] for row in labels})},
                relation_vs={k:changes(results['Relation'],v) for k,v in results.items() if k!='Relation'},
                outcomes_digest=digest(results))


def evaluate(shard,items,selected,eligible,dictionary,meta,w,c,load_labels):
    expected={data.FIRST:[data.SECOND],data.SECOND:[data.FIRST],data.FRESH:[data.FIRST,data.SECOND]}
    need(meta['sources']==expected[shard] and meta['table_digest']==digest(dictionary),'dictionary provenance')
    encoded=events(items,dictionary)
    preds,info=predict(items,encoded,w,c)
    seal=digest([digest(items),preds])
    print('sealed',shard,len(items),seal,file=sys.stderr,flush=True)
    labels=load_labels()
    results=summarize(items,preds,labels,seal)
    need(len(selected)==len(items)==min(384,eligible),'different sample size')
    if shard!=data.FRESH:
        path=HERE/('desktop_seen.json' if shard==data.FIRST else 'desktop_fresh.json')
        previous=json.loads(path.read_bytes())
        need(digest(selected)==previous['selection'],'changed old sample')
        for name in ('all_cases',*results['by_kind']):
            old=previous['results'] if name=='all_cases' else previous['results']['by_kind']
            new=results if name=='all_cases' else results['by_kind']
            need(new[name]['models']['Strict64']==old[name]['models']['Strict64'],'old score drift')
    return dict(source=shard,eligible=eligible,selection=digest(selected),dictionary=meta,
                observations=digest(items),predictions=digest(preds),seal=seal,
                measurements=info,results=results)


def run(args):
    lock=source_guard(args.vm)
    w,c,model=native.write(args.weights)
    model['basis']=native.basis(w,c)
    panels=[]
    for name in ([data.FRESH] if args.fresh else [data.FIRST,data.SECOND]):
        old=[s for s in (data.FIRST,data.SECOND) if s!=name]
        dictionary,metadata=data.direct(args.root,old,args.download)
        items,selected,eligible=data.observations(args.root,name,args.download)
        panels.append(evaluate(name,items,selected,eligible,dictionary,metadata,w,c,
                              lambda:data.references(args.root,name,selected)))
    return dict(schema='hepta.research.functional.v1',lock=lock,revision=data.source.REVISION,
                rules=dict(Counter(r[0] for r in field.RULES)),relations_digest=digest(field.RULES),
                physical=model,panels=panels,device_actions=0,production_authority=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('root','vm','weights'):
        p.add_argument('--'+key,type=Path,required=True)
    p.add_argument('--fresh',action='store_true',help='Only after preregistration')
    p.add_argument('--download',action='store_true')
    print(json.dumps(run(p.parse_args()),sort_keys=True,indent=2,allow_nan=False))
