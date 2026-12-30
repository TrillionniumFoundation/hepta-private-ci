"""CPU-only checks. Neither upstream data acquisition nor historical metrics are called."""
from pathlib import Path
from itertools import product
from collections import Counter,defaultdict
import hashlib,json,sys,ast
import numpy as np
from model import R,FIELD,ENTRIES,NAMES,View,Bound,readonly,HERE,OLD,BOUND,ask
from panels import constructed,boundaries

ARMS=(*R.ROUTES,*BOUND)
FLOW=ARMS.index('flow')
SOFT=ARMS.index('bound_flow')


def lock():
    data=(HERE/'LOCK.json').read_bytes()
    for k,h in json.loads(data).items():
        assert hashlib.sha256((HERE/k).read_bytes()).hexdigest()==h
    for k,h in json.loads((OLD/'FROZEN.json').read_bytes()).items():
        assert hashlib.sha256((OLD/k).read_bytes()).hexdigest()==h
    return hashlib.sha256(data).hexdigest()


def text(doc,p):return doc[slice(*p)] if p!=(-1,-1) else ''


def original_test():
    """Extract only the self-contained synthetic withdrawal() function. Never import the evaluator."""
    tree=ast.parse((OLD/'measure.py').read_text())
    fn=next(node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=='withdrawal')
    scope=dict(vars(R))
    exec(compile(ast.Module(body=[fn],type_ignores=[]),'withdrawal_synthetic','exec'),scope)
    output=scope['withdrawal']()
    doc=next(z.args[0].value for z in ast.walk(fn) if isinstance(z,ast.Call)
            and isinstance(z.func,ast.Name) and z.func.id=='Relation')
    probes=next(ast.literal_eval(z.value) for z in ast.walk(fn) if isinstance(z,ast.Assign)
                and isinstance(z.targets[0],ast.Name) and z.targets[0].id=='probes')
    o=Bound(doc)
    field=R.Columns()
    base=[o.predict(q,field) for q in probes]
    assert [readonly(o,q) for q in probes]==base
    results=Counter()
    failures=Counter()
    for k,name in enumerate(NAMES):
        field.withdraw(name)
        v=View().minus(name)
        for ref,q in zip(base,probes):
            result=readonly(o,q,v)
            affected=ref[1]==k
            results['on' if affected else 'off']+=1
            if not affected:assert result==ref
            else:assert result[1]==-1 and result[3][FLOW]==ref[3][0]
            try:
                observed=o.predict(q,field)
                assert observed==result
                results['success']+=1
            except ValueError as exc:
                assert str(exc)=='corpus or model identity' and not affected
                failures[q]+=1
                results['nested_rejected']+=1
            assert field.withdrawn is not None
            assert all(field.active(token)==v.active(token) for token in ENTRIES)
        field.restore()
        assert base==[o.predict(q,field) for q in probes]
    assert results['off']==output['outside']==650
    assert results['on']==output['withdrawn']==4
    assert results['nested_rejected']==432
    return dict(original=output,whole_interface=results,failed_by_question=failures,
                readonly_held_outside=results['off'],probes=probes)


def columns():
    root=View()
    versions=[root.minus(z) for z in NAMES]
    orig=R.Columns()
    counts=Counter()
    aliases=Counter()
    for j,predicate in enumerate(NAMES):
        obj=Bound(f'Alba {predicate} Miro. Miro {predicate} Dara.')
        q=f'Who did Miro {predicate}?'
        cached=obj.scores(q)
        ref=readonly(obj,q,root,cached)
        assert ref==obj.predict(q,orig) and ref[1]==j
        extended=obj.read(q,root,cached)
        for k,v in enumerate(versions):
            obs=readonly(obj,q,v,cached)
            ext=obj.read(q,v,cached)
            if j!=k:
                assert ref==obs and extended==ext
                counts['outside']+=1
            else:
                assert obs[1]==-1 and ref[3][0]==obs[3][FLOW]
                assert ext[:2]==[ref[3][0]]*2 and ext[2:]==[(-1,-1)]*2
                counts['withdrawn']+=1
                counts['actual_flow_change']+=int(obs[3][FLOW]!=ref[3][FLOW])
            counts['cases']+=1
        assert readonly(obj,q,root,cached)==ref and obj.read(q,root,cached)==extended
        counts['restored']+=1
    for word,j in ENTRIES.items():
        q=f'Who did Miro {word}?'
        found=R.parse(q,root)
        aliases['tested']+=1
        aliases['source_parsed']+=int(found is not None and found[1]==j)
        assert ask(q)==(j,1,'Miro')
        assert R.parse(q,versions[j]) is None
        aliases['bound_parsed']+=1
    return dict(columns=len(NAMES),cross=counts,aliases=aliases)


def changed(obj,q,scores):
    """Exact tie-aware winner test under the frozen array operations."""
    x=R.parse(q,View())
    if x is None or scores[1] is None:return (0,False,False,0)
    z,n=obj.add(x,View())
    bonus=z[4]
    p=scores[1][R.PARENT]
    i=int(p.argmax())
    total=p+bonus
    competitor=any(y>total[i] or (y==total[i] and j<i) for j,y in enumerate(total))
    assert competitor==(i!=int(total.argmax()))
    return n,bool(np.any(bonus)),competitor,int(np.count_nonzero(bonus))


