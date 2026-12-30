"""Blocked-key score evaluation. Do not edit the original unblocked scorer.
Use owner-side questions and labels only after both independent split checks
and complete-file prediction digest checks have passed."""
from pathlib import Path
from contextlib import ExitStack
from collections import defaultdict
from hashlib import sha256
import os,json,sys,re,math
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import film_compare as locked
import fold_support as hold
from film_compare import Count,Changes,evaluate,need,verified,identity,LATER,HOPS,PULSE,VAN
from fold_support import FOLDS
OWNER_SHA='7bb8fa1868f77bb33d4a1a176e5b300f48a4547c244a3027fc64f32e0611a56b'
def stages(scope,summary,change):
    def metric(k,base):
        a,b=summary['g4'][k],summary[base][k]
        need(a.n==b.n)
        more=bool(a.n and a.exact>b.exact)
        better=bool(a.n and a.macro>b.macro)
        stable=bool(a.n and a.exact>=b.exact and a.macro>=b.macro)
        d=change[base,'g4'][k]
        return dict(n=a.n,exact_strict=more,macro_strict=better,both_strict=more and better,
                    both_not_lower=stable,loss_free=(d.losses==0),gains=d.gains,losses=d.losses)
    nkeys=[scope+f'{h}-hop/ntm' for h in HOPS]
    vkeys=[scope+f'{h}-hop/vanilla' for h in HOPS]
    stages=[];retention=[]
    for prev,cur in zip(LATER[:4],LATER[1:5],strict=True):
        c=change[prev,cur]
        nets=sum(c[k].gains-c[k].losses for k in nkeys)
        no_loss=all(not c[k].losses for k in nkeys)
        stages.append(dict(before=prev,after=cur,loss_free=no_loss,net=nets,passed=no_loss and nets>0))
        losses=[change['pulse',cur][k].losses for k in vkeys]
        retention.append(dict(arm=cur,losses_by_hop=losses,passed=not any(losses)))
    refs={base:[metric(k,base)for k in nkeys]for base in ('pulse','fine')}
    return dict(vanilla=retention,vanilla_retained=all(x['passed']for x in retention),
                ntm_hops=refs,ntm_combined={b:metric(scope+'ntm',b) for b in refs},
                strict_both_vs_both=all(v['both_strict']for x in refs.values()for v in x),
                not_lower_both_vs_both=all(v['both_not_lower']for x in refs.values()for v in x),
                transitions=stages,progress=all(t['passed']for t in stages))
def classes(h,s,q,old):
    t=hold.mask(q);f=hold.bucket(t)
    st='old' if t in old else 'outside_old'
    keys=['all',s,f'{h}-hop',f'{h}-hop/{s}',f'{s}/{st}',f'{h}-hop/{s}/{st}']
    return f,keys+['fold'+str(f)+'/'+k for k in keys]
def validate_seals(proj,pairs,other,receipt):
    x=json.loads(verified(HERE/'owner_fold_seal.json',OWNER_SHA))
    y=hold.build(pairs,proj/'blind_questions.jsonl')
    need(x==json.loads(json.dumps(y)))
    lines=verified(other,receipt['splits_sha256'])
    return hold.compare(x,json.loads(lines)),x['test']
