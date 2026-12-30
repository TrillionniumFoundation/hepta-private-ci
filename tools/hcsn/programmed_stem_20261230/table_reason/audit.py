"""A fixed diagnostic followed by the previously unused WTQ panel. Aggregate outputs."""
from core import (ROOT,LOCK,sha256,digest,HEADS,Engine,Grid,Counter,sys,
                  need,json,normalize,exact_set,canon_set,loose,synthetic_reason,synthetic,selftest)
import io,re,tarfile
sys.path.insert(0,str(ROOT.parent/'table_transfer'))
import source as original

NAME='pristine-seen-tables'
OLD=ROOT.parent/'table_transfer'/'UNSEEN.json'


def data(ar,held):
    if not held:
        return original.read_data(ar)
    def fetch(name,expected=None):
        m=ar.getmember(original.ROOT+name)
        need(m.isfile() and 0<m.size<16000000 and (expected is None or expected==m.size))
        raw=ar.extractfile(m).read()
        need(m.size==len(raw))
        return raw
    raw=fetch('data/'+NAME+'.tsv',331057)
    lines=raw.decode('utf-8-sig').split('\n')
    labels=lines[0].rstrip('\r').split('\t')
    loc={k:labels.index(k) for k in ('id','utterance','context','targetValue')}
    records=[z.rstrip('\r').split('\t') for z in lines[1:] if z.rstrip('\r')]
    need(len(records)==3537 and all(len(z)>max(loc.values()) for z in records))
    ids=[z[loc['id']] for z in records]
    need(len(set(ids))==len(ids))
    prompts=[]
    for z in records:
        name=original.unescape(z[loc['context']])
        if name.endswith('.csv'):name=name[:-4]+'.tsv'
        prompts.append((original.unescape(z[loc['utterance']]),name))
    tables={}
    hashes={}
    for name in sorted(set(k for q,k in prompts)):
        need(re.fullmatch(r'csv/\d+-csv/\d+\.tsv',name))
        part=fetch(name)
        hashes[name]=sha256(part).hexdigest()
        rows=[list(map(original.unescape,s.rstrip('\r').split('\t'))) for s in part.decode('utf-8-sig').split('\n')]
        if rows[-1]==['']:rows.pop()
        issue=None
        if len(rows)<2:issue='empty'
        elif len(rows)>100001 or len(rows[0])>128 or any(len(t)>4096 for t in rows[0]):issue='oversize'
        elif any(len(z)!=len(rows[0]) for z in rows):issue='shape'
        tables[name]=issue,rows[0],rows[1:]
    notes=dict(archive=original.PIN,n=len(records),tables=len(tables),split=NAME,
               table_digest=digest(hashes),question_digest=sha256(raw).hexdigest())
    return prompts,tables,notes,(fetch,ids,records,loc)


def targets(meta,held):
    if not held:return original.answers(meta)
    fetch,ids,records,loc=meta
    blob=fetch('tagged/data/'+NAME+'.tagged',1100018)
    lines=blob.decode('utf-8-sig').split('\n')
    header=lines[0].rstrip('\r').split('\t')
    i,j,k=map(header.index,('id','targetValue','targetCanon'))
    tagged={}
    def split(x):return list(map(original.unescape,x.split('|')))
    for line in lines[1:]:
        if not line.rstrip('\r'):continue
        s=line.rstrip('\r').split('\t')
        need(len(s)>max(i,j,k) and s[i] not in tagged)
        a,b=split(s[j]),split(s[k])
        need(len(a)==len(b))
        tagged[s[i]]=a,b
    need(set(tagged)==set(ids))
    truth=[(split(z[loc['targetValue']]),tagged[idx]) for z,idx in zip(records,ids,strict=True)]
    return truth,dict(tagged_digest=sha256(blob).hexdigest(),
                      tagged_raw_differences=sum(a!=b[0] for a,b in truth))


def fold(text):
    return ' '.join(normalize(text).casefold().split())


def partition(items,grids,previous):
    paths={k:digest([list(map(fold,h)),sorted([list(map(fold,z)) for z in rows])])
           for k,(_,h,rows) in grids.items()}
    names=set(paths)
    hashes=set(paths.values())
    prior_keys,prior_hashes,prior_text=previous
    questions=set()
    pairs=set()
    new=[]
    strict=[]
    counts=Counter()
    for i,(q,k) in enumerate(items):
        t=digest(fold(q))
        if k in prior_keys or paths[k] in prior_hashes:
            counts['old_table']+=1
            continue
        z=paths[k],t
        if z in pairs:
            counts['repeated_pair']+=1
            continue
        pairs.add(z)
        new.append(i)
        if t in prior_text:
            counts['old_wording']+=1
        elif t in questions:
            counts['repeated_wording']+=1
        else:strict.append(i)
        questions.add(t)
    need(len(new)+counts['old_table']+counts['repeated_pair']==len(items))
    need(len(strict)+counts['old_wording']+counts['repeated_wording']==len(new))
    detail=dict(distinct_table_hashes=len(hashes),path_overlap=len(names&prior_keys),
                content_overlap=len(hashes&prior_hashes),counts=counts,
                distinct_pairs=len(new),distinct_words=len(strict),
                pair_indices=digest(new),word_indices=digest(strict))
    return (names,hashes,questions),detail,new,strict