def counterexamples():
    witnesses=[]
    for doc in ('Miro invited.','Miro invited Alba.','Alba invited Miro. Miro invited Dara.'):
        q='Who did Miro invite?'
        obj=Bound(doc)
        n,s,c,m=changed(obj,q,obj.scores(q))
        a=readonly(obj,q)
        t=readonly(obj,q,View().minus('invite'))
        assert (a[3][FLOW]!=t[3][FLOW])==c
        witnesses.append(dict(doc=doc,q=q,n=n,nonzero_bonus=s,winner_change=c,positive_candidates=m,
            winner=text(doc,a[3][FLOW]),withdrawn=text(doc,t[3][FLOW])))
    # Counterfactual unsafe parser: only count currently enabled predicate tokens.
    doc='Alba invited Grant. Grant invited Dara.'
    q='Who did Grant invite?'
    model=Bound(doc)
    v=View().minus('give')
    assert R.parse(q,View()) is None and R.parse(q,v) is None
    tokens=[s.group().lower() for s in R.TOK.finditer(q)]
    before=[w for w in tokens if View().active(w)>=0]
    after=[w for w in tokens if v.active(w)>=0]
    assert before==['grant','invite'] and after==['invite']
    dynamic=('invite',v.active('invite'),1,{'grant'})
    z,n=model.add(dynamic,v)
    p=model.scores(q)[1][R.PARENT]
    unstable=dict(doc=doc,q=q,enabled_before=before,enabled_after=after,
        parent=text(doc,model.span[int(p.argmax())]),dynamic_after=text(doc,model.span[int((p+z[4]).argmax())]),
        bound_equal=model.read(q,v)==model.read(q),dynamic_positive=int(np.count_nonzero(z[4])))
    return dict(score_and_winner=witnesses,active_only_parser=unstable)


def panel():
    stats=defaultdict(lambda:defaultdict(Counter))
    records={}
    exemplars={}
    flow_changes=Counter()
    errors=Counter()
    expected=0
    for key,doc,q,target in constructed():
        expected+=1
        ident,verb,sep,order,v1,v2,gap,role,style,swap=key
        model=Bound(doc)
        cache=model.scores(q)
        ref=readonly(model,q,View(),cache)
        assert ref==model.predict(q,R.Columns())
        extra=model.read(q,View(),cache)
        out=ref[3]+extra
        hit=tuple(int(z==target) for z in out)
        values=[text(doc,p) for p in out]
        if not hit[FLOW] and hit[SOFT]:
            label='word_collision' if ident and role==1 else 'conjunction' if sep else 'other'
            if label not in exemplars:
                exemplars[label]=dict(doc=doc,q=q,target=text(doc,target),predictions=dict(zip(ARMS,values)))
        if hit[FLOW] and not hit[SOFT] and 'regression' not in exemplars:
            exemplars['regression']=dict(doc=doc,q=q,target=text(doc,target),predictions=dict(zip(ARMS,values)))
        if hit[SOFT]!=hit[SOFT+1] and 'different_kernel' not in exemplars:
            exemplars['different_kernel']=dict(doc=doc,q=q,target=text(doc,target),predictions=dict(zip(ARMS,values)))
        n,s,c,m=changed(model,q,cache)
        assert (ref[3][0]!=ref[3][FLOW])==c
        flow_changes['parsed']+=int(ref[1]>=0)
        flow_changes['events']+=int(n>0)
        flow_changes['positive']+=int(s)
        flow_changes['changed']+=int(c)
        group=['all',('ordinary','grant')[ident],('separate','coordinated')[sep],
             ('base_form','rewrite')[style],('actor','patient')[role],
             'voice_'+str(v1)+str(v2),'lexical_collision' if ident and role==1 else 'no_collision']
        for g in group:
            for j,k in enumerate(ARMS):
                stats[g][k].update(n=1,hit=hit[j],abstain=int(not values[j]),
                    gain=int(hit[j]>hit[FLOW]),loss=int(hit[j]<hit[FLOW]))
        records[key]=(values,hit,text(doc,target))
        errors['soft_flow_direct_disagree']+=int(out[SOFT]!=out[SOFT+1])
        errors['strict_flow_direct_disagree']+=int(out[SOFT+2]!=out[SOFT+3])
        errors['old_flow_direct_disagree']+=int(out[FLOW]!=out[ARMS.index('direct')])
    assert expected==len(records)==1536
    pairs=defaultdict(lambda:defaultdict(Counter))
    for axis,name in ((9,'actor_exchange'),(8,'rewrite'),(3,'sentence_order')):
        for key,(p,h,truth) in records.items():
            if key[axis]!=0:continue
            mate=(*key[:axis],1,*key[axis+1:])
            p2,h2,y=records[mate]
            assert (truth!=y)==(axis==9)
            for i,k in enumerate(ARMS):
                pairs[name][k].update(n=1,both_correct=h[i]*h2[i],
                    same_text=int(p[i]==p2[i]),both_abstain=int(not p[i] and not p2[i]))
    return dict(summary=stats,pairs=pairs,baseline_events=flow_changes,disagreements=errors,
                cases=exemplars)


def limits():
    data=[]
    for label,doc,q,y in boundaries():
        model=Bound(doc)
        pred=readonly(model,q)[3]+model.read(q)
        assert all(z==(-1,-1) or z in model.span for z in pred)
        a={k:text(doc,p) or None for k,p in zip(ARMS,pred)}
        data.append(dict(label=label,doc=doc,q=q,expected=y,predictions=a,
            exact_text={k:int(y==v) for k,v in a.items()}))
    assert data[0]['predictions']==data[1]['predictions']
    return data


if __name__=='__main__':
    assert __debug__
    h=lock()
    result=dict(lock=h,original=original_test(),matrix=columns(),counter=counterexamples(),panel=panel(),limits=limits())
    assert lock()==h
    with Path(sys.argv[1]).open('x') as f:f.write(json.dumps(result,indent=1,sort_keys=True)+'\n')
