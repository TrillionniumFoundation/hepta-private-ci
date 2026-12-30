"""No test audio. Identical observations under competing endpoint interpretations."""
from pathlib import Path
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from run_event_checks import reference,challenge,np,digest,EventKernel,check_bottleneck,episode,disagreement
from event_gate import GuardedBank
from event_bounds import intervals

def run(lib,kind,seed):
    bank,q,truth,spans=challenge('warp' if kind=='clean' else 'outlier',seed,96)
    if kind=='right':
        bank=[r[::-1].copy() for r in bank]
        q=[r[::-1].copy() for r in q]
        spans=np.array(list(map(len,q)))[:,None]-spans[:,::-1]
    b=GuardedBank(lib['Search'](1),bank,lib['frames'],lib['choose'],lib['forward'])
    assert b.route(q).all()
    front=b.event
    result,trace=front.propose(q,True,event_bounds=True)
    packed=front.ev.events(lib['frames'](q,1),front.h)
    choices=intervals(packed,result['start'][:,0],result['end'][:,0],trace['strong'])
    hits=unique=joint=ambiguous=0
    for key,truth_id,target,opts in zip(result['ids'][:,0],truth,spans,choices):
        hits+=int(key==truth_id)
        unique+=int(len(opts)==1)
        joint+=int(key==truth_id and tuple(target) in opts)
        ambiguous+=int(len(opts)==2)
    observed=int(((spans[:,0]==result['start'][:,0])&(spans[:,1]==result['end'][:,0])).sum())
    assert hits==joint==96
    if kind=='clean':assert observed==unique==96
    else:assert observed==0 and ambiguous==96
    return dict(n=len(q),id_hits=hits,primary_exact=observed,one_span=unique,
                two_spans=ambiguous,truth_in_set=joint)
def main():
    root=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else HERE.parent/'seek9'
    lib=reference(root)
    result={k:run(lib,k,2026122924+i) for i,k in enumerate(('clean','left','right'))}
    result['source']={k:digest(HERE/k) for k in ('event_bounds.py','run_bound_checks.py',
                       'event_gate.py','event_retrieve.py','event_seek.c','run_event_checks.py')}
    result['kernel']=check_bottleneck(lib,EventKernel(1))
    result['strong_false_two_worlds']=episode(lib,lib['Search'](1),disagreement())[0]['strong_false']
    print(result)
    (HERE/'bound_checks.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
if __name__=='__main__':main()
