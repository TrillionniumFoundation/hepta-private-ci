"""Verify aggregate observations only. Requires no model, text, archive or third-party package."""
from pathlib import Path
from hashlib import sha256
import json
import math
P=Path(__file__).resolve().parent
PIN='22fb2d48dd6adf0f3a15ff351c4c552c6b6107785d422152ea906a0eb46c746f'
def ck(test,label):
    if not test:raise ValueError(label)

def rows(m):
    widths=dict(early=4,final=16,value=1,z=7,reference_prior=1,stop=1,root=1,late=1,
                root_scaled=1,late_scaled=1,gap=1,z_consistency=1)
    aggregate={}
    ck(len(m['per_seed'])==4,'seeds')
    for key,w in widths.items():
        data=[row[key] for row in m['per_seed']]
        ck(all(n==37*w and 0<=z<=n and (e==0)==(n==z) and math.isfinite(e) and e>=0 for n,z,e in data),key)
        aggregate[key]=[sum(r[0] for r in data), sum(r[1] for r in data), max(r[2] for r in data)]
    for key,w in dict(grad=20,product=4,fd=4,exact_product=4,recovered_gradient=20).items():
        n,z,e=m['known_gradient'][key]
        ck(n==w and 0<=z<=n and math.isfinite(e) and e>=0 and (e==0)==(n==z),'grad '+key)
        aggregate[key]=[n,z,e]
    mx={k:r[2] for k,r in aggregate.items()}
    actual=[max(mx['early'],mx['final'])]+[mx[k] for k in ('value','z','grad','fd','product')]
    ck(actual==m['reported_max'],'six archived maxima')
    ck(mx['reference_prior']==0,'source policy value')
    ck(max(mx['root_scaled'],mx['late_scaled'])<=4e-14,'reconstructed equations')
    bound=[2e-12,5e-11,5e-11,1e-9,2e-7]
    ck(all(a<b for a,b in zip(actual,bound)),'original thresholds')
    ck(max(m['reported_internal'][2:])<2e-13,'reported flow diagnostics')
    return dict(metrics=aggregate,actual_output_max=actual[0],matches_report=6,
         observations=sum(aggregate[k][0] for k in ('early','final','value','z')),
         zero_absolute_difference=sum(aggregate[k][1] for k in ('early','final','value','z')),
         archived_internal=m['reported_internal'],reconstructed_minus_reported_root=mx['root']-m['reported_internal'][0],
         reconstructed_minus_reported_late=mx['late']-m['reported_internal'][1])

def gates(parts,n,offset):
    ck(len(parts)==4,'seed count')
    for x in parts:
        ck(x['mask']>>offset<2**n and 0<=x['mask'] and x['mask']%(2**offset)==0,'mask')
        k=bin(x['mask']).count('1')
        ck(n==x['n']==x['triggered']+x['unchanged'] and k==x['triggered'],'denominator')
        ck((x['max_raw']>.005)==(k>0) and x['max_refined']<=.005,'old gate')
        ck(x['opt_success']==x['positive']==k and x['min_gain']>0 and x['sum_gain']>=k*x['min_gain'],'gain')
        ck(x['max_triggered']<=1e-5 and x['all_over_target']==n-k and x['gap_change_max']==0,'triggered denominator')
    freq=[sum((r['mask']>>j)&1 for r in parts) for j in range(offset,offset+n)]
    ck(sum(freq)==sum(x['positive'] for x in parts),'positive changes')
    gain=math.fsum(x['sum_gain'] for x in parts)
    return dict(pair_count=4*n,raw_fail_by_seed=[x['triggered'] for x in parts],
         raw_arm_pass=sum(x['max_raw']<=.005 for x in parts),triggered=sum(freq),strict_gain=sum(x['positive'] for x in parts),
         unchanged=4*n-sum(freq),max_raw=max(x['max_raw'] for x in parts),
         max_refined=max(x['max_refined'] for x in parts),max_triggered=max(x['max_triggered'] for x in parts),
         contexts_by_failed_seeds_0_to_4=[freq.count(i) for i in range(5)],min_triggered_gain=min(x['min_gain'] for x in parts),
         mean_all_gain=gain/(4*n),mean_triggered_gain=gain/sum(freq),
         triggered_above_target=sum(x['all_over_target']-x['unchanged'] for x in parts),
         all_above_target=sum(x['all_over_target'] for x in parts),
         iterations=sum(x['iterations'] for x in parts),function_calls=sum(x['calls'] for x in parts))

def verify():
    b=(P/'projection494.json').read_bytes()
    ck(sha256(b).hexdigest()==PIN,'projection')
    x=json.loads(b)
    t=x['provenance']
    ck(t['source_counts']==dict(science_repo=18,actor_data=7) and t['bundle_members']==30 and
       t['manifest_items']==14 and len(t['objects'])==10,'identities')
    ck(t['objects']['ACTUAL_FLOW_POLICY_REPLAY.npz']==[22780,'6b8ce2842d5c89d3cb04be447240e3975a4cf453',
       '2f8ef3eece143df3d994a72c7baa1493f8998a325b2199113dbf29623f774e2b'],'NPZ')
    ck(t['thresholds']==dict(output_error=2e-12,value_error=5e-11,z_error=5e-11,
       full_gradient_error=1e-9,directional_finite_difference_error=2e-7,actor_policy_reconstruction_error=5e-13),'thresholds')
    ck(t['training_steps']==t['parameter_updates']==0 and not t['cloud_science_receipt'] and t['cloud_unresolved'],'route')
    ck(t['older_complete']==len(t['older_means'])==4 and t['older_protocol_steps']==1000 and
       t['older_parameters']==98 and t['older_contexts']==24,'earlier training')
    ck([s for s,h,k in x['gates']]==list(range(291201,291205)),'seeds')
    metrics={mode:rows(x['mode'][mode]) for mode in ('raw','refined')}
    held=gates([h for s,h,k in x['gates']],36,0)
    known=gates([k for s,h,k in x['gates']],1,36)
    return dict(commit=t['commit'],projection=PIN,metrics=metrics,heldout=held,known=known,actual_training_steps=0,
        policies=2*(held['pair_count']+known['pair_count']),gradient_policies=2,
        directions=8,prior_training_mean_increased=sum(end>start for start,end,gap in t['older_means']),
        recorded_arrays=2*len(x['shape']),f64_count=2*sum(math.prod(shape) for shape in x['shape'].values()),
        compared_flow_outputs=2*148*20,compared_u=296,compared_z=296*7,compared_gradient_entries=40,
        scientific_transport_outer_seconds=t['reported_seconds'])

if __name__=='__main__':print(json.dumps(verify(),indent=2,sort_keys=True,allow_nan=False))
