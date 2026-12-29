"""Post-hoc exact decompositions of existing matched comparisons. No extra fitted arm."""
import argparse
import json
from pathlib import Path
from energy import ARMS,METHODS,N,np,check,sha
from evaluate_matched import recover


def partition(a):
    check(a.shape==(N,3) and np.isfinite(a).all(),'shape')
    def stats(v):
        s=v.mean(axis=0)
        return dict(mean=float(s.mean()),leads=s.tolist())
    anchor=np.arange(N)%32==31
    return dict(all=stats(a),early=stats(a[:64]),late=stats(a[64:]),
                anchor=stats(a[anchor]),nonanchor=stats(a[~anchor]))


def prior(v):
    costs=v.copy()
    costs[31::32]=0.
    return np.concatenate([np.zeros_like(costs[:1]),np.cumsum(costs[:-1],axis=0)])


def split(p,y,left,right):
    def get(name):return p[:,:,METHODS.index(name)]
    def loss(q):return (q-y)**2
    shared=np.stack([get(k) for k in ('analytic','old','frames','combined')],axis=2)
    common=np.exp(-.5*prior((shared-y[:,:,None])**2))
    total=common.sum(axis=2)
    u=(shared*common).sum(axis=2)/total
    def details(name):
        branch=get(name)
        mass=np.exp(-.5*prior(loss(branch)))
        ratio=mass/(mass+total)
        mixed=get('mix_'+name)
        check(abs(ratio[0]-.2).max()<1e-15,'initial prior')
        check(abs(u+ratio*(branch-u)-mixed).max()<1e-12,'mixed posterior')
        return branch,ratio,mixed
    a,pi,mix_a=details(left)
    b,rho,mix_b=details(right)
    factor=mix_a+mix_b-2*y
    signal=(pi+rho)*.5*(a-b)*factor
    allocation=(pi-rho)*.5*(a+b-2*u)*factor
    contrast=loss(mix_a)-loss(mix_b)
    hidden=loss(get('hidden_'+left))-loss(get('hidden_'+right))
    left_gap=loss(a)-loss(get('hidden_'+left))
    right_gap=loss(b)-loss(get('hidden_'+right))
    physical=loss(a)-loss(b)
    error=max(float(abs(signal+allocation-contrast).max()),
              float(abs(hidden+left_gap-right_gap-physical).max()))
    check(error<1e-12,'loss identity')
    return dict(primary=left,comparator=right,peak_discrepancy=error,
                mixed_change=partition(contrast),prediction_component=partition(signal),
                allocation_component=partition(allocation),direct_change=partition(physical),
                analytical_change=partition(hidden),primary_numerical_change=partition(left_gap),
                control_numerical_change=partition(right_gap))


def run(inputs,private,receipt,results):
    _,_,_,_,y,p=recover(inputs,private,receipt)
    report=json.loads(results.read_bytes())
    check(report['issued']==sha(receipt.read_bytes()),'issuer')
    pairs={name:split(p,y,'continuous',name) for name in ARMS[:3]}
    for name,d in pairs.items():
        for key,term,other in [('physical','direct_change',name),('same_hidden','analytical_change','hidden_'+name),
                               ('mixtures','mixed_change','mix_'+name)]:
            expected=np.asarray(report['comparisons'][key][other]['leads'])
            check(abs(expected+d[term]['all']['leads']).max()<1e-12,'original contrast')
    return dict(receipt=report['issued'],results=sha(results.read_bytes()),pairs=pairs,
                sign='positive means higher loss for continuous',post_hoc=True,
                changes_eligibility=False,reran_backbone=False)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for key in ('inputs','private','receipt','results'):cli.add_argument(key,type=Path)
    a=cli.parse_args()
    print(json.dumps(run(a.inputs,a.private,a.receipt,a.results),indent=2,sort_keys=True,allow_nan=False))
