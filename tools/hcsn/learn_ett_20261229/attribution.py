"""Post hoc accounting of every frozen comparison, without generating new predictions."""
from pathlib import Path
import argparse
import json
from issue import EXPERTS, METHODS, N, LEADS, sha, check, np
from evaluate import material


def profile(values):
    return dict(mean=float(values.mean()),sites=values.mean(axis=(0,2,3)).tolist(),
                leads=values.mean(axis=(0,1,3)).tolist(),
                sites_and_leads=values.mean(axis=(0,3)).tolist(),
                early=float(values[:64].mean()),late=float(values[64:].mean()))


def identify(root,private,receipt,result):
    ref=json.loads(receipt.read_bytes())
    sealed=json.loads(result.read_bytes())
    check(sealed['seal']==sha(receipt.read_bytes()),'seal link')
    _,_,truth,p=material(root,private,ref)
    experts=p[...,:12]
    losses=(truth[...,None]-p)**2
    history=np.zeros_like(experts)
    history[1:]=np.cumsum(losses[:-1,...,:12],axis=0)
    ex=np.exp(-.5*(history-history.min(axis=-1,keepdims=True)))
    w=ex/ex.sum(axis=-1,keepdims=True)
    fixed=w.copy()
    fixed[64:]=w[64]
    leader=np.zeros_like(w)
    leader[...,11]=1.
    shifted=np.roll(w,3,axis=-1)
    wrong=np.exp(.5*(history-history.max(axis=-1,keepdims=True)))
    opposed=wrong/wrong.sum(axis=-1,keepdims=True)
    mix=dict(fast=leader,equal=np.full_like(w,1/12),frozen=fixed,misroute=shifted,opposed=opposed)
    analytic=p[...,16]
    check(np.max(abs(analytic-(w*experts).sum(axis=-1)))<1e-12,'analytical estimate')
    site=losses[...,17]-losses[...,16]
    recurrent=losses[...,18]-losses[...,17]
    actual=losses[...,18]-losses[...,16]
    check(np.max(abs(actual-site-recurrent))<1e-14,'state path')
    report={}
    for k,c in mix.items():
        j=METHODS.index(k)
        base=p[...,j]
        check(np.max(abs(base-(c*experts).sum(axis=-1)))<1e-12,'control representation')
        exposure=(w-c)*(experts-base[...,None])
        share=exposure*(analytic+base-2*truth)[...,None]
        estimated=share.sum(axis=-1)
        analytical=losses[...,16]-losses[...,j]
        physical=losses[...,18]-losses[...,j]
        residual=abs(estimated+site+recurrent-physical)
        check(np.max(residual)<1e-12,'flow')
        expected=sealed['scores'][k]['comparison']
        check(abs(float(physical.mean())+expected['improvement'])<1e-12,'comparison sign')
        check(int(np.sum(physical.mean(axis=0)<-1e-10))==expected['wins'],'stream count')
        check(np.max(abs(np.array(expected['lead_gain'])+physical.mean(axis=(0,1,3))))<1e-12,'horizon')
        report[k]=dict(analytical=profile(analytical),physical=profile(physical),
                       mean_expert_share_by_lead=share.mean(axis=(0,1,3)).tolist(),
                       largest_per_event_residual=float(residual.max()))
    routes=(w**2).sum(axis=-1)
    raw={}
    parent=sealed['scores']['physical']['rmse']
    for k in METHODS[:-1]:
        r=sealed['scores'][k]
        raw[k]=dict(wins=int((np.asarray(r['rmse'])>parent).sum()))
        if 'rmse_unclipped' in r:
            raw[k]['vs_unclipped']=int((np.asarray(r['rmse_unclipped'])>parent).sum())
    return dict(test_only=True,issue=sha(receipt.read_bytes()),result=sha(result.read_bytes()),
                experts=EXPERTS,leads=LEADS,signed_cost='positive means higher loss for the physical or analytical arm',
                reset_minus_analytic=profile(site),physical_minus_reset=profile(recurrent),
                physical_minus_analytic=profile(actual),comparisons=report,raw_rmse_physical_wins=raw,
                coefficient_inverse_hhi=profile(1/routes),
                mean_weights_per_lead=w.mean(axis=(0,1,3)).tolist())


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('inputs','private','receipt','result'):
        cli.add_argument(name,type=Path)
    x=cli.parse_args()
    print(json.dumps(identify(x.inputs,x.private,x.receipt,x.result),
                     sort_keys=True,indent=2,allow_nan=False))
