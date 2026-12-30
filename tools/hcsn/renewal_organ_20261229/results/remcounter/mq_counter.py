"""Data-side counter-audit for the pinned public CF6334 revision.
No model, model output, prediction file, query transcript, services or APIs.
"""
from pathlib import Path
from collections import Counter,defaultdict
from itertools import combinations
from hashlib import sha256
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import mq_pq
K=(100,1000,3000,6334)
def require(x):
    if not x:raise ValueError('shape or accounting check failed')
def roles(row,k):
    bits=set(row['split'][str(k)]or[])
    if not bits:return 'outside'
    if bits=={'test_unedited'}:return 'unchanged'
    if bits=={'test_edited'}:return 'test_only'
    if bits=={'train_edited'}:return 'train_only'
    require(bits=={'test_edited','train_edited','test_edited_unique'})
    return 'overlap'
def route(path):
    return path[0][0],tuple(p for _,p,_ in path)
def follow(graph,q):
    s,relations=q
    found=[]
    for p in relations:
        if (s,p)not in graph:break
        t=graph[s,p]
        found.append((s,p,t))
        s=t
    return tuple(found)
def end(trace,q):
    return trace[-1][2]if len(trace)==len(q[1])else None
def valid_chain(path):
    return all(x[2]==y[0]for x,y in zip(path,path[1:]))
def semantic(r,new):
    key='new_answer'if new else'answer'
    a=r[key].upper()
    aliases=frozenset({a}|{s.upper()for s in r[key+'_alias']})
    path=tuple(tuple(z)for z in r['new_triples'if new else'orig_triples'])
    return path,a,aliases
def metrics(rows,k,old,bank,names):
    results=[]
    graph=old|bank
    for i,r in enumerate(rows):
        label=roles(r,k)
        new=label in ('train_only','overlap','test_only')
        po,ao,co=semantic(r,False)
        path,a,acceptable=semantic(r,new)
        q=route(po);actual=follow(graph,q);before=follow(old,q)
        final=end(actual,q);initial=end(before,q)
        vocabulary=names.get(final,set())
        results.append(dict(i=i,group=label,new=new,q=q,questions=r['questions'],
            subject_surface=r['orig_triples_labeled'][0][0].casefold(),
            old=po,path=path,a=a,ao=ao,co=co,accept=acceptable,
            actual=actual,before=before,final=final,initial=initial,
            canonical=a in vocabulary,alias=bool(acceptable&vocabulary),
            edits=frozenset(map(tuple,r['edit_triples']))))
    return results

def topology(group,bank,old,train_old,edited_old,edited_target):
    def all_edges(g):return {t for z in g for t in z['old']}
    seen=all_edges(group)
    occ=[t for z in group for t in z['old']]
    true_update={(s,p,old[s,p])for s,p in bank if (s,p)in old and old[s,p]!=bank[s,p]}
    rewritten={(s,p,o)for(s,p),o in bank.items()}
    def contact(links):
        return dict(distinct_edges=len(links&seen),edge_occurrences=sum(t in links for t in occ),
            cases=sum(any(t in links for t in z['old'])for z in group))
    keys=set(bank)
    return dict(cases=len(group),distinct_old_edges=len(seen),old_occurrences=len(occ),
        old_key_touched_cases=sum(any(t[:2]in keys for t in z['old'])for z in group),
        old_edge_overwritten=contact(true_update),old_edge_same_as_requested_object=contact(rewritten),
        old_edges_in_train_case_old_graph=contact(train_old),
        old_edges_in_edited_test_old_graph=contact(edited_old),
        old_edges_in_edited_test_reference_graph=contact(edited_target),
        candidate_edits_overlap_real_bank_cases=sum(bool(z['edits']&rewritten)for z in group),
        candidate_edits_overlap_distinct=len({x for z in group for x in z['edits']}&rewritten),
        )

