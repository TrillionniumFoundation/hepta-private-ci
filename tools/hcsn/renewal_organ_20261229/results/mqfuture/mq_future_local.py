"""Known per-case start, arbitrary future path. No new questions."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from collections import Counter
from mq_future_input import prepare,b,p
from mq_future_opt import simultaneous,one_child,reduce
from mq_future import color_masks

def run(source,sealed):
    D,E,base,env,starts,old,colors=prepare(source,sealed)
    prior=p.shadows(base,old,colors)
    report={}
    for h in (2,3,4):
        new=[];local=[];table=Counter();full=Counter()
        for i,s in enumerate(starts):
            additions,subjects=env.requirements(i,s,h)
            row=b.union(old[i],additions)
            new.append(row)
            parent=prior[colors[i]]
            local.append({k:v for k,v in row.items() if parent.get(k,base.get(k))!=v})
            now,wait=env.path_adaptation(i,s,h,base,parent)
            b.check(now==len(local[-1]) and wait<=min(h,now),'individual adaptation')
            table[now,wait]+=1
        summary,proposal=simultaneous(base,new)
        replicas=p.shadows(base,new,proposal)
        for i,row in enumerate(new):
            b.check(b.matches(base,replicas[proposal[i]],row),'replay')
        # Forbid crossing the three old branches; each new child retains the old
        # traces of all cases assigned to that child, never mutating its parent.
        branch=Counter()
        for group in color_masks(colors):
            indices=list(b.bits(group))
            branch_base={**base,**prior[colors[indices[0]]]}
            subsets=[new[v] for v in indices]
            part,c=simultaneous(branch_base,subsets)
            for key in ('lower','branches','entry_floor','entry_upper'):branch[key]+=part[key]
        counts=dict(before_request_entries=sum(a*n for (a,t),n in table.items()),
                 known_word_worst_entries=sum(t*n for (a,t),n in table.items()),
                 before_request_max=max(a for a,t in table),
                 known_word_max=max(t for a,t in table),
                 adaptation_required=sum(n for (a,t),n in table.items() if a),
                 strict_savings_cases=sum(n for (a,t),n in table.items() if a>t))
        report[h]=dict(together=summary,one=one_child(env,old,colors,new),independent=counts,
                       keep_lineages=dict(branch))
    return report
if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(',',':')))
