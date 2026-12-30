"""Four batches of the old declared keys, then undo. No additional corpus."""
from pathlib import Path
from collections import Counter
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mq_future_input import prepare,b
from mq_future import preserve_change

def run(source,sealed):
    D,E,base,env,starts,old,colors=prepare(source,sealed)
    # A key's first occurrence in the locked case order controls its batch.
    batch={k:i%4+1 for i,k in enumerate(E)}
    stages=(0,1,2,3,4,3,2,1,0)
    stats=[Counter() for _ in stages]
    for i,(s,e) in enumerate(zip(starts,env.edits)):
        extra,subjects=env.requirements(i,s,4)
        required=b.union(old[i],extra)
        # D outside the changed keys is invariant. The domain below contains
        # just the protected keys touched in some transaction, including holes.
        original={k:v for k,v in required.items() if k in E}
        versions=[]
        for j,stage in enumerate(stages):
            now={k:E[k] if batch[k]<=stage or k in e else old_value for k,old_value in original.items()}
            direct=preserve_change(original,now,subjects)
            # Old archived paths may additionally visit unrelated subjects.
            rest={k:v for k,v in original.items() if k[0] not in subjects and now[k]!=v}
            patch=b.union(direct,rest)
            b.check(b.matches(now,patch,original),'live protection')
            previous=versions[-1][1] if versions else {}
            stats[j]['entries']+=len(patch)
            stats[j]['changed_cases']+=bool(patch)
            stats[j]['holes']+=sum(v is None for v in patch.values())
            stats[j]['created']+=len(patch.keys()-previous.keys())
            stats[j]['released']+=len(previous.keys()-patch.keys())
            stats[j]['old_only_entries']+=len(rest)
            versions.append((now,patch))
        b.check(versions==versions[::-1] and not versions[-1][1],'reverse')
        b.check(all(b.matches(graph,patch,original) for graph,patch in versions),'ancestor')
    return dict(n=len(old),scope='individual_siblings',stages=list(stages),batch_sizes=dict(Counter(batch.values())),
                measurements=[dict(x) for x in stats],checked_versions=len(stages)*len(old))
if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),separators=(',',':')))
