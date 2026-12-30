"""Count paired structural and finite-value outcomes. No SQL or raw record outputs."""
from collections import Counter
import io,tarfile
from impact import (sha256,sys,json,SCHEMA,WRITER,LOCK,need,np,
                    Joint,Visible,ARMS,FAMILIES,EDGES)
from compare import load
from evaluate import normalized,PIN,SOURCE
from finite import Values,synthetic

FIELDS=('op','column','pair','conditions','full','strict','value')
METRICS=FIELDS+('both','different_structure_equal_value','equal_structure_different_value')


def data(split):
    if split in ('test','dev'):
        return load(split)
    need(split=='train' and sys.argv[1:]==['train','--confirmed-train'])
    raw=SOURCE.read_bytes()
    need(sha256(raw).hexdigest()==PIN)
    sizes={'data/train.jsonl':10511763,'data/train.tables.jsonl':33179166}
    parts={}
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:bz2') as ar:
        for entry in ar:
            if entry.name not in sizes:continue
            need(entry.isfile() and entry.name not in parts and entry.size==sizes[entry.name])
            parts[entry.name]=ar.extractfile(entry).read()
            need(len(parts[entry.name])==entry.size)
    need(set(parts)==set(sizes))
    return (parts['data/train.jsonl'].splitlines(),parts['data/train.tables.jsonl'].splitlines(),
            {k:sha256(v).hexdigest() for k,v in parts.items()})


def process(samples,table_lines):
    schemas={}
    for line in table_lines:
        item=json.loads(line)
        need(item['id'] not in schemas)
        schemas[item['id']]=(item['header'],item['types'])
    del item
    joint=Joint()
    ids=[]
    questions=[]
    priors=[]
    operators=[]
    active=[]
    deltas=Counter()
    for raw in samples:
        row=json.loads(raw)
        q,k=row['question'],row['table_id']
        j,flag,step,ops=joint.operators(q,*schemas[k])
        questions.append(q)
        ids.append(k)
        priors.append(j)
        active.append(flag)
        operators.append(ops)
        if flag:deltas[step]+=1
    del row
    forecasts={}
    commits={}
    for f in FAMILIES:
        indices={}
        if f=='visible':
            for line in table_lines:
                item=json.loads(line)
                k=item['id']
                indices[k]=Visible(*schemas[k],item['rows'])
        out=[[] for _ in ARMS]
        for q,k,j,ops,on in zip(questions,ids,priors,operators,active,strict=True):
            preds=joint.join(q,*schemas[k],j,ops,indices.get(k))
            if not on:need(all(p==preds[0] for p in preds))
            for a,p in zip(out,preds,strict=True):
                a.append(p)
        commits[f]={k:sha256(json.dumps(z,separators=(',',':')).encode()).hexdigest()
                    for k,z in zip(ARMS,out,strict=True)}
        forecasts[f]=out
    raw_pairs=np.column_stack((np.asarray(operators)[:,0],priors)).astype('<i4')
    notes=dict(matrix=joint.matrix,active=sum(active),step_count=deltas,
               base_calls=joint.reader.base.calls,alignment_calls=joint.reader.calls,
               old_pair_digest=sha256(raw_pairs.tobytes()).hexdigest(),commits=commits)
    print('committed',sha256(json.dumps(commits,sort_keys=True).encode()).hexdigest(),
          file=sys.stderr,flush=True)
    return forecasts,notes,ids,priors,active


def labels(samples):
    for line in samples:
        gold=json.loads(line)['sql']
        yield gold['agg'],gold['sel'],gold['conds']


def strict(p):
    return sorted((j,o,str(v).lower()) for j,o,v in p[2])


def prep(table_lines):
    values={}
    for line in table_lines:
        row=json.loads(line)
        values[row['id']]=Values(row['types'],row['rows'])
    return values


def raw_pair(prior,y,p):
    a,s=map(np.array,zip(*[(e[0],e[1]) for e in y]))
    result={}
    for k,b in zip(ARMS[:3],p[:3],strict=True):
        op=np.array([e[0] for e in b])==a
        pair=op&(np.asarray(prior)==s)
        if k=='parent':old_op,old_pair=op,pair
        result[k]=dict(op=int(op.sum()),pair=int(pair.sum()),op_gain=int((op&~old_op).sum()),
                       op_loss=int((~op&old_op).sum()),gain=int((pair&~old_pair).sum()),
                       loss=int((~pair&old_pair).sum()))
    return result


