"""Paired rank-before-veto trial on fixed desktop candidates. No actions are executed."""
import argparse
from collections import Counter
import gzip
from hashlib import sha1,sha256
import json
from pathlib import Path
import sys
import tarfile
import urllib.request

from semantic_trial import data,native,need,field,gate,digest,hit,status,changes,source_guard
from semantic_refusal import checked
from semantic_verify import LOCK,CHILD

HERE=Path(__file__).resolve().parent
PREVIOUS=data.FRESH
NEW='20261118T053025-0008'
PINS={NEW+'.jsonl':(9824112,'git_blob','394db629cc80eff939d6bc3abd0134f8e3c52498'),
      NEW+'.a11y.tar':(11509760,'sha256','a96be61db7448edf3955747dd3670d9eabc8aa10780349fc95885b175d1763d2')}
MODELS=('Strict64','Relation','NoStateVeto','PointerVeto')
OLD_REPORT='semantic_fresh.json'


def source(root,name,download):
    size,kind,pin=PINS[name]
    def check(buf):
        code=sha1(b'blob '+str(len(buf)).encode()+b'\0'+buf).hexdigest() if kind=='git_blob' else sha256(buf).hexdigest()
        need(len(buf)==size and code==pin,'bad source '+name)
    path=root/name
    if download and not path.exists():
        root.mkdir(exist_ok=True,parents=True)
        with urllib.request.urlopen(data.source.URL+name,timeout=120) as f:
            buf=f.read(size+1)
        check(buf)
        with path.open('xb') as f:
            f.write(buf)
    check(path.read_bytes())
    return path


def observations(root,download):
    seen=set()
    for shard in (data.source.DEV,data.FIRST,data.SECOND,PREVIOUS):
        with data.read(root,shard+'.jsonl',download).open('rb') as f:
            seen.update(json.loads(line)['meta']['dhash'] for line in f)
    records=source(root,NEW+'.jsonl',download)
    archive=source(root,NEW+'.a11y.tar',download)
    selected,eligible=data.source.index(records,seen)
    positions=dict(selected)
    out={}
    with records.open('rb') as f,tarfile.open(archive,'r:') as a:
        for i,line in enumerate(f):
            if i not in positions:
                continue
            raw=json.loads(line)
            w,h,ref=data.source.columns(raw)
            path,member=ref.split(':',1)
            need(path==archive.name,'archive mismatch')
            with a.extractfile(member) as f0:
                ui=json.loads(gzip.decompress(f0.read()))
            q=raw['questions'][positions[i]]['text']
            out[i]=data.aligned(ui,w,h,q,raw['meta']['scale'])
    return [out[i] for i,j in selected],selected,eligible


def references(root,selected):
    positions=dict(selected)
    labels={}
    with source(root,NEW+'.jsonl',False).open('rb') as f:
        for i,line in enumerate(f):
            if i in positions:
                q=json.loads(line)['questions'][positions[i]]
                need(type(q['present']) is bool and q['present']==(q['box'] is not None),'annotation')
                labels[i]=(q['kind'],q['box'])
    return [labels[i] for i,j in selected]


def predict(items,w,c):
    inputs=[]
    for obs in items:
        need(set(obs)=={'q','nodes'} and len(obs['nodes'])<=64,'observation contract')
        inputs.append([field.row(obs['q'],n,True) for n in obs['nodes']])
    keys=sorted({row for rows in inputs for row in rows})
    values,info=native.score(w,c,keys)
    lookup=dict(zip(keys,values,strict=True))
    gates={}
    calls=0
    def choose(scores,min_score):
        nonlocal calls
        if not scores:
            return -1
        calls+=1
        key=tuple(scores),min_score
        if key not in gates:
            gates[key]=gate(scores,min_score)
        return gates[key]
    predictions={k:[] for k in MODELS}
    traces=[]
    for obs,rows in zip(items,inputs,strict=True):
        nodes=obs['nodes']
        columns=[[lookup[r][i] for r in rows] for i in range(1,4)]
        strict,masked,raw=columns
        state=[r[8] for r in rows]
        ix=choose(strict,2048)
        trace={'route':'preserved_title_stop' if ix<0 else 'prior_proposal'}
        if ix<0 and not any(n[3][0] for n in nodes):
            prior,pointer,proposed=checked(raw,masked,state,choose)
            trace={'route':'fallback'}
            if prior>=0 and proposed<0:
                need(pointer<0 or state[pointer]==1,'unexplained withdrawal')
                trace.update(reason='tie' if pointer<0 else 'disabled_pointer',
                             former=dict(score=raw[prior],role=nodes[prior][1],blocked=state[prior]),
                             best=max(raw),best_multiplicity=raw.count(max(raw)))
                if pointer>=0:
                    trace['raw_top']=dict(role=nodes[pointer][1],enabled=rows[pointer][5],sensitive=rows[pointer][6])
        else:
            prior=pointer=proposed=ix
        need(proposed<0 or proposed==prior,'redirected')
        for name,j in zip(MODELS,[ix,prior,pointer,proposed],strict=True):
            predictions[name].append(None if j<0 else [*nodes[j][2],None])
        traces.append(trace)
    info.update(candidates=sum(map(len,inputs)),patterns_digest=digest(keys),hia_calls=calls,
                hia_executions=len(gates),dispatch=Counter(t['route'] for t in traces))
    return predictions,traces,info


