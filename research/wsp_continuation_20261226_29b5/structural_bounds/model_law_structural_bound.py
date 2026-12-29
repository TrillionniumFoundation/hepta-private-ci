"""Post-execution model-law inference from a countable threshold envelope.

Uses frozen third-study PMFs. No new worlds, policy fitting, model loading or
replacement of the original confidence gates. Coverage is conditional on the
all-world FOSD/early-stopping theorem and the declared independent world draws.
"""
from pathlib import Path
from fractions import Fraction as F
import argparse,gzip,hashlib,json,math,time

RESULT_SHA='0850c2aee3b792f0003978b2348e5bfa30f16308ab70991ad0057727fda51603'
ARMS=('fosd_direct','fosd_adam')
COHORTS=('iid','ood')
N=512
ALPHA=F(1,100)

def need(ok,code):
    if not ok:raise ValueError(code)
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def wire(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def ceil_log2_reciprocal(alpha):
    need(0<alpha<1,'ALPHA')
    a=0
    while F(1,1<<a)>alpha:a+=1
    return a
def lower_frequency(k,n,alpha):
    need(type(k) is int and type(n) is int and 0<=k<=n and n>0,'BINOMIAL_COUNTS')
    a=ceil_log2_reciprocal(alpha)
    if not k:return F(),a,None
    exponent=(a+k-1)//k
    lower=F(k,3*n*(1<<exponent))
    need(F(math.comb(n,k))*lower**k<=alpha,'EXACT_UNION_TAIL_BOUND')
    return lower,a,exponent
def distribution(record):
    total=F();calls=F();payoff={};seen=set()
    for reward,n,p in record['joint']:
        x,p=F(reward),F(p)
        need(type(n) is int and 1<=n<=7 and p>0 and (x,n) not in seen,'JOINT_ROW')
        seen.add((x,n));total+=p;calls+=n*p;payoff[x]=payoff.get(x,F())+p
    need(total==1 and calls==F(record['calls']),'PMF_AND_CALLS')
    need(payoff=={F(x):F(p) for x,p in record['payoff']},'PAYOFF_MARGINAL')
    mean=sum((x*p for x,p in payoff.items()),F())
    need(mean==F(record['mean']),'MEAN_IDENTITY')
    return payoff,calls,mean
def fosd(parent,child):
    pc=cc=F()
    for x in sorted(set(parent)|set(child)):
        pc+=parent.get(x,F());cc+=child.get(x,F());need(pc>=cc,'OBSERVED_MODEL_FOSD')
    need(pc==cc==1,'CDF_COMPLETE')
def exponential_lower(x):
    return sum((F(x)**k/math.factorial(k) for k in range(25)),F())

def run(root,outdir):
    start,wall=time.process_time(),time.monotonic()
    outdir.mkdir(parents=True,exist_ok=False)
    result_raw=(root/'RESULT.private.json').read_bytes()
    need(hashlib.sha256(result_raw).hexdigest()==RESULT_SHA,'FROZEN_THIRD_RESULT')
    result=json.loads(result_raw);need(result['passed'] and result['pairs']==N and result['worlds']==2*N,'COMPLETE_THIRD_STUDY')
    manifest_raw=(root/'OUTPUT_MANIFEST.private.json').read_bytes();manifest=json.loads(manifest_raw)
    need(manifest['result']==pin(result_raw) and manifest['files']['RESULT.private.json']==pin(result_raw),'OUTPUT_RESULT_BINDING')
    data={(c,a):[] for c in COHORTS for a in ARMS};inputs=[]
    for cohort in COHORTS:
        for index in range(N):
            name=f'worlds/{cohort}/{index:04d}.jsonl.gz';p=root/name;raw=p.read_bytes()
            need(pin(raw)==manifest['files'][name],'RECORDED_WORLD_PIN')
            rows=[json.loads(v) for v in gzip.decompress(raw).splitlines() if v]
            need(len(rows)==1,'ONE_WORLD');w=rows[0]
            need(w['split']==cohort and w['index']==w['pair_id']==index,'WORLD_PAIR')
            need(w['models']==result['models'] and w['policies']==result['policies'],'FROZEN_POLICIES')
            bp,bn,bm=distribution(w['laws']['learned']['e6'])
            for arm in ARMS:
                cp,cn,cm=distribution(w['laws']['learned'][arm]);fosd(bp,cp)
                delta=bn-cn;need(0<=delta<=6 and cm>=bm,'OBSERVED_MODEL_MONOTONICITY')
                data[cohort,arm].append(delta)
            inputs.append({'path':name,**pin(raw)})
    rows=[];selected=[]
    for cohort in COHORTS:
        for arm in ARMS:
            values=data[cohort,arm];candidate_rows=[]
            for j in range(21):
                tau=F(1<<max(2-j,0),1<<max(j-2,0));alpha=ALPHA/(4*(1<<(j+1)))
                k=sum(v>=tau for v in values);lower,a,e=lower_frequency(k,N,alpha)
                # Qualification of the data-dependent count inversion at every
                # possible count; no world samples enter this monotonicity check.
                prev=F()
                for count in range(N+1):
                    value=F() if count==0 else F(count,3*N*(1<<((a+count-1)//count)))
                    need(value>=prev,'COUNT_MONOTONICITY');prev=value
                row={'cohort':cohort,'candidate':arm,'parent':'e6','j':j,'threshold':str(tau),
                     'successes':k,'n':N,'alpha_coordinate':str(alpha),'A':a,'exponent':e,
                     'event_probability_lower':str(lower),'expected_task_calls_saved_lower':str(tau*lower)}
                candidate_rows.append(row);rows.append(row)
            best=max(candidate_rows,key=lambda r:(F(r['expected_task_calls_saved_lower']),-r['j']))
            selected.append({**best,'selection':'maximum within a simultaneous countable-threshold envelope',
                'empirical_mean_task_calls_saved':str(sum(values,F())/N),
                'positive_worlds':sum(v>0 for v in values)})
    pooled=[]
    for arm in ARMS:
        d=sum((F(r['expected_task_calls_saved_lower']) for r in selected if r['candidate']==arm),F())/2
        pooled.append({'cohort':'pooled','candidate':arm,'parent':'e6',
            'model_mean_improvement_lower':'0','model_CVaR_reduction_lower':'0',
            'expected_task_calls_saved_lower':str(d),'J_proxy_improvement_lower':str(d/100),
            'calls_lower_display':float(d),'J_lower_display':float(d/100),
            'strictly_positive_conditional_model_bound':d>0})
    original=[F(2*9090)/exponential_lower(14),F(2*15150)/exponential_lower(15),F(2*21210)/exponential_lower(15)]
    total=sum(original,F())+ALPHA;need(total<F(1,20),'COMBINED_ERROR_BUDGET')
    need((root/'RESULT.private.json').read_bytes()==result_raw and (root/'OUTPUT_MANIFEST.private.json').read_bytes()==manifest_raw,'UNCHANGED_RESULTS')
    private={'world_task_call_reductions':{cohort:{arm:[str(v) for v in data[cohort,arm]] for arm in ARMS}for cohort in COHORTS},'world_input_identities':inputs}
    raw=wire(private);(outdir/'STRUCTURAL_INPUTS.private.json').write_bytes(raw)
    report={'schema':'hepta.wsp.posthoc-model-structural-confidence.v1','passed':True,'posthoc_analysis':True,
        'not_preregistered_as_a_third_study_analysis':True,'uses_existing_third_study_only':True,
        'result_identity':pin(result_raw),'output_manifest_identity':pin(manifest_raw),'input_identity':pin(raw),
        'new_worlds':0,'new_model_calls':0,'new_PMF_calls':0,'model_updates':0,'production_writes':0,
        'independent_environment_quantities_used':False,'original_42_gates_revised':False,
        'family':'two frozen policies times two cohorts times all thresholds 2^(2-j), j>=0',
        'computed_threshold_indices':list(range(21)),'simultaneous_structural_failure_bound':str(ALPHA),
        'cohort_independence_required_for_pooling':False,'within_cohort_iid_world_draws_required':True,
        'all_world_guard_theorem_required':True,'all_world_implementation_proof_completed':False,
        'scope':'conditional model-law confidence for the task-decision J proxy, excluding auxiliary compute',
        'external_population_validity_verified':False,'deployment_eligible':False,
        'selected_cohort_bounds':selected,'pooled_bounds':pooled,'all_computed_bounds':rows,
        'original_three_family_error_upper':[str(v)for v in original],
        'combined_four_analysis_error_upper':str(total),'combined_error_upper_display':float(total),
        'assumptions':['the same complete own-law PMF semantics and finite valid model domain as the guard theorem',
          'the guarded policy satisfies model-law FOSD and task-count nonincrease for every world in the population',
          'the frozen policies precede this sample; worlds are independent identically distributed within each cohort',
          'the saved complete PMFs and policy implementation match that mathematical object'],
        'source':pin(Path(__file__).read_bytes()),'CPU_seconds':time.process_time()-start,'wall_seconds':time.monotonic()-wall}
    (outdir/'STRUCTURAL_MODEL_BOUND.public.json').write_bytes(wire(report))
    print(json.dumps({'passed':True,'pooled':pooled,'selected':selected,'combined_error_upper':float(total),
                     'CPU_seconds':report['CPU_seconds'],'report':pin((outdir/'STRUCTURAL_MODEL_BOUND.public.json').read_bytes())}))
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,required=True);p.add_argument('--outdir',type=Path,required=True)
    a=p.parse_args();run(a.root,a.outdir)
