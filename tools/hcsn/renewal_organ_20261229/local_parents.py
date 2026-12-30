"""Exercise every ordered parent coupled to all local relative assignments and single flips."""
from hashlib import sha256
from pathlib import Path
from itertools import permutations
from collections import Counter
import json,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from local_proof import LOCAL,ID,Transfer,need,test


def main():
    test.verify()
    runs=Counter()
    hist=[Counter(),Counter()]
    child_frequencies=Counter()
    for g in permutations(ID):
        for p in LOCAL:
            target=tuple(g[x] for x in p)
            child_frequencies[target]+=1
            positions=[0]
            for k in positions:
                s=Transfer(g)
                while s.next_query() is not None:
                    i,j=s.next_query()
                    s.observe((target[i]==j)^(s.calls+1==k))
                need(s.mapping()==target and s.fallback_at is None,'local permutation')
                need(s.candidate_count()==1 and len(s.edits)==(0 if p==ID else 2),'certificate')
                need(s.hia_rows()==test.v1.rows_for(target),'matrix')
                if k==0:
                    positions.extend(range(1,s.calls+1))
                hist[int(bool(k))][s.calls]+=1
                runs['kept']+=7-len(s.edits)
                runs['repaired']+=len(s.edits)
                runs['physical_feedback']+=s.calls
    need(len(child_frequencies)==5040 and set(child_frequencies.values())=={22},'uniform children')
    need(sum(hist[0].values())==5040*22 and sum(hist[1].values())==5040*190,'exhaustiveness')
    need(runs['physical_feedback']==5040*(190+1962),'relabeling invariance')
    return dict(program_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
        parents=5040,local_relations=22,honest=sum(hist[0].values()),single_flip=sum(hist[1].values()),
        all_correct=True,counts=dict(runs),histogram=hist,service_actions=0)


if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,indent=1))