def edge_constraints(g,forced):
    """Exact optimum for a SINGLE FUNCTIONAL GRAPH, diagnostic only.
    Even cases with different query roots can require inconsistent edges.
    Do not materialize a graph for any evaluator."""
    from functools import lru_cache
    defs=defaultdict(lambda:defaultdict(set))
    all_keys=defaultdict(Counter)
    structural=blocked=0
    for j,z in enumerate(g):
        path=z['path'];pairs={}
        for s,p,o in path:
            all_keys[s,p][o]+=1
            pairs.setdefault((s,p),o)
        if route(path)!=z['q'] or not valid_chain(path) or any(pairs[s,p]!=o for s,p,o in path):
            structural+=1
            continue
        if any(t in forced and forced[t]!=v for t,v in pairs.items()):
            blocked+=1
            continue
        for t,v in pairs.items():defs[t][v].add(j)
    adj=defaultdict(set)
    for objects in defs.values():
        if len(objects)<=1:continue
        nodes=set.union(*objects.values())
        for xs in objects.values():
            for i in xs:adj[i].update(nodes-xs)
    # Maximum independent set. Collapse twins by incident conflict masks.
    # A connected component can be optimized independently.
    pending=set(adj);sizes=[];loss=0
    while pending:
        u=pending.pop();comp={u};queue=[u]
        while queue:
            for j in adj[queue.pop()]:
                if j not in comp:
                    comp.add(j);pending.remove(j);queue.append(j)
        sizes.append(len(comp))
        twins=defaultdict(list)
        for x in comp:twins[frozenset(adj[x])].append(x)
        classes=list(twins.values());cl={v:i for i,xs in enumerate(classes)for v in xs}
        masks=[sum(1<<j for j in {cl[k]for k in adj[xs[0]]})for xs in classes]
        weights=list(map(len,classes));m=len(masks)
        require(all(not(masks[j]&(1<<j))for j in range(m)))
        @lru_cache(None)
        def best(available):
            if not available:return (0,0)
            i=max((j for j in range(m)if available&(1<<j)),
                   key=lambda j:(available&masks[j]).bit_count())
            if not available&masks[i]:
                return sum(w for j,w in enumerate(weights)if available&(1<<j)),available
            rest=available^(1<<i)
            keep,chosen=best(rest&~masks[i])
            return max(best(rest),(keep+weights[i],chosen|(1<<i)))
        count,bits=best((1<<m)-1)
        require(not any(bits&m for i,m in enumerate(masks)if bits&(1<<i)))
        require(count==sum(w for i,w in enumerate(weights)if bits&(1<<i)))
        loss+=len(comp)-count
    return dict(n=len(g),intrinsic_failures=structural,forced_failures_after_structural=blocked,
        differing_reference_keys=sum(len(v)>1 for v in all_keys.values()),
        minimum_wrong_edge_occurrences=sum(sum(v.values())-max(v.values())for v in all_keys.values()),
        unresolved_pairwise_incompatibilities=sum(map(len,adj.values()))//2,
        cases_with_incompatibility=len(adj),components=len(sizes),largest_component=max(sizes,default=0),
        minimum_additional_path_losses=loss,maximum_exact_paths=len(g)-structural-blocked-loss)

def oracle(group):
    d=Counter()
    for z in group:
        path=z['path'];po=z['old']
        q=z['q'];actual=z['actual'];end_id=path[-1][2]
        d['n']+=1
        d['changed_origin']+=int(q[0]!=path[0][0])
        d['changed_relation_sequence']+=int(q[1]!=route(path)[1])
        d['reference_not_a_connected_walk']+=int(not valid_chain(path))
        d['reference_matching_walk']+=int(actual==path)
        d['old_walk_matches_original_path']+=int(z['before']==po)
        d['old_endpoint_correct']+=int(z['initial']==po[-1][2])
        d['old_walk_identical_after_edits']+=int(actual==z['before'])
        d['final_available']+=int(z['final']is not None)
        d['endpoint_correct']+=int(z['final']==end_id)
        d['endpoint_correct_despite_path_diff']+=int(z['final']==end_id and actual!=path)
        d['completed_wrong_endpoint']+=int(z['final']is not None and z['final']!=end_id)
        d['name_canonical_possible']+=int(z['canonical'])
        d['name_alias_possible']+=int(z['alias'])
        d['alias_even_when_endpoint_wrong']+=int(z['alias']and z['final']!=end_id)
        d['identity_right_name_missing']+=int(z['final']==end_id and not z['alias'])
        d['old_label_acceptable_in_new_world']+=int(z['ao']in z['accept'])
        d['old_new_accepted_answers_overlap']+=int(bool(z['co']&z['accept']))
        d['old_correct_retained_old_value']+=int(z['initial']==po[-1][2]==z['final'])
        d['pre_post_both_no_endpoint']+=int(z['initial']is None and z['final']is None)
        d['old_value_now_replaced_or_missing']+=int(z['initial']is not None and z['initial']!=z['final'])
        d['old_key_affected_but_endpoint_unchanged']+=int(actual!=z['before']and z['initial']==z['final']and z['initial']is not None)
    hist={}
    for pos in range(1,5):
        relevant=[z for z in group if len(z['path'])>=pos]
        aligned=lambda z:len(z['actual'])>=pos and z['actual'][pos-1]==z['path'][pos-1]
        hist[pos]=dict(n=len(relevant),key_available=sum(len(z['actual'])>=pos for z in relevant),
             correct_edge_at_position=sum(aligned(z)for z in relevant),
             exact_prefix=sum(z['actual'][:pos]==z['path'][:pos]for z in relevant),
             first_missing_at_position=sum(len(z['actual'])==pos-1 for z in relevant),
             first_divergence_at_position=sum(z['actual'][:pos-1]==z['path'][:pos-1]and not aligned(z)for z in relevant))
    if group:
        require(sum(q['first_missing_at_position']for q in hist.values())+d['final_available']==len(group))
        require(sum(q['first_divergence_at_position']for q in hist.values())+d['reference_matching_walk']==len(group))
        require(d['final_available']==d['completed_wrong_endpoint']+d['endpoint_correct'])
        require(d['reference_matching_walk']+d['endpoint_correct_despite_path_diff']==d['endpoint_correct'])
    return {'summary':dict(d),'prefixes':hist}
