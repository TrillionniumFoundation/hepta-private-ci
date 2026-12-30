"""Aggregate-only schema/identity audit. No receiver or scoring program runs."""
from pathlib import Path
import sys,hashlib,json
from collections import Counter,defaultdict
sys.path.insert(0,str(Path(__file__).resolve().parent))
import mq_pq as pq,mq_views as proj
from mq_views import need,edge

def overview(base,name):
    rows=pq.read(base,name,{'questions','case_id','split','orig_triples','edit_triples','answer_extended'})
    return dict(rows=len(rows),ids=len({x['case_id']for x in rows}),
        question_count_hist=dict(Counter(len(x['questions'])for x in rows)),
        split_nonempty={k:sum(bool(x['split'][k])for x in rows)for k in rows[0]['split']},
        ext_nonempty=sum(bool(x['answer_extended'])for x in rows),
        original_hop_hist=dict(Counter(len(x['orig_triples'])for x in rows)),
        requested_hist=dict(Counter(len(x['edit_triples'])for x in rows)))
def audit(base):
    data={n:overview(base,n)for n in pq.PINS}
    rows=pq.read(base,'CF6334')
    old=proj.old_graph(base)
    ents,rels=proj.old_names(base)
    truth=Counter()
    oldmap={(s,p):o for s,p,o in old}
    for i,r in enumerate(rows):
        need(i+1==r['case_id'])
        for t,req in zip(r['edit_triples'],r['requested_rewrite'],strict=True):
            s,p,o=edge(t)
            need(t[1:]==[req['relation_id'],req['target_new_id']])
            truth['all_requested']+=1
            truth['key_absent_orig']+=int((s,p)not in oldmap)
            truth['true_object_matches_old']+=int(oldmap.get((s,p))==proj.number(req['target_true_id'],'Q'))
            truth['subject_matches_old_name']+=int(ents.get(s)==req['subject'])
    for prefix in ('','new_'):
        key='orig_triples'if not prefix else 'new_triples'
        truth[prefix+'empty_alias_lists']=sum(not r[prefix+'answer_alias']for r in rows)
        truth[prefix+'standard_answer_present']=sum(bool(r[prefix+'answer'])for r in rows)
        truth[prefix+'last_labeled_object_matches_standard']=sum(
            r[key+'_labeled'][-1][2].upper()==r[prefix+'answer'].upper()for r in rows)
    old_summary=dict(raw_mentions=sum(len(r['orig_triples'])for r in rows),edges=len(old),keys=len(oldmap),
         entities=len(ents),relations=len(rels),ascii_entities=sum(x.isascii()for x in ents.values()),
         ambiguous_entity_surface=sum(c>1 for c in Counter(v.casefold()for v in ents.values()).values()),
         subject_ids=len({s for s,p,o in old}),object_ids=len({o for s,p,o in old}))
    worlds={}
    for k in proj.K:
        groups={j:[]for j in ('outside','train_only','overlap','test_only','unchanged')}
        for r in rows:groups[proj.role(r,k)].append(r)
        bank=proj.edits(base,k);names=proj.edit_names(base,k)
        e={(s,p):o for s,p,o in bank}
        te={edge(t)for r in groups['overlap']+groups['test_only']for t in r['edit_triples']}
        need(te<=set(bank))
        after=oldmap|e
        diag={}
        for label in ('overlap','test_only','unchanged'):
            z=Counter()
            for r in groups[label]:
                target='orig_triples'if label=='unchanged'else'new_triples'
                path=list(map(edge,r[target]))
                missing=bad=matched=0
                for s,p,o in path:
                    if (s,p)not in after:missing+=1
                    elif after[s,p]!=o:bad+=1
                    else:matched+=1
                z['all_cases']+=1
                z['at_least_one_missing_key']+=int(missing>0)
                z['at_least_one_conflicting_edge']+=int(bad>0)
                z['conflict_with_edit']+=int(any((s,p)in e and e[s,p]!=o for s,p,o in path))
                z['missing_edges']+=missing;z['wrong_edges']+=bad
                z['all_edges_match']+=int(matched==len(path))
                z['chain_broken_in_reference']+=int(any(a[2]!=b[0]for a,b in zip(path,path[1:])))
                z['final_name_missing_old_and_edits']+=int(path[-1][2]not in ents and path[-1][2]not in names)
                z['same_old_new_answer_upper']+=int(r['answer'].upper()==r['new_answer'].upper())
            diag[label]=dict(z)
        worlds[k]=dict(counts={j:len(v)for j,v in groups.items()},
            labels={'+'.join(sorted(key)):val for key,val in Counter(tuple(r['split'][str(k)]or[])for r in rows).items()},
            train_cases=len(groups['train_only'])+len(groups['overlap']),
            train_unique_edit_triples=len(bank),test_edit_triples_not_in_train=len(te-set(bank)),
            train_extras=len(set(bank)-te),edited_keys_missing_from_original=sum(key not in oldmap for key in e),
            edited_only_entity_names=len(names.keys()-ents.keys()),
            official_test_size=len(groups['overlap'])+len(groups['test_only'])+len(groups['unchanged']),
            reference_diagnostics=diag)
    return dict(overview=data,projection=old_summary,request_and_label_alignment=dict(truth),splits=worlds)
if __name__=='__main__':
    need(len(sys.argv)==2)
    print(json.dumps(audit(Path(sys.argv[1])),sort_keys=True,indent=2))