def paired(source,owner,proj,seal,initial,edited,pairs,other):
    sc=seal.read_bytes();evidence=json.loads(sc)
    need(re.fullmatch('[0-9a-f]{64}',evidence['program'])is not None)
    pins=evidence['sha']
    need(set(pins)==set(LATER)and pins['pulse']==PULSE)
    checked,split=validate_seals(proj,pairs,other,evidence)
    files={a:(initial if a=='pulse'else edited)/(a+'.jsonl')for a in LATER}
    for a in LATER:verified(files[a],pins[a])
    old=set(verified(proj/'vanilla_train_templates.txt',VAN).decode('utf8').splitlines())
    need(len(old)==521)
    diffs=[('pulse',x)for x in LATER[1:]]+list(zip(LATER[1:4],LATER[2:5],strict=True))+[('fine','g4')]
    scores={x:defaultdict(Count)for x in LATER}
    deltas={p:defaultdict(Changes)for p in diffs}
    with ExitStack() as stack:
        live={a:stack.enter_context(path.open('rb'))for a,path in files.items()}
        dig={a:sha256()for a in files}
        for h,s,q,gold in locked.labels(source,owner,proj):
            _,keys=classes(h,s,q,old)
            outcomes={}
            for a,f in live.items():
                b=f.readline();dig[a].update(b)
                m,v=evaluate(json.loads(b.decode('utf8')),gold)
                outcomes[a]=m[-1],v
                for k in keys:scores[a][k].add(m)
            for pair,c in deltas.items():
                p0,v0=outcomes[pair[0]];p1,v1=outcomes[pair[1]]
                for k in keys:c[k].add(p0,p1,v0!=v1)
        for a in files:need(not live[a].read(1)and dig[a].hexdigest()==pins[a])
    # Instantiate the empty strata explicitly. Report null F1 and zero items.
    for prefix in ['']+[f'fold{f}/'for f in FOLDS]:
        for s in ('vanilla','ntm'):
            for cat in ('old','outside_old'):
                for h in ['',*[f'{i}-hop/'for i in HOPS]]:
                    k=prefix+h+s+'/'+cat
                    for d in scores.values():d[k]
                    for d in deltas.values():d[k]
    for a,d in scores.items():
        for f in FOLDS:need(d[f'fold{f}/all'].n==split[f]['n'])
        for k in ('all','vanilla','ntm',*[f'{h}-hop/ntm'for h in HOPS]):
            for prop in ('n','empty','exact'):
                need(getattr(d[k],prop)==sum(getattr(d[f'fold{f}/'+k],prop) for f in FOLDS))
    original=json.loads((HERE/'meta_pulse.json').read_bytes())
    need(original['predictions_sha256']==PULSE)
    for k,d in original['counts'].items():
        u=scores['pulse'][k].final()
        for t in u:
            if t not in d:continue
            need(math.isclose(u[t],d[t],abs_tol=1e-11,rel_tol=0)if type(d[t])is float else u[t]==d[t])
    parts=[stages(f'fold{f}/',scores,deltas)for f in FOLDS]
    pooled=stages('',scores,deltas)
    # Expose both definitions of non-degradation (totals vs actual losses).
    samples={f'fold{f}':v for f,v in enumerate(parts)}
    not_lower={b:all(p['ntm_combined'][b]['both_not_lower']for p in parts)for b in ('pulse','fine')}
    loss_free={b:all(p['ntm_combined'][b]['loss_free']for p in parts)for b in ('pulse','fine')}
    all_hops={b:all(v['both_not_lower']for p in parts for v in p['ntm_hops'][b])for b in ('pulse','fine')}
    return dict(code=identity(Path(__file__).read_bytes()),owner_splits=OWNER_SHA,commits=checked,
                seals=evidence,seal_sha256=identity(sc),pooled=pooled,folds=samples,
                all_fold_totals_not_lower=not_lower,all_folds_loss_free=loss_free,
                all_fold_hops_not_lower=all_hops,
                summary={a:{k:v.final()for k,v in sorted(c.items())}for a,c in scores.items()},
                changes={a+'_to_'+b:{k:v.final(scores[a][k],scores[b][k])for k,v in sorted(d.items())}
                         for (a,b),d in deltas.items()})
def controls():
    out=locked.controls()
    need(hold.mask('foo[]bar')==hold.mask('foo[bar')==hold.mask('foo[X][A]')=='')
    need(hold.bucket('[] ABC!')==hold.bucket('[] abc'))
    c=json.loads(verified(HERE/'owner_fold_seal.json',OWNER_SHA))
    d=json.loads(json.dumps(c));d['test'][0]['n']+=1
    try:hold.compare(c,d)
    except ValueError:pass
    else:raise ValueError('fold count mismatch')
    d=json.loads(json.dumps(c));d['train'][2][4]['sha256']='0'*64
    try:hold.compare(c,d)
    except ValueError:pass
    else:raise ValueError('fold data mismatch')
    out.update(malformed_to_empty=True,tokenized_fold=True,split_count_denied=True,split_sha_denied=True)
    return out
if __name__=='__main__':
    os.umask(0o077)
    if sys.argv[1:]==['--synthetic-only']:result=controls()
    else:
        need(len(sys.argv)==9)
        result=paired(*map(Path,sys.argv[1:]))
    print(json.dumps(result,sort_keys=True,indent=2))
