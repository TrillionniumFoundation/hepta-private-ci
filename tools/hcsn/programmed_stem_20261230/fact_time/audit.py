"""Retrospective only. Enumerate reachable endpoints separately in each of the temporal worlds."""
from pathlib import Path
from collections import Counter,defaultdict
import sys,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from forecast import expand,Dictionary,pack,sha
from acquire import validation,F,detached
from graph import words,reference_index,reference,key
from score import gold,normalize
from scope import Demand
def audit(rows,src,tag,prior):
    groups,q=detached(rows)
    edges={e for g in groups for e in g}
    lex=Dictionary([*prior,*edges])
    base,_=lex.encode(prior)
    dbefore=json.loads((src/(tag+'_answers.json')).read_bytes())
    bits=json.loads((src/(tag+'_action.json')).read_bytes())
    assert len(dbefore)==len(q)==len(bits['confirmed'])
    anchors=[set(t[2] for t in lex.locate(words(tq))) for tq in q]
    used=set.union(*anchors)
    paths=defaultdict(dict)
    for j,g in enumerate(groups):
        updates,_=lex.encode(g)
        z=reference_index({**base,**updates})
        for a in used:
            for path in reference(z,a):
                if len(path)>=2 and any((x,r) in updates for x,r,y in path):
                    paths[a].setdefault(path,set()).add(j)
    pos={g:i for i,g in enumerate(groups)}
    z=Counter()
    labels=set(map(normalize,lex.labels.values()))
    demand=Demand()
    by=defaultdict(Counter)
    for i,row in enumerate(rows):
        ref=tuple((lex.ids.get(key(a),0),int(r[1:]),lex.ids.get(key(b),0)) for (a,_,b),(_,r,_) in
                zip(row['orig']['new_triples_labeled'],row['orig']['new_triples'],strict=True))
        edit=row['requested_rewrite'][0]
        n=pos[((edit['subject'],edit['relation_id'],edit['target_new']['str']),)]
        right=gold(row)
        name=bool(labels&right)
        relation=edit['relation_id']
        cause=None
        upd,_=lex.encode(groups[n])
        for a,r,b in ref:
            row0=upd.get((a,r),base.get((a,r)))
            if not a:cause='no_start';break
            if row0 is None:cause='no_row';break
            if len(row0)>1:cause='multiple';break
            if row0!=(b,):cause='disagree';break
        z['chain_'+(cause or 'complete')]+=1
        anypath=False
        for j in range(3*i,3*i+3):
            at=anchors[j]
            visible={path:ps for a in at for path,ps in paths[a].items()}
            wanted=demand.see(q[j])
            valid={p:s for p,s in visible.items() if not wanted&~demand.support(p)}
            allgood={p for p in visible if normalize(lex.labels[p[-1][2]]) in right}
            good=allgood&valid.keys()
            anypath|=bool(good)
            z.update(has_name=int(name),any_anchor=int(bool(at)),name_anchor=int(name and bool(at)),
                true_anchor=int(ref[0][0] in at),path_to_gold=int(bool(allgood)),demand_to_gold=int(bool(good)),
                local_to_gold=int(any(n in valid[p] for p in good)),complete_path=int(ref in valid))
            z['feedback_changed']+=int(bits['either'][j]!=bits['confirmed'][j])
            z['live_changed']+=int(bits['either'][j]!=bits['live'][j])
            b=dbefore[j]
            if b['bound']:
                t=tuple(map(tuple,b['path']))
                assert t in valid and b['bound']==lex.labels[t[-1][2]]
            by[relation]['questions']+=1
            if bits['confirmed'][j]:
                status='correct' if normalize(b['bound']) in right else 'wrong'
                z[status]+=1
                by[relation][status]+=1
                z[status+'_chain']+=int(t==ref)
                z[status+'_own']+=int(n in valid[t])
                z[status+'_other']+=int(n not in valid[t])
                z[status+'_no_possible']+=int(not good)
        z['any_case_limit']+=int(anypath)
    return dict(outcome=z,relations=by,paths=sum(len(x) for x in paths.values()))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    raw,src=map(Path,sys.argv[1:])
    rows=validation((raw/F).read_bytes())
    from forecast import manual
    out={}
    for name,p in [('basic',list(manual())),('wide',list(expand()))]:
        for kind,table in [('answers','PROPOSALS'),('action','DECISIONS')]:
            identity=json.loads((D/(table+'.json')).read_bytes())
            expected=identity['parts'][name]['answers'] if kind=='answers' else identity['stream'][name]['outputs']
            assert sha((src/(name+'_'+kind+'.json')).read_bytes())==expected
        out[name]=audit(rows,src,name,p)
        assert out[name]['paths']==json.loads((D/'PROPOSALS.json').read_bytes())['parts'][name]['world']['candidates']
    print(json.dumps(out,sort_keys=True,indent=1))
