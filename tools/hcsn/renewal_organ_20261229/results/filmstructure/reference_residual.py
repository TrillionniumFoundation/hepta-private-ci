"""Post-score aggregate consistency checks, no per-item output."""
from pathlib import Path
from collections import Counter,defaultdict
import os,sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from structure_decomp import PIN,readers,import_graph,Walk
from structure_training import checked,sha,need
def collisions(groups):
    return dict(distinct_keys=len(groups),conflict_keys=sum(len(x)>1 for x in groups.values()),
                rows_at_conflicting_keys=sum(sum(x.values())for x in groups.values()if len(x)>1),
                irreducible_misses=sum(sum(x.values())-max(x.values())for x in groups.values()))
def diagnose(source,pins_path):
    pins=json.loads(checked(pins_path,PIN))
    db=import_graph(source,pins)
    groups={k:defaultdict(Counter)for k in ('topic_route_to_label','ntm_to_label','vanilla_to_label',
                                             'ntm_to_route','vanilla_to_route','masked_ntm_to_route')}
    by_code=defaultdict(Counter);overall=Counter()
    for h,i,root,left,right,gold,path in readers(source,pins):
        groups['topic_route_to_label'][root,path][gold]+=1
        groups['ntm_to_label'][root,right][gold]+=1
        groups['vanilla_to_label'][root,left][gold]+=1
        groups['ntm_to_route'][root,right][path]+=1
        groups['vanilla_to_route'][root,left][path]+=1
        groups['masked_ntm_to_route'][right][path]+=1
        g=Walk(db,root,())
        actual=g.run(path)
        # Diagnostic only. Permit a return to the subject after one edge,
        # but disallow it at step two and beyond, including as final answer.
        front={root}
        for k,symbol in enumerate(path):
            front={y for x in front for y in db.get(x,{}).get(symbol,())}
            if k:front.discard(root)
        overall['n']+=1
        overall['baseline_correct']+=actual==gold
        overall['first_edge_exception_correct']+=front==gold
        overall['first_edge_fix']+=actual!=gold and front==gold
        overall['first_edge_break']+=actual==gold and front!=gold
        if h!=1:continue
        c=by_code[path]
        c['n']+=1;c['mismatch']+=actual!=gold
        c['extra_only']+=actual>gold;c['omission_only']+=actual<gold
        c['multiple_year_edges']+=len(db[root].get('Y',()))>1
        c['mismatch_with_multiple_year_edges']+=actual!=gold and len(db[root].get('Y',()))>1
        c['extra_unattributed_to_return']+=actual>gold and root not in gold
        c['multivalued_gold_if_mismatch']+=actual!=gold and len(gold)>1
        c['single_target_with_multiple_neighbors']+=len(gold)==1 and len(actual)>1
    need(overall['n']==39093 and overall['baseline_correct']==38549)
    return dict(code=sha(Path(__file__).read_bytes()),post_score_first_edge_control=dict(overall),
                one_hop_view={k:dict(v)for k,v in by_code.items()},
                collisions={k:collisions(v)for k,v in groups.items()})
if __name__=='__main__':
    os.umask(0o077);need(len(sys.argv)==3)
    print(json.dumps(diagnose(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
