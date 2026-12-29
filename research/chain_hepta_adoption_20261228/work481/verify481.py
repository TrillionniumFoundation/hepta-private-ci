"""Offline independent replay. This reads a numeric projection, no source files or raw logs."""
import base64, hashlib, json, math, struct, zlib
from pathlib import Path

P=Path(__file__).resolve().parent
H='tools/hcsn/'
Q=H+'qualification_20261229/'
RUN=Q+'run_cpu.py'
PREF=Q+'renewal_inputs.py'
TEST=Q+'renewal_inputs_tests.py'
PIN='2c12973d59b3b45a3b76b41d0fe7c7418cfabc6692cd6e9dfd625c72252a98cb'
LIMITS={'theta_memory':42,'analytic_target':41,'renewal_risk':1550,'positive_weight_q48':195}
SEVEN=set(LIMITS)|{'hx_renewal','hx_opposed','hx_readout'}

def ck(condition):
    if not condition:
        raise ValueError('projection mismatch')
def sha(b): return hashlib.sha256(b).hexdigest()
def decode(x,n):
    return struct.unpack('>%dd'%n,zlib.decompress(base64.b64decode(x,validate=True)))

def chain(p):
    r=p['reported']
    a=p['archive']
    ck(r['commit']==a['github_sha']=='d1d04825be0e59d52fe8798b8df69d61c6bfab30')
    ck(r['art']==[18135484145,a['bytes'],'sha256:'+a['sha']])
    ck(r['job']==[162428927639,52502862332,'cpu','completed','success'])
    passed={n:run for run,n,s,c in r['runs'] if s=='completed' and c=='success'}
    cancelled={n:run for run,n,s,c in r['runs'] if s=='completed' and c=='cancelled'}
    ck(len(r['runs'])==3 and passed=={'HCSN numerical qualification':r['job'][1]})
    ck(cancelled=={'postmerge-ci':52502862213,'blocking-ci':52502862218})
    ck(r['steps']==[[i,'completed','success'] for i in (1,2,3,4,5,6,7,13,14,15)])
    ck(p['previous_failure']==52496722335 and p['prior_zip']==[52490923799,162388571644,18131757996])
    ck(p['recorded_test_methods']==8 and p['controls'][TEST][2]==p['previous_test_digest'])
    return dict(commit=a['github_sha'],run=r['job'][1],job=r['job'][0],artifact=r['art'][0],cancelled=cancelled,
                passed_step_numbers=[s[0] for s in r['steps']],test_blob=p['controls'][TEST][0],
                input_step_passed=True,individual_hosted_test_log=False,repository_green_not_established=True)

def inventory(p):
    inputs=p['inputs']
    refs=p['required']
    observed=p['preflight']
    ck(observed['passed'] and not observed['errors'] and observed['required_count']==observed['observed_count']==len(refs)==39)
    ck(observed['preflight_sha256']==inputs[PREF][0][-1]==p['controls'][PREF][-1])
    ck(inputs[RUN][0][-1]==p['controls'][RUN][-1])
    ck(set(refs).isdisjoint(inputs) and len(inputs)==27 and TEST not in inputs)
    prior_missing=[]
    for k,(current,hashes,indices,sparse,push) in refs.items():
        # Local historical input set, preflight, new before/after, prior CI before/after.
        h=[None if n is None else hashes[n] for n in indices]
        ck(len(h)==7 and h[:5]==[current[-1]]*5 and sparse)
        ck(h[5]==h[6] and h[5] in (None,current[-1]))
        if h[5] is None:
            prior_missing.append(k)
    ck(sorted(prior_missing)==[H+'stochastic_renewal_20261229/'+n for n in ('RESULTS.local.v1.json','qualify.py')])
    ck(sum(v[0][2]==0 for v in refs.values())==3)
    added=[k for k,(c,h,s,t) in inputs.items() if h is None]
    changed=[k for k,(c,h,s,t) in inputs.items() if h and c[-1]!=h]
    ck(added==[PREF] and changed==[RUN] and all(v[-2] for v in inputs.values()))
    ck(p['workflow']==[14,15] and sum(r[-1] for r in refs.values())==2 and sum(r[-1] for r in inputs.values())==25)
    ck(len(p['references'])==22 and all(k in SEVEN and 0<=idx<len(inputs) for k,idx in p['references']))
    return dict(inputs=len(inputs),previous_identical=len(inputs)-len(added)-len(changed),changed=changed,added=added,
                stage_references=len(p['references']),unique_stage_references=len({i for _,i in p['references']}),
                files=len(refs),bytes=sum(r[0][2] for r in refs.values()),empty=3,
                archived_coverage=len(refs)-len(prior_missing),restored_paths=prior_missing,
                restored_bytes=sum(refs[k][0][2] for k in prior_missing),
                declared_matching_push={'required':sum(v[-1] for v in refs.values()),'inputs':sum(v[-1] for v in inputs.values())})