def paired(y,ids,values,active,p):
    n=len(ids)
    flags=np.zeros((len(ARMS),len(METRICS),n),bool)
    excluded=[Counter() for k in ARMS]
    gold=Counter()
    for i,(truth,k) in enumerate(zip(y,ids,strict=True)):
        src=values[k]
        reference,why=src.attempt(truth)
        gold[why if why else 'eligible']+=1
        normalized_gold=normalized(truth,src.types)
        memo={}
        for u,row in enumerate(p):
            x=row[i]
            if x not in memo:
                ag=x[0]==truth[0]
                col=x[1]==truth[1]
                pair=ag and col
                cond=normalized(x,src.types)[2]==normalized_gold[2]
                exact=pair and cond
                raw=pair and strict(x)==strict(truth)
                target,reason=src.attempt(x) if why is None else (None,None)
                eligible=why is None and reason is None
                equal=eligible and reference==target
                memo[x]=((ag,col,pair,cond,exact,raw,equal,eligible,
                          equal and not exact,eligible and exact and not equal),reason)
            flags[u,:,i],reason=memo[x]
            if reason:excluded[u][reason]+=1
    mask=np.array(active,bool)
    need(np.all(flags[:,:,~mask]==flags[0:1,:,~mask]))
    main={}
    for k,mat,e in zip(ARMS,flags,excluded,strict=True):
        main[k]=dict(zip(METRICS,mat.sum(axis=1).tolist(),strict=True))
        main[k]['excluded_if_gold_eligible']=e
    edges={}
    for left,right in EDGES:
        nfield=len(FIELDS)
        a=flags[left,:nfield]
        b=flags[right,:nfield]
        both=flags[left,nfield]&flags[right,nfield]
        changes=[sum(u[i]!=v[i] for u,v in zip(p[left],p[right],strict=True)) for i in range(3)]
        common=[int(both.sum()),int((both&b[-1]&~a[-1]).sum()),int((both&~b[-1]&a[-1]).sum())]
        win=(b&~a).sum(axis=1).tolist()
        loss=(a&~b).sum(axis=1).tolist()
        monotone=[win[i]>0 and loss[i]==0 for i in (4,6)]
        edges[ARMS[left]+'_to_'+ARMS[right]]=dict(changed=changes,gain=win,loss=loss,
                      common_value=common,strict_progress=monotone)
    return dict(gold=gold,arms=main,edges=edges)


def replay(split):
    samples,table_lines,identities=data(split)
    p,notes,ids,priors,active=process(samples,table_lines)
    y=list(labels(samples))
    values=prep(table_lines)
    scores={k:paired(y,ids,values,active,p[k]) for k in FAMILIES}
    old=raw_pair(priors,y,p['headers'])
    if split in ('test','dev'):
        reference=json.loads((SCHEMA/('COMPARE_'+split.upper()+'.json')).read_bytes())
        need(notes['old_pair_digest']==reference['base_digest'] and old['parent']['pair']==reference['base_pair'])
        for k in FAMILIES:
            name=k+'_hia48'
            need(notes['commits'][k]['parent']==reference['commitments'][name])
            a=scores[k]['arms']['parent']
            m=reference['metrics'][name]
            v=reference['arithmetic']['arms'][name]
            need([a['full'],a['conditions'],a['strict'],a['value'],a['both']]==
                 [m['full'],m['condition_exact'],m['strict_lower_full'],v['value_match'],v['both']])
        selection=json.loads((WRITER/'SELECTION.json').read_bytes())
        expected=selection['options']['zero_any_loss']['best']['panels'][int(split=='dev')]
        need(all(old['edit'][k]==v for k,v in expected.items()))
    return dict(schema='hepta.table_impact.v1',split=split,n=len(y),tables=len(set(ids)),
                source=PIN,members=identities,lock=sha256(LOCK).hexdigest(),
                authority='DENY_ALL',external_actions=0,sql_execution=False,synthetic_checks=synthetic(),
                fields=FIELDS,raw_pair=old,notes=notes,scores=scores)


if __name__=='__main__':
    need(sys.argv[1:] in (['test'],['dev'],['train','--confirmed-train']))
    print(json.dumps(replay(sys.argv[1]),sort_keys=True,indent=1,allow_nan=False))
