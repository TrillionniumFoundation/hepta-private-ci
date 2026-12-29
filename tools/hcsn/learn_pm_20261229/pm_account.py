"""Post hoc accounting of differences among fixed arms. No new forecast is generated."""
import argparse
import json
from pathlib import Path
from pm import LEADS,METHODS,sha,np,check
from pm_score import readback


def account(inputs,private,receipt,scores):
    info,z,_,mask,y,p=readback(inputs,private,receipt)
    result=json.loads(scores.read_bytes())
    check(result['issued']==sha(receipt.read_bytes()),'receipt')
    loss={k:(p[...,j]-y)**2 for j,k in enumerate(METHODS)}
    def show(values):
        use=[values[mask[:,i],i] for i in range(3)]
        avg=[float(v.mean()) for v in use]
        return dict(mean=float(np.mean(avg)),leads=avg,
                    early=[float(v[:64].mean()) for v in use],
                    late=[float(v[64:].mean()) for v in use])
    paths={}
    for names in [('old','hourly','combined','hidden','physical'),
                  ('hourly','combined','hidden','physical'),
                  ('combined','plain','physical'),
                  ('surrogate','hidden','physical'),
                  ('reset','reset_same','physical'),
                  ('hedge','analytic','native','combined','hidden','physical')]:
        change=loss[names[-1]]-loss[names[0]]
        steps=[loss[b]-loss[a] for a,b in zip(names,names[1:])]
        check(np.max(abs(change-np.sum(steps,axis=0))[mask])<1e-14,'telescope')
        total=show(change)
        gain=result['physical_vs_control'][names[0]]['mean']
        check(abs(total['mean']+gain)<1e-12,'score')
        paths[names[0]]=dict(arms=names,changes=list(map(show,steps)),total=total)
    # Separate correction and base effects in clipped space, as defined by the protocol.
    physical_direct=p[...,27]-p[...,24]
    ideal_direct=p[...,23]-p[...,21]
    contracts=np.abs(physical_direct-ideal_direct)
    outcome={}
    for i,k in enumerate(('surrogate','reset','physical')):
        a=z[...,64+i]
        d=z[...,67+i]
        outcome[k]=dict(alpha=show(a),absolute_delta=show(np.abs(d)),
                        absolute_correction=show(np.abs(d*a)),
                        zero_scored=((a==0)&mask).sum(axis=0).tolist(),
                        one_scored=((a==1)&mask).sum(axis=0).tolist())
    return dict(issued=result['issued'],score=sha(scores.read_bytes()),leads=LEADS,
                sign='later minus earlier squared loss, positive means worse',
                paths=paths,effective_update=outcome,
                max_clipped_correction_gap=float(contracts[mask].max()),
                physical_minus_same_hidden_magnitude=show(abs(p[...,27]-p[...,23])),
                valid=mask.sum(axis=0).tolist(),reran_backbone=False,test_only=True)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('inputs','private','receipt','scores'):cli.add_argument(name,type=Path)
    a=cli.parse_args()
    print(json.dumps(account(a.inputs,a.private,a.receipt,a.scores),indent=2,sort_keys=True,allow_nan=False))