def collisions(group,key,by_world=False):
    bins=defaultdict(list)
    for z in group:
        for observation in key(z):
            bins[observation].append((z['i'],z['group'],z['path'],z['a'],z['accept']))
            if by_world:bins[observation].append((z['i'],'old',z['old'],z['ao'],z['co']))
    c=Counter(groups=len(bins))
    for members in bins.values():
        n=len(members)
        c['n']+=n
        if n==1 or all(q[2:]==members[0][2:]for q in members):
            c['conflict_free_alias_rows']+=n
            if n>1:
                c['repeated']+=1
                c['repeated_occurrences']+=n
                c['repeated_distinct_cases']+=int(len({q[0]for q in members})>1)
            continue
        c['repeated']+=1;c['repeated_occurrences']+=n
        c['repeated_distinct_cases']+=int(len({q[0]for q in members})>1)
        counts={
          'trajectory':Counter(q[2]for q in members),
          'entity':Counter(q[2][-1][2]for q in members),
          'canonical':Counter(q[3]for q in members),
          'accepted':Counter(a for q in members for a in q[4])}
        for k,v in counts.items():
            errors=n-max(v.values())
            if errors:c[k+'_mixed_groups']+=1
            c[k+'_necessary_errors']+=errors
        if max(counts['accepted'].values())==n:c['conflict_free_alias_rows']+=n
        for x,y in combinations(members,2):
            if x[0]!=y[0] and not (x[4]&y[4]):
                c['disjoint_distinct_case_pairs']+=1
                c['disjoint_pair_'+'_'.join(sorted([x[1],y[1]]))]+=1
            if x[0]!=y[0] and x[3]!=y[3]:c['canonical_conflict_pairs']+=1
            if by_world and x[1]!=y[1]and x[0]==y[0] and not(x[4]&y[4]):c['same_case_cross_world_pairs_disjoint']+=1
            if (x[1]=='unchanged')!=(y[1]=='unchanged')and not(x[4]&y[4]):c['one_unchanged_disjoint_pairs']+=1
    for s in ('trajectory','entity','canonical','accepted'):
        c[s+'_maximum_correct']=c['n']-c[s+'_necessary_errors']
        for suff in ('_necessary_errors','_mixed_groups'):c[s+suff]+=0
    require(c['canonical_maximum_correct']<=c['accepted_maximum_correct'])
    return dict(c)
def conflicts(g):
    return {k:collisions(g,fn)for k,fn in [
        ('origin_and_relations',lambda z:(z['q'],)),
        ('origin_name_and_relations',lambda z:((z['subject_surface'],z['q'][1]),)),
        ('first_question',lambda z:z['questions'][:1]),
        ('second_question',lambda z:z['questions'][1:2]),
        ('third_question',lambda z:z['questions'][2:3]),
        ('all_variants_flat',lambda z:z['questions']),
        ('all_variants_casefold_ws',lambda z:[' '.join(s.casefold().split())for s in z['questions']])]}
def prepare(rows):
    base={};vocab=defaultdict(set)
    for z in rows:
        for(s,p,o),(name,_,target)in zip(z['orig_triples'],z['orig_triples_labeled'],strict=True):
            require(base.setdefault((s,p),o)==o)
            vocab[s].add(name.upper());vocab[o].add(target.upper())
    require(len(base)==9114 and len(vocab)==8634)
    return base,vocab
def edits(rows,k,vocab):
    bank={};names=defaultdict(set)
    for e,words in vocab.items():names[e].update(words)
    for r in rows:
        if 'train_edited'not in (r['split'][str(k)]or []):continue
        for(s,p,o),z in zip(r['edit_triples'],r['requested_rewrite'],strict=True):
            require(bank.setdefault((s,p),o)==o)
            require((p,o)==(z['relation_id'],z['target_new_id']))
            names[s].add(z['subject'].upper());names[o].add(z['target_new_str'].upper())
    return bank,names
