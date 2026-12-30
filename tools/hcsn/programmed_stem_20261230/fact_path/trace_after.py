"""After scoring only. Answers and expected chains never feed the original weight writer."""
import sys,json
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from score import gold,verdict,normalize
from data import checked,inputs,NAME
from graph import *
from functools import lru_cache

def saved(path,table,expected):
    raw=path.read_bytes()
    assert sha(raw)==expected['digest'] and raw==flattened(table).tobytes()
    got=np.frombuffer(raw,dtype='<u4').reshape(-1,3)
    size=Counter((int(a),int(r)) for a,r,b in got)
    return {(int(a),int(r)):int(b) for a,r,b in got if size[a,r]==1}
def audit(folder,out):
    data=checked((folder/NAME).read_bytes())
    edges,questions=inputs(data)
    lex=Dictionary(list(manual())+edges)
    prior,_=lex.encode(manual())
    updates,_=lex.encode(edges)
    joint={**prior,**updates}
    seal=json.loads((D/'SEAL.json').read_bytes())
    ref=json.loads((D/'RESULTS.json').read_bytes())
    assert sha((out/'stream.json').read_bytes())==seal['predictions']
    predictions=json.loads((out/'stream.json').read_bytes())
    assert len(questions)==len(predictions)==9000
    assert sha(pack(questions))==seal['inputs'] and lex.digest==seal['lex']
    tables={'combined':joint,'prior':prior,'request':updates}
    sparse={k:saved(out/(k+'.u32'),v,seal['graphs'][k]) for k,v in tables.items()}
    index=reference_index(joint)
    @lru_cache(None)
    def candidates(a):
        return tuple(t for t in reference(index,a) if len(t)>=2)
    details=Counter()
    cases=Counter()
    missing=Counter()
    order=Counter()
    statuses=defaultdict(Counter)
    lengths=defaultdict(Counter)
    kinds=defaultdict(Counter)
    verified=0
    for i,row in enumerate(data):
        labels=row['orig']['new_triples_labeled']
        chain=row['orig']['new_triples']
        expect=tuple((lex.ids.get(key(x),0),int(rel[1:]),lex.ids.get(key(y),0))
                     for (x,_,y),(_,rel,_) in zip(labels,chain,strict=True))
        g=gold(row)
        targets={normalize(w['target_new']['str']) for w in row['requested_rewrite']}
        errors=[]
        for a,r,b in expect:
            if b and sparse['combined'].get((a,r))==b:continue
            if not a:errors.append('absent_subject')
            elif (a,r) not in joint:errors.append('absent_row')
            elif len(joint[a,r])>1:errors.append('multiple')
            else:errors.append('value_differs')
            missing['P'+str(r)]+=1
        if errors:order[errors[0]]+=1
        cases['count']+=1
        cases['complete_rows']+=int(not errors)
        qs=predictions[3*i:3*i+3]
        possible=exact_count=correct_count=0
        for q,result in zip(row['questions'],qs,strict=True):
            anchor={a for _,_,a in lex.locate(words(q))}
            paths={t for a in anchor for t in candidates(a)}
            can={t for t in paths if normalize(lex.labels[t[-1][2]]) in g}
            exact=expect in paths
            possible+=int(bool(can))
            exact_count+=int(exact)
            details.update(count=1,has_source=int(expect[0][0] in anchor),has_anchor=int(bool(anchor)),
                can_name=int(bool(can)),can_path=int(exact),path_and_name=int(expect in can))
            for arm in [*seal['mods'],'request','prior']:
                v=result.get(arm)
                if not v:continue
                pred,trace=v
                table=sparse[arm if arm in ('request','prior') else 'combined']
                assert all(table.get((a,r))==b for a,r,b in trace)
                nodes=[trace[0][0]]+[t[2] for t in trace]
                assert len(set(nodes))==len(nodes) and nodes[0] in anchor
                assert all(t[0]==a for t,a in zip(trace,nodes[:-1],strict=True))
                assert pred==lex.labels[nodes[-1]] and 1<=len(trace)<=4
                verified+=1
            v=verdict(result,'field',g)
            outcome={-1:'wrong',0:'silent',1:'correct'}[v]
            correct_count+=int(v==1)
            kind=('missing_source' if expect[0][0] not in anchor else
                  'missing_row' if errors else 'missing_path' if not exact else
                  'different_output_form' if expect not in can else 'complete')
            kinds[kind][outcome]+=1
            statuses['has_path' if exact else 'no_path'][outcome]+=1
            statuses['has_name' if can else 'no_name'][outcome]+=1
            details[outcome]+=1
            if v==0:continue
            name,trace=result['field']
            path=tuple(map(tuple,trace))
            assert path in paths and (path in can)==(v==1)
            lengths[str(len(expect))+'to'+str(len(path))][outcome]+=1
            c=outcome+'_'
            changed=[(a,r) in updates for a,r,b in path]
            details[c+'exact_chain']+=int(path==expect)
            details[c+'uses_request']+=int(any(changed))
            details[c+'uses_prior']+=int(not all(changed))
            details[c+'mixed']+=int(any(changed) and not all(changed))
            details[c+'request_only']+=int(all(changed))
            details[c+'terminal_prior']+=int(not changed[-1])
            details[c+'outside_targets']+=int(normalize(name) not in targets)
            details[c+'outside_and_exact']+=int(normalize(name) not in targets and path==expect)
            details[c+'true_source']+=int(trace[0][0]==expect[0][0])
        for label,x in [('can_name',possible),('exact_path',exact_count),('correct',correct_count)]:
            cases[label+'_any']+=int(x>0)
            cases[label+'_all']+=int(x==3)
    for v in ('correct','wrong','silent'):assert details[v]==ref['arms']['field'][v]
    return dict(counts=details,case_counts=cases,by_availability=statuses,by_stage=kinds,
                first_missing=order,all_missing=missing,lengths=lengths,verified_paths=verified)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('checks required')
    print(json.dumps(audit(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
