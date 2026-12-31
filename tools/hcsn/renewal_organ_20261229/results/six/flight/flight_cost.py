"""Optional structural comparison. Time values are observational, not fingerprints."""
from pathlib import Path
import os,sys,json,time
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from flight_load import need,sha,inputs
from flight_api import model,forward_wave

def clock(f,*a):
    start=time.perf_counter();cpu=time.process_time()
    value=f(*a)
    return value,dict(cpu=time.process_time()-cpu,wall=time.perf_counter()-start)

def bench(session,wave):
    from six_wave import analysis
    from six_states import SLOT
    from flight_score import Selected
    from flight_path import Graph,G
    from voice_ops import word
    op,w=session
    quick,fast=clock(forward_wave,session,wave)
    t=len(analysis(wave))
    need(quick['reason']=='path','strict comparison')
    def alternatives():
        k=op.k
        q=Selected(k,w)
        x=op.clip(analysis(wave))
        # Each complete path must spend a frame at each of 54 ordered ranks.
        ranks=np.repeat(SLOT,9)*9+np.tile(np.arange(9),51)
        scores=np.zeros((t,G))
        count=0
        for i,row in enumerate(x):
            ids=np.flatnonzero((ranks<=i)&(i<=ranks+t-54))
            scores[i,ids]=q.frame(row,ids)
            count+=len(ids)
        need(count==G*(t-53),'reachable cardinality')
        a,b,steps=Graph(w).best(scores)
        for i,node in enumerate(steps):need(node>=G or ranks[node]<=i<=ranks[node]+t-54,'reachable')
        # Dummy zero scores at nodes from which no complete path exists.
        before=k.stats['path_adds']
        d,e=k.search(scores.reshape(t,51,9),w['leave'],w['gaps'])
        need(d==a and word(e)==word(b),'rank-pruned DP')
        return dict(answer=a,score=b,sha=sha(scores.tobytes()),calls=q.cost(t,count),
                    classes=count,dp_adds=k.stats['path_adds']-before)
    alt,full=clock(alternatives)
    need(alt['answer']==quick['certified']and word(quick['witness'])==word(alt['score']),'selected')
    return dict(t=t,rank_pruned=alt,selected=quick,rank_pruned_seconds=full,selected_seconds=fast)
if __name__=='__main__':
    os.umask(0o077)
    with model(Path(sys.argv[1])) as session:
        out={name:bench(session,x)for name,x in inputs()if name in ('pulse54','sweep')}
        print(json.dumps(out,sort_keys=True,indent=2,allow_nan=False))