def by_hops(g):
    return {str(n):oracle([z for z in g if len(z['path'])==n])['summary']for n in (2,3,4)}
def main(base):
    rows=mq_pq.read(base,'CF6334')
    require(len(rows)==9171)
    old,vocab=prepare(rows)
    initial=metrics(rows,100,old,{},vocab)
    def as_original(z):
        return dict(z,path=z['old'],a=z['ao'],accept=z['co'],group='original',new=False,
                    canonical=z['ao']in vocab.get(z['initial'],set()),alias=bool(z['co']&vocab.get(z['initial'],set())))
    original=[as_original(z)for z in initial]
    proposed=[]
    for z,r in zip(original,rows,strict=True):
        path,a,acceptable=semantic(r,True)
        proposed.append(dict(z,path=path,a=a,accept=acceptable,group='proposed'))
    static={'original_all':dict(collisions=conflicts(original),oracle=oracle(original),by_hops=by_hops(original),edge_bound=edge_constraints(original,{})),
            'all_proposals_unofficial':dict(collisions=conflicts(proposed),
                changed_origin=sum(z['q'][0]!=z['path'][0][0]for z in proposed),
                relation_change=sum(z['q'][1]!=route(z['path'])[1]for z in proposed))}
    worlds={};outside_sets=[];control_sets=[]
    for k in K:
        bank,names=edits(rows,k,vocab)
        examples=metrics(rows,k,old,bank,names)
        groups={j:[z for z in examples if z['group']==j]for j in ('unchanged','train_only','test_only','overlap','outside')}
        groups['edited']=groups['test_only']+groups['overlap']
        groups['test']=groups['edited']+groups['unchanged']
        groups['nontraining_nonedited']=groups['unchanged']+groups['outside']
        require(len(groups['edited'])==k)
        train=groups['overlap']+groups['train_only']
        tr_old={t for z in train for t in z['old']}
        ed_old={t for z in groups['edited']for t in z['old']}
        ed_new={t for z in groups['edited']for t in z['path']}
        train_keys={z['q']for z in train}
        roots={s for s,p in bank}
        audit={}
        for label,g in groups.items():
            counts=topology(g,bank,old,tr_old,ed_old,ed_new)
            counts.update(old_first_subjects_in_edited_keys=sum(z['q'][0]in roots for z in g),
                          same_origin_and_relation_as_train=sum(z['q']in train_keys for z in g))
            audit[label]=dict(topology=counts,oracle=oracle(g),by_hops=by_hops(g))
            if label in ('test','edited','unchanged','test_only','overlap'):audit[label]['collisions']=conflicts(g)
        scoped=groups['test']
        for label in ('test','edited','test_only','overlap','unchanged'):
            sub=groups[label]
            m0=edge_constraints(sub,{})
            m1=edge_constraints(sub,bank)
            m2=edge_constraints(sub,old|bank)
            exact=audit[label]['oracle']['summary']['reference_matching_walk']
            require(m0['maximum_exact_paths']>=m1['maximum_exact_paths']>=m2['maximum_exact_paths']>=exact)
            audit[label]['edge_bounds']={'free':m0,'fixed_bank':m1,'fixed_only_fill_holes':m2}
        shared={k1:collisions(scoped,fn,True)for k1,fn in [
            ('first_question',lambda z:z['questions'][:1]),('origin_and_relations',lambda z:(z['q'],))]}
        control_sets.append({z['i']for z in groups['unchanged']})
        outside_sets.append({z['i']for z in groups['outside']})
        worlds[k]=dict(bank_keys=len(bank),bank_added_keys=len(bank.keys()-old.keys()),
            bank_overwritten_keys=sum(q in old and old[q]!=x for q,x in bank.items()),
            bank_same_target_keys=sum(old.get(q)==x for q,x in bank.items()),
            old_references_of_same_test_cases=conflicts([as_original(z)for z in scoped]),
            without_world_signal_pooled_old_and_new=shared,groups=audit)
    common=set.intersection(*control_sets)
    return dict(source=mq_pq.PINS['CF6334'][1],static=static,worlds=worlds,
        cross_k=dict(always_unchanged=len(common),always_unchanged_broken_old_path=sum(not valid_chain(original[i]['old'])for i in common),
                     always_outside=len(set.intersection(*outside_sets))))
if __name__=='__main__':
    require(len(sys.argv)==2)
    print(json.dumps(main(Path(sys.argv[1])),sort_keys=True,separators=(',',':')))
