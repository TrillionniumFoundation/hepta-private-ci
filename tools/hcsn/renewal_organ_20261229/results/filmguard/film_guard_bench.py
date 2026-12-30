"""Independent exact root and universal-panel replay. Graph-only."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_guard_shared import *
from film_guard_universal import *

def root_solution(g,words,items,probes):
    reduced,fixed,track=kernel(probes)
    groups=components(reduced)
    final,stats=exact(reduced)
    panel=fixed|final
    info=audit_panel(g,words,items,'root',probes,panel)
    info.update(initial_rows=len(probes),fixed=len(fixed),remaining=len(reduced),
                remaining_conditions=len(transpose(reduced)),pieces=len(groups),
                largest_piece=max(map(lambda g:len(g[0]),groups)),optimal_tail=len(final),
                optimal_starts=len(panel),billed_calls=len(panel)*len(words),proof=stats)
    return panel,info

def run(kb,routes,source):
    g,words,lines,positions=load(kb,routes,source)
    items=edges(g);rows=matrix(g,words,items,['root'])['root']
    panel,nominal=root_solution(g,words,items,rows)
    us,uc,all_children=universal(g,words,items)
    check(all_children['roots_lower']==all_children['roots_upper'] and
          all_children['calls_lower']==all_children['calls_upper'],'universal gap')
    check(len({e for i in us for e in rows.get(i,())})==133580,'root panel')
    roster=expand_selected(uc,words,'call')
    compiled=plan(words);arcs=graph_index(g,items);seen=set()
    for i,choices in roster.items():
        for j,essentials in enumerate(evaluate(arcs,i,compiled)):
            if j in choices:seen.update(essentials)
    check(len(seen)==133580 and not singleton(items,words,roster)['undetected'],'call panel')
    all_children.update(billed_all_calls=len(us)*len(words),single_call_starts=len(roster),
                        verified_nominal_visible=len(seen))
    hidden={e for e in range(len(items)) if e not in seen}
    check(all(items[e][0]==items[e][2] for e in hidden),'hidden nonloop')
    return dict(pins=PINS,inputs=dict(entities=len(g),programs=len(words),facts=len(items),
                  self_loops=sum(x==y for x,r,y in items),invisible=len(hidden)),
                fixed_root=nominal,universal=all_children)

if __name__=='__main__':print(json.dumps(run(*sys.argv[1:]),sort_keys=True,indent=1))
