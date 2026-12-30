"""Census over the authored finite language and graph. Not a holdout benchmark."""
from pathlib import Path
from dataclasses import replace
import json,sys,itertools,collections
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from cell import Cell,TYPES,feature,normalize,parse,need,sha,array,Q
from grammar import PATTERNS
from fixture import ENTITIES,FACTS,PLAN
from journal import replay


def direct_index():
    ids=collections.defaultdict(set)
    for i,v in enumerate(ENTITIES):
        for name in v[1:]:
            ids[normalize(name)].add(i)
    return dict(ids)


def direct(i,path,table):
    """Independent edge-set walk. Table is updated by plain set operations."""
    for r in path:
        if ENTITIES[i][0]!=TYPES[r]:
            return 'wrong_type',None
        destinations={b for t,a,b in table if a==i and t==r}
        if not destinations:
            return 'unknown_fact',None
        if len(destinations)>1:
            return 'conflict',None
        i=next(iter(destinations))
    return 'ok',i


def expected(status,i,lang):
    return dict(status=status,answer=None if i is None else ENTITIES[i][1 if lang=='en' else 2])


def prompts():
    records=[]
    for i,item in enumerate(ENTITIES):
        for path,langs in PATTERNS.items():
            if TYPES[path[0]]!=item[0]:
                continue
            for lang,forms in langs.items():
                for form in forms:
                    for name in item[1:5]:
                        records.append((i,path,lang,form.format(name),normalize(name)))
    return records


def metrics(model,table,cache,records,version):
    unchanged=set(FACTS)
    semantic=sorted(set((i,path) for i,path,*_ in records))
    expected_keys={}
    resolved=collections.Counter()
    for i,path in semantic:
        p=model.read(i,path,cache)
        need(p==direct(i,path,table),'semantic answer')
        need(model.walk(i,path)[0]==p,'cache consistency')
        resolved[p[0]]+=1
        expected_keys[i,path]=p
    passed=collections.Counter()
    stale=collections.Counter()
    ok=0
    for i,path,lang,text,_ in records:
        answer=model.ask(text,cache)
        truth=expected(*expected_keys[i,path],lang)
        need(answer==truth,'natural language census')
        passed[len(path)]+=1
        ok+=answer['status']=='ok'
        if direct(i,path,unchanged)!=expected_keys[i,path]:
            stale[len(path)]+=1
    return dict(version=version,semantic=len(semantic),status=dict(resolved),
       surface_count=len(records),resolved=ok,correct_dispositions=sum(passed.values()),
       matches_live_table=sum(passed.values()),by_hops=dict(passed),
       frozen_mismatches=sum(stale.values()),frozen_mismatches_by_hops=dict(stale))