def predict(prompts,grids):
    system=Engine()
    out={k:[] for k in HEADS}
    history=[]
    tables={}
    for q,key in prompts:
        issue,h,rows=grids[key]
        if issue or not 1<=len(re.findall(r'[^\W_]+',normalize(q)))<=120 or len(q)>4096:
            results={k:None for k in HEADS}
            events={k:(('keep',0),0,issue or 'length') for k in HEADS[3:]}
        else:
            if key not in tables:tables[key]=Grid(h,rows)
            results,events=system.predict(q,tables[key])
        history.append(events)
        for k in HEADS:out[k].append(results[k])
    notes=system.identity()
    notes['answers']={a:digest(y) for a,y in out.items()}
    notes['decisions']=digest(history)
    need(notes['answers']['clock']==notes['answers']['rollback'])
    print('committed',digest(notes),file=sys.stderr,flush=True)
    return out,history,notes


def marks(truth,out):
    target=[exact_set(x) for x,c in truth]
    canonical=[canon_set(*c) for x,c in truth]
    flags={}
    soft={}
    for a,answers in out.items():
        flags[a]=[bool(x and y and '' not in y and exact_set(x)==y)
                  for x,y in zip(answers,target,strict=True)]
        soft[a]=[bool(x and y and '' not in y and loose(c,canon_set(x)))
                 for x,y,c in zip(answers,target,canonical,strict=True)]
    return flags,soft


def summary(ids,out,events,flags,soft):
    arms={}
    def edge(ix,a,b):
        return [sum(flags[b][i] and not flags[a][i] for i in ix),
                sum(flags[a][i] and not flags[b][i] for i in ix)]
    for k in HEADS:
        extra=[i for i in ids if k in events[i] and events[i][k][2] is None]
        arms[k]=[sum(out[k][i] is not None for i in ids),sum(flags[k][i] for i in ids),
                 sum(soft[k][i] for i in ids),len(extra),*edge(ids,'edit',k)]
    need(arms['clock']==arms['rollback'])
    comparisons={}
    for k in HEADS[4:]:
        changed=[i for i in ids if out[k][i]!=out['clock'][i]]
        comparisons[k]=[len(changed),*edge(ids,k,'clock')]
    roles={}
    reasons=Counter()
    for i in ids:
        signal,n,reason=events[i]['clock']
        k=signal[0]
        r=roles.setdefault(k,[0,0,0,0,0,0])
        r[0]+=1
        r[1]+=reason is None
        r[2]+=reason is None and flags['clock'][i]
        r[3]+=flags['clock'][i] and not flags['edit'][i]
        r[4]+=not flags['clock'][i] and flags['edit'][i]
        r[5]+=reason is None and n>0
        if reason:reasons[reason]+=1
    affected=[i for i in ids if events[i]['clock'][0][0]!='keep' and events[i]['clock'][1]>0]
    filter_cases=dict(attempts=len(affected),succeeded=sum(events[i]['clock'][2] is None for i in affected),
                      visible_changed=sum(out['no_filters'][i]!=out['clock'][i] for i in affected),
                      none_to_clock=edge(affected,'no_filters','clock'),
                      rotated_to_clock=edge(affected,'wrong_filters','clock'))
    return dict(n=len(ids),arms=arms,roles=roles,rejected=reasons,comparisons=comparisons,
                filtering=filter_cases,strict_progress=arms['clock'][4]>0 and arms['clock'][5]==0)


def signatures():
    return dict(arms=['generated','strict','approximate','accepted_new','gain_over_edit','loss_over_edit'],
                roles=['routed','accepted','accepted_hit','gain_over_edit','loss_over_edit','accepted_filtered'],
                comparisons=['different_output','gain_to_clock','loss_to_clock'])


def run(held):
    tests=dict(answer=selftest(),finite=synthetic(),relations=synthetic_reason())
    blob=original.SOURCE.read_bytes()
    need(len(blob)==60899304 and sha256(blob).hexdigest()==original.PIN)
    previous=(set(),set(),set())
    with tarfile.open(fileobj=io.BytesIO(blob),mode='r:gz') as ar:
        if held:
            already,known,_,_=data(ar,False)
            previous,_,_,_=partition(already,known,previous)
            del already,known,_
        prompts,tables,details,meta=data(ar,held)
        _,partition_info,new,strict=partition(prompts,tables,previous)
        out,history,notes=predict(prompts,tables)
        if not held:
            report=json.loads(OLD.read_bytes())
            for a in HEADS[:3]:
                k='static' if a=='static_old' else a
                need(notes['answers'][a]==report['notes']['answers'][k])
        truth,tag=targets(meta,held)
    exact,approx=marks(truth,out)
    def summarize(idx):return summary(idx,out,history,exact,approx)
    experiment=dict(all=summarize(range(len(prompts))))
    if held:
        experiment['unseen_deduplicated']=summarize(new)
        experiment['novel_wording']=summarize(strict)
    elif not held:
        for a in HEADS[:3]:
            k='static' if a=='static_old' else a
            z=report['results']['arms'][k]
            need(experiment['all']['arms'][a][:3]==[z['generated'],z['strict'],z['approximate']])
    return dict(schema='hepta.table_reason.v1',lock=sha256(LOCK).hexdigest(),source=details,targets=tag,
                tests=tests,columns=signatures(),partition=partition_info,proposals=notes,results=experiment,
                authority='DENY_ALL',external_actions=0,sql_execution=False)


if __name__=='__main__':
    need(sys.argv[1:] in (['diagnostic'],['confirm']))
    print(json.dumps(run(sys.argv[1]=='confirm'),sort_keys=True,indent=1,allow_nan=False))
