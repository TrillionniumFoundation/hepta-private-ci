"""Derive deterministic displays from the already frozen final statistics.
No model, law evaluator, entropy acquisition, or new statistical test is called.
"""
import hashlib, json, sys, time
from fractions import Fraction as F
from pathlib import Path

def identity(path):
    b=Path(path).read_bytes()
    return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}

def main():
    cpu=time.process_time()
    base=Path(sys.argv[1]); request=Path(sys.argv[2]); out=Path(sys.argv[3])
    s=json.loads((base/'fresh_run_v1/STATISTICS.public.json').read_text())
    r=json.loads((base/'fresh_run_v1/RESULT.public.json').read_text())
    p=json.loads((base/'fresh_process_v1/PROCESS_COST.public.json').read_text())
    req=json.loads(request.read_text())
    assert p['successful_complete_process'] and p['returncode']==0
    assert s['complete'] and s['count']==32768 and r['counts']['worlds_complete']==32768
    coord={(a['law'],a['coordinate']):a for a in s['coordinates']}
    rows=[]; tails={}; checks=0
    for law in ('learned','independent'):
        t=F(coord[(law,'tail')]['empirical_mean']); assert t>F(1,10)
        tails[law]={'parent_OOD_root_tail_exact':str(t),'parent_OOD_root_tail':float(t),
                    'mixture_evalue_lower':coord[(law,'tail')]['mixture_lower'],
                    'population_tail_test_passed':coord[(law,'tail')]['passed']}
        for q in s['quality']:
            label=q['proposal']; a=coord[(law,label)]; g=F(a['empirical_mean'])
            tc=t-g/2; assert tc>F(1,10); checks+=1
            rows.append({'law':law,'proposal':label,'OOD_mean_delta_exact':str(g),'OOD_mean_delta':float(g),
               'equal_mixture_mean_delta_exact':str(g/2),'equal_mixture_mean_delta':float(g/2),
               'empirical_OOD_and_equal_mixture_risk_delta_exact':'0',
               'empirical_OOD_J_delta_exact':str(g),'empirical_equal_mixture_J_delta_exact':str(g/2),
               'calls_delta_exact':'0','candidate_OOD_root_tail_exact':str(tc),
               'candidate_OOD_root_tail':float(tc),'sign_counts':q['sign_counts'][law],
               'mixture_evalue_lower':a['mixture_lower'],
               'conditional_model_quality_pass':q['conditional_model_quality_pass'],
               'registered_OOD_lower':q['OOD_improvement_lower'],
               'registered_equal_mixture_lower':q['pooled_improvement_lower']})
    result={'schema':'hepta.root-scope.completed-summary.v1',
       'observed_worlds':{'OOD':32768,'IID':0},'rows':rows,'tail':tails,
       'quality_passes':s['quality'],'fresh_full_Actor_returns':sum(v for k,v in r['Actor_counts'].items() if k.endswith('_predict_returns')),
       'fresh_endpoint_returns':sum(v for k,v in r['evaluation_counts'].items() if k.endswith('_endpoint_returns')),
       'fresh_full_PMF_flows':0,'all_inputs_unchanged':r['all_bound_inputs_unchanged'],
       'outer_process':p,'nested_worker_CPU_seconds':r['CPU_seconds'],'nested_worker_wall_seconds':r['wall_seconds'],
       'family_alpha':s['family_alpha'],'family_size':s['family_size'],'total_error_upper':req['total_error_upper'],
       'empirical_risk_identity':{
          'new_inferential_alpha':'0','post_run_deterministic_checks':checks,
          'candidate_root_tail_identity':'T_candidate = T_parent - G/2',
          'premise':'Frozen root-only SUBMIT side graph, zero terminal fee, identical all nonroot paths, same latent outcome law.',
          'observed_condition':'Both empirical parent and each candidate OOD root tails exceed 1/10.',
          'conclusion':'Their empirical OOD CVaR and equal-weight hybrid mixture CVaR are exactly equal: a minimizer eta>=1 exists for both and all hinge expectations above 1 are identical.',
          'hybrid_mixture_scope':'Observed OOD empirical distribution plus any common declared IID parent distribution, half each; no fresh IID empirical sample was drawn.',
          'population_limitation':'This deterministic empirical identity does not establish population risk equality. Registered population claim remains risk nonincrease under the declared premises.'},
       'claims_excluded':['pure weight-only policy promotion','old 216 quality gates passed','pairwise Direct superior to Adam','real-market validity','auxiliary compute priced in original J','unconditional external provenance or all-world implementation proof'],
       'sources':{'statistics':identity(base/'fresh_run_v1/STATISTICS.public.json'),'worker_result':identity(base/'fresh_run_v1/RESULT.public.json'),'outer_process':identity(base/'fresh_process_v1/PROCESS_COST.public.json'),'request':identity(request)},
       'postprocessing_CPU_seconds':time.process_time()-cpu,'new_Actor_calls':0,'new_worlds':0,'new_entropy':0}
    out.write_text(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
    print(json.dumps({'out':str(out),'identity':identity(out),'summary_CPU':result['postprocessing_CPU_seconds'],'rows':[{k:v for k,v in a.items() if k in ('law','proposal','OOD_mean_delta','equal_mixture_mean_delta','conditional_model_quality_pass')} for a in rows]},ensure_ascii=False))
if __name__=='__main__':main()