def syntax_and_address(model,records):
    idx=direct_index()
    for i,path,lang,text,name in records:
        need(parse(text)==(lang,path,name),'parser')
        need(idx[name]=={i},'alias target')
    gaps=[]
    resolved=ambiguous=0
    for alias,support in idx.items():
        q=feature(alias)
        key=model.aliases.index(alias)
        d=np.sum((model.keys-q)**2,axis=1)
        need(d[key]==0 and (d==0).sum()==1,'address exact')
        gaps.append(int(np.partition(d,1)[1]))
        z=model.address(alias)
        if len(support)==1:
            need(z==('ok',next(iter(support))),'resolved alias')
            resolved+=1
        else:
            need(z==('ambiguous_alias',None),'shared alias')
            ambiguous+=1
    # Keep the literal verification gate, disable only the address signal.
    dead=replace(model,keys=array(np.zeros_like(model.keys)))
    no_signal=sum(dead.address(k)[0]=='ok' for k in idx)
    no_edges=replace(model,shards=tuple(replace(p,rows=array(np.zeros_like(p.rows)))
                                       for p in model.shards))
    no_graph=sum(no_edges.walk(i,p)[0][0]=='ok' for i,p in set((r[0],r[1]) for r in records))
    need(no_signal==no_graph==0,'ablation')
    bad=[a+s for a in sorted(idx) for s in ('x','二','-backup')]
    need(len(set(bad))==len(bad) and not set(bad)&idx.keys(),'unknown population')
    bare=collections.Counter()
    for alias in bad:
        need(model.address(alias)[0]=='unknown_alias','fail closed')
        bare[model.address(alias,guard=False)[0]]+=1
    wrong=miss=collide=0
    for path,langs in PATTERNS.items():
        for forms in langs.values():
            for fmt in forms:
                need(model.ask(fmt.format('NoSuchUnit'))['status']=='unknown_alias','unknown')
                miss+=1
                need(model.ask(fmt.format('Hexagon'))['status']=='wrong_type','type')
                wrong+=1
                for a in ['Blue','蓝组']:
                    need(model.ask(fmt.format(a))['status']=='ambiguous_alias','ambiguous')
                    collide+=1
    unsupported=['Where can I find Dawn?', 'What would Dawn receive?',
        'What machine is assigned to Fern?', 'Please find the room of Mint.',
        '拂晓计划的地点是哪里？','能说说薄荷的打印结果吗？','谁知道松林厅配了什么设备？','星轨项目用哪种卡片？']
    outside=collections.Counter(model.ask(q)['status'] for q in unsupported)
    harms=sum(model.ask(q)['status']=='ok' for q in unsupported)
    need(harms==0,'unsupported')
    normalization=[
       ('Which room hosts DAWN?', 'Which room hosts Dawn?'),
       ('  WHICH   room hosts Dawn?  ','Which room hosts Dawn?'),
       ('哪个房间接待 拂晓 ？','哪个房间接待拂晓？')]
    for a,b in normalization:
        need(model.ask(a)==model.ask(b) and model.ask(a)['status']=='ok','normalization')
    return dict(aliases=len(idx),resolved=resolved,ambiguous=ambiguous,
       parser_exact=len(records),hcsn_min_logit_gap=min(gaps),gap_cosine_units=min(gaps)/Q**2,
       unknown_variants=len(bad),unknown_rejected=len(bad),no_literal_guard=dict(bare),
       zero_address_ok=no_signal,zero_relation_ok=no_graph,unknown_questions=miss,
       wrong_type=wrong,colliding_questions=collide,normalization=len(normalization),
       unsupported_paraphrases=dict(outside),unsupported_semantic_success=harms)


def negative(model):
    a=model.split()
    r,i=2,12
    receipt=a.receipt(r,i)
    left=a.edit('replace',r,i,(16,),17,receipt)
    right=a.edit('replace',r,i,(16,),18,receipt)
    path=(0,1,2)
    cache={}
    p=left.read(0,path,cache)
    q=right.read(0,path,cache)
    need(p!=q and q==right.walk(0,path)[0] and
        left.receipt(r,i)[2]==right.receipt(r,i)[2],'sibling generation')
    again=left.edit('replace',r,i,(17,),16,left.receipt(r,i))
    tests={
        'repeated_insert':lambda:a.edit('insert',r,i,(16,),17,receipt),
        'stale_after_restore':lambda:again.edit('replace',r,i,(16,),17,receipt),
        'other_branch':lambda:right.edit('replace',r,i,(18,),16,left.receipt(r,i)),
        'wrong_destination':lambda:a.edit('replace',r,i,(16,),1,receipt),
        'bad_source':lambda:a.edit('replace',r,8,(16,),17,receipt),
        'incorrect_expected':lambda:a.edit('replace',r,i,(17,),18,receipt),
        'duplicate_evidence':lambda:a.edit('evidence',r,i,(16,),16,receipt),
        'wrong_retraction':lambda:a.edit('revoke',r,i,(16,),17,receipt)}
    failed=[]
    for key,fn in tests.items():
        try:
            fn()
        except ValueError:
            failed.append(key)
    need(len(failed)==len(tests),'edit checks')
    return dict(same_revision_siblings=[p,q],rejected=failed,
        base_restored=bool(np.array_equal(a.canonical(),again.canonical())))