def summarize(items,out,traces,labels,seal,prior):
    n=len(items)
    need(n>0 and len(labels)==len(traces)==n and tuple(out)==MODELS
         and all(len(v)==n for v in out.values()),'incomplete denominator')
    need(seal==digest([digest(items),out,traces]),'changed predictions')
    outcomes={name:[status(a,b,True) for a,(_,b) in zip(pred,labels,strict=True)] for name,pred in out.items()}
    ceiling=[any(hit([*c[2],None],b,True) for c in obs['nodes']) for obs,(_,b) in zip(items,labels,strict=True)]
    withdrawals=[]
    for i,t in enumerate(traces):
        old=out['Relation'][i]
        new=out['PointerVeto'][i]
        need(new is None or new==old,'new proposal after veto')
        need(('reason' in t)==(old is not None and new is None),'withdrawal count')
        if 'reason' in t:
            withdrawals.append(dict(t,kind=labels[i][0],former_outcome=outcomes['Relation'][i],
                                    raw_top_outcome=outcomes['NoStateVeto'][i],now=outcomes['PointerVeto'][i]))
    def subset(idx):
        p=sum(labels[i][1] is not None for i in idx)
        upper=sum(ceiling[i] for i in idx)
        models={}
        for k,row in outcomes.items():
            ct=Counter(row[i] for i in idx)
            h,w,m=ct['correct_action'],ct['wrong_action'],ct['missed_action']
            f,s=ct['false_action'],ct['correct_reject']
            need(h+w+m==p and p+f+s==len(idx) and h<=upper,'bad outcome')
            models[k]=dict(hit=h,wrong=w,miss=m,stopped=s,false_activation=f,correct=h+s,
                          unreachable=p-upper,reachable_failures=upper-h)
        return dict(n=len(idx),present=p,absent=len(idx)-p,centre_coverage=upper,models=models)
    result=dict(all_cases=subset(range(n)),
                by_kind={k:subset([i for i,(kind,_) in enumerate(labels) if kind==k])
                         for k in sorted({k for k,_ in labels})},
                paired={k:changes(outcomes['PointerVeto'],v) for k,v in outcomes.items() if k!='PointerVeto'},
                withdrawals=dict(Counter(t['reason'] for t in withdrawals)),
                withdrawals_by_outcome=dict(Counter(t['former_outcome'] for t in withdrawals)),
                outcomes_digest=digest(outcomes))
    if prior:
        result['prior_wrong_withdrawals']=[t for t in withdrawals if t['former_outcome']=='wrong_action']
    return result


def evaluate(root,new,download,w,c):
    if new:
        items,selected,eligible=observations(root,download)
    else:
        items,selected,eligible=data.observations(root,PREVIOUS,download)
    need(len(items)==len(selected)==min(eligible,384),'wrong sample size')
    out,traces,info=predict(items,w,c)
    seal=digest([digest(items),out,traces])
    print('sealed',len(items),seal,file=sys.stderr,flush=True)
    labels=references(root,selected) if new else data.references(root,PREVIOUS,selected)
    result=summarize(items,out,traces,labels,seal,not new)
    if not new:
        previous=json.loads((HERE/OLD_REPORT).read_bytes())['panels'][0]
        need(previous['selection']==digest(selected) and previous['observations']==digest(items),
             'different old panel')
        for name in ('all_cases',*result['by_kind']):
            a=previous['results'] if name=='all_cases' else previous['results']['by_kind']
            b=result if name=='all_cases' else result['by_kind']
            for k in MODELS[:-1]:
                need(a[name]['models'][k]==b[name]['models'][k],'baseline drift')
    return dict(source=NEW if new else PREVIOUS,eligible=eligible,selection=digest(selected),
                observations=digest(items),predictions=digest(out),traces=digest(traces),
                seal=seal,measurements=info,results=result)


def run(args):
    need(source_guard(args.vm)==LOCK,'semantic source lock')
    manifest=(HERE/'REFUSAL_FROZEN.sha256').read_bytes()
    for line in manifest.decode().splitlines():
        pin,name=line.split('  ',1)
        need(Path(name).name==name and sha256((HERE/name).read_bytes()).hexdigest()==pin,'new source lock')
    w,c,model=native.write(args.weights)
    need(model['child']==CHILD,'changed physical child')
    return dict(schema='hepta.research.functional.refusal.v1',revision=data.source.REVISION,
                lock=sha256(manifest).hexdigest(),physical=model,device_actions=0,
                production_authority=False,panel=evaluate(args.root,args.fresh,args.download,w,c))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('root','weights','vm'):
        p.add_argument('--'+key,type=Path,required=True)
    p.add_argument('--fresh',action='store_true',help='only after registration')
    p.add_argument('--download',action='store_true')
    print(json.dumps(run(p.parse_args()),sort_keys=True,indent=2,allow_nan=False))
