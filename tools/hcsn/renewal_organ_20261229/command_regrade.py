"""Count only groups present in each diagnostic slice. Capture code and bytes stay frozen."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import command_return as original
from command_native import file_sha,check
PIN='ada1d12b5a4228826630124b7a08b8dc32ebe698e5f907d6ab3a9973c0218f6c'
def run(root,order,out,seal):
    check(file_sha(Path(original.__file__))==PIN,'original')
    grade=original.score
    def dense(y,groups,v):
        active,ids=np.unique(groups,return_inverse=True)
        check(np.array_equal(active[ids],groups) and np.bincount(ids).sum()==len(y),'bijection')
        return grade(y,ids,v)
    try:
        original.score=dense
        q=original.evaluate(root,order,out,seal)
    finally:
        original.score=grade
    check(q['sets']['audio']['groups']==60 and q['sets']['B']['groups']==6,'full primary groups')
    q.update(grader=file_sha(Path(__file__)),record_count=33000)
    return q
if __name__=='__main__':print(json.dumps(run(*(Path(a) for a in sys.argv[1:4]),sys.argv[4]),sort_keys=True,indent=1))
