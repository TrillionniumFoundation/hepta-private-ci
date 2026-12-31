"""Post-commit scoring for the independently captured visual task."""
import json
import sys
import numpy as np
from grade import reference,require,HERE,digest,outcome


def run(tag):
    cap=json.loads((HERE/(tag.upper()+'_CAPTURE.json')).read_bytes())
    seen=np.load(HERE/'.scratch'/(tag+'-ui.npy'),allow_pickle=False)
    require(digest({'result':seen})['result']==cap['digest'])
    rows,y,total,eligible,_=reference(tag)
    n=len(seen)
    require(np.array_equal(seen[:,0],rows['joint'][:n]))
    require(np.array_equal(seen[:,5],rows['shifted_both'][:n]))
    require(np.array_equal(seen[:,6],rows['rough_joint'][:n]))
    return dict(n=n,eligible=int(eligible[:n].sum()),equivalent_to_offline=True,
                scores={k:outcome(seen[:,j],y[:n],total[:n],eligible[:n])
                        for j,k in enumerate(cap['order'])})


if __name__=='__main__':
    print(json.dumps(run(sys.argv[1]),sort_keys=True,indent=1))