def stages(a,v4):
    ck(a['execution']=='CPU' and a['all_sections_passed'] and a['schema'].endswith('.v4' if v4 else '.v3'))
    if v4:
        ck(a['selection']=='all' and a['sections']['renewal_risk']['required_input_binding_passed'])
    ck(a['environment']['cuda_available'] is False and a['python']=='3.12.16')
    ck(set(a['sections'])==SEVEN|{'torch_long_duration'})
    torch=a['sections']['torch_long_duration']
    ck(torch==dict(tests=4,failures=0,errors=0,passed=True))
    expected={'SUMMARY.json','torch.log'} | ({'INPUT_PREFLIGHT.json'} if v4 else set())
    for k in SEVEN:
        expected.update(k+'.'+ext for ext in ('json','stdout','stderr'))
        r=a['sections'][k]
        ck(r['returncode']==0 and r['passed'] and len(r['result_digest'])==64)
        if k in LIMITS:
            ck(r['counts']==[LIMITS[k]]*4)
        if k!='theta_memory':
            ck(r['flag'] is True)
        ck(a['members'][k+'.stderr'][0]==0 and a['members'][k+'.json'][0]>0)
    ck(expected==set(a['members']))
    return dict(commit=a['github_sha'],sections=sum(r['passed'] for r in a['sections'].values()),members=len(expected),
                bytes=a['bytes'],decoded_bytes=sum(n for n,h in a['members'].values()),driver_seconds=a['elapsed_seconds'])

def comparison(p):
    old=p['previous']
    new=p['archive']
    ck(new['environment']==old['environment'] and new['torch_methods']==old['torch_methods'])
    ck(set(p['comparisons'])==SEVEN)
    for k,r in p['comparisons'].items():
        ck(r['normalized'][0]==r['normalized'][1])
        if k=='renewal_risk':
            ck(r['changed']==['elapsed_seconds','frozen_after_sha256','frozen_before_sha256'])
        elif k=='hx_readout':
            ck(r['changed']==['cost'] and r['cost_changed']==['peak_process_rss_native_units',
                'script_body_cpu_seconds','script_body_wall_seconds','stages_wall_seconds'])
        else:
            ck(r['changed']==['elapsed_seconds'])
        ck(new['members'][k+'.json'][1]!=old['members'][k+'.json'][1])
    return dict(previous=stages(old,False),current=stages(new,True),normalized_equal=len(p['comparisons']),
                identical_raw_child_json=0,same_torch_method_names=True,environment=new['environment'])

def numerical(p):
    m=p['metrics']
    hx=m['hx']
    ref=hx['reference']
    ck(ref['admitted']+ref['omitted']==ref['profiles_requested']==41)
    ck(hx['channel']['directions']==30 and hx['frozen']==160)
    theta=m['theta']
    ck(theta['revision']==5 and not theta['pretrained'] and theta['updates']==0)
    rd=m['readout']
    table=rd['table']
    ck(rd['split']['edit_rows']+rd['split']['keep_rows']==table['rows']==24)
    ck(rd['operations']['feature_sequences_evaluated']*table['tokens_per_row']==rd['operations']['hx_tokens_evaluated']==384)
    ck(table['rank']==table['columns']==4)
    op=m['opposed']
    ck(op['cases']==360)
    maxima={k:max(decode(v,360)) for k,v in op['errors'].items()}
    ck(maxima==op['maxima'] and max(op['sequence']['errors'])==op['sequence']['maximum_scaled_error'])
    ana=m['analytic']
    ck(ana['revision']==2 and ana['count']==2002 and ana['bank']==151)
    errors=decode(ana['errors'],ana['count'])
    ck(max(errors)==ana['recorded'] and math.fsum(x*x for x in errors)/len(errors)==ana['mse'])
    rr=m['risk']
    n=LIMITS['renewal_risk']
    errs=decode(rr['errors'],n)
    lim=decode(rr['limits'],n)
    ck(sha(struct.pack('>1550d',*errs))==rr['old_fp']!=rr['local_fp'])
    ck(all(0<=e<=t and math.isfinite(t) for e,t in zip(errs,lim)))
    ratios=[e/t for e,t in zip(errs,lim) if t>0]
    ck(len(ratios)==1527 and rr['revision']==2)
    q=m['q48']
    ck(sum(q['batches'])==q['expected_mass']==q['mass']==1<<q['scale'] and q['minimum']>0)
    ck(q['count']==151 and sum(q['groups'].values())==195 and q['scale']==48)
    ck(q['input']==p['inputs'][H+'analytic_target_20261229/RESULTS.portable_v2.json'][0][3])
    ck(q['weight_sha']=='913a9dd113e996ad8b70f6c4b0511843721608941f39218b5fc27820080a0e73')
    return dict(torch_tests=4,explicit_counts=LIMITS,hx_reference_points=ref['admitted']*ref['points_per_admitted_profile'],
                hx_profiles=[ref['admitted'],ref['profiles_requested']],hx_frozen=hx['frozen'],readout=rd,
                opposed_cases=op['cases'],opposed_maxima=maxima,analytic_grid=len(errors),
                analytic_max=max(errors),analytic_mse=ana['mse'],risk_zero_limits=n-len(ratios),
                risk_positive_limits=len(ratios),risk_max_fraction=max(ratios),risk_same_as_prior_ci=n,
                q48_count=q['count'],q48_mass=q['mass'],q48_groups=q['groups'])

def main():
    raw=(P/'projection481.json').read_bytes()
    ck(sha(raw)==PIN)
    p=json.loads(raw)
    print(json.dumps(dict(scope=chain(p),binding=inventory(p),archives=comparison(p),evidence=numerical(p)),indent=2,sort_keys=True))
if __name__=='__main__':
    main()