def run(directory):
    base=Cell.load(directory/'WEIGHTS.json')
    prompts_all=prompts()
    need(len(set(t[3] for t in prompts_all))==len(prompts_all),'duplicate phrasing')
    syntax=syntax_and_address(base,prompts_all)
    controls=negative(base)
    questions=sorted(set((i,path) for i,path,*_ in prompts_all))
    table=set(FACTS)
    model=base.split()
    need(np.array_equal(model.canonical(),base.canonical()) and
         all(model.walk(*k)==base.walk(*k) for k in questions),'split')
    cache={}
    records=[metrics(model,table,cache,prompts_all,0)]
    edits=[]
    examples=[]
    sample=['What card is issued for Dawn?', '服务拂晓的终端输出哪种卡？',
            'Which terminal serves Dawn?', '星轨会拿到哪种卡？']
    def record(version):
        examples.append(dict(version=version,answers=[model.ask(s,cache) for s in sample]))
    record(0)
    # Deliberately flawed cache: keep the old dependency list on equal answers.
    weak={k:model.walk(*k) for k in questions}
    for version,(name,op,r,i,prior,target) in enumerate(PLAN,1):
        parent=model
        token=parent.receipt(r,i)
        model=parent.edit(op,r,i,prior,target,token)
        part=i%2
        need(parent.shards[1-part] is model.shards[1-part],'other child untouched')
        change=np.argwhere(model.canonical()!=parent.canonical())
        need(np.all(change[:,:2]==[r,i]) and len(change)==(2 if op=='replace' else 1),
             'only one row')
        if op=='replace':
            table.remove((r,i,prior[0]))
        if op=='revoke':
            table.remove((r,i,target))
        else:
            table.add((r,i,target))
        observed=collections.Counter()
        for k in questions:
            a,deps=parent.walk(*k)
            b,after=model.walk(*k)
            affected=any(d[:2]==(r,i) for d in deps)
            invalid=any(model.receipt(*d[:2])!=d for d in deps)
            need(affected==invalid,'cache rule')
            if not affected:
                need((a,deps)==(b,after),'locality')
            seen,old_deps=weak[k]
            if any((d[:2]==(r,i)) for d in old_deps) and b!=seen:
                weak[k]=b,after
            observed['changed']+=a!=b
            observed['invalidated']+=invalid
            observed['equal_after_invalidation']+=invalid and a==b
            observed['weak_stale']+=weak[k][0]!=b
            observed['root_only_stale']+=a!=b and (k[0]!=i or k[1][0]!=r)
            observed['positive_cache_missed_insert']+=a[0]=='unknown_fact' and b[0]=='ok'
        line=metrics(model,table,cache,prompts_all,version)
        line.update(edit=name,child=part,entries=len(change),**dict(observed))
        records.append(line)
        edits.append(dict(edit=name,operation=op,relation=r,source=i,target=target,
            old_support=prior,before_revision=token[2],before_digest=sha(token[3]),
            new_row=model.canonical()[r,i].tolist(),tensor=sha(model.canonical().tobytes())))
        record(version)
        print(version,name,dict(observed),flush=True)
    need(np.array_equal(base.canonical(),model.canonical()),'rollback')
    need(any(r.get('weak_stale',0)>0 for r in records),'stale example')
    return (dict(parent=base.index_version,edits=edits),
            dict(scope='synthetic only',syntax=syntax,controls=controls,
                split_equal=len(questions),versions=records,questions=sample,examples=examples,
                actions=0,authority='DENY_ALL'))


if __name__=='__main__':
    directory=Path(sys.argv[1])
    edits,report=run(directory)
    with (directory/'EDITS.json').open('x') as target:
        json.dump(edits,target,sort_keys=True,indent=1)
        target.write('\n')
    for v,example in enumerate(report['examples']):
        restored=replay(directory,v)
        need([restored.ask(q) for q in report['questions']]==example['answers'],'journal replay')
    report['replayed_versions']=len(report['examples'])
    with (directory/'RESULTS.json').open('x') as target:
        json.dump(report,target,ensure_ascii=False,sort_keys=True,indent=1)
        target.write('\n')
