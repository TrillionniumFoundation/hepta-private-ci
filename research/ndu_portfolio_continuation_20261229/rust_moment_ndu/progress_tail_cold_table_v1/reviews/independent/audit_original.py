"""Read-only audit of sealed cold-table records; never import or invoke a solver."""
import hashlib, itertools, json, math, os, re, struct, sys, time, traceback
from collections import Counter
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path

BASE = Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229')
B = BASE/'rust_progress_tail_cold_table_candidate_v4'
G, Q = B/'science_gates_v1', B/'science_gates_v1/qualification_v1'
OUT = BASE/'general_solver_reviews_v1/cold_table_actual_v1'
REPORT = dict(schema='hepta.cold-table-independent-record-audit.v1', passed=False,
    new_solver_calls=0, new_model_calls=0, new_root_solves=0, candidate_imports=0,
    scope='Original bytes, raw parsing, recorded reference equations, full policies, declared cost algebra.',
    numerical_limit='Decimal residual re-evaluation is numerical consistency, not a new outward-rounding proof.',
    cases=[], counters={}, current_stage='start')
COUNTS = Counter()
def check(ok, label):
    COUNTS[label] += 1
    if not ok:
        raise AssertionError(label)
def ident(path):
    raw=Path(path).read_bytes()
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def load(path): return json.loads(Path(path).read_text())
def jsonl(path): return [json.loads(x) for x in Path(path).read_text().splitlines()]
def exact_file(path, expected):
    check(ident(path)=={k:expected[k] for k in ('bytes','sha256')}, 'exact-file')
def finite(x): return type(x) in (int,float) and math.isfinite(x)
def rf(x): return Fraction.from_float(float(x))
def native(case, directory):
    raw=(directory/'stdout.tsv').read_bytes(); rows=raw.decode('ascii').splitlines()
    check(raw.endswith(b'\n') and b'\r' not in raw and b' ' not in raw and len(raw)<=8*1024*1024,'raw-syntax')
    rows=[r.split('\t') for r in rows]
    check(rows[0]==['HEPTA_PROGRESS_TAIL_TABLE_NDU_RESULT_V1'],'raw-version')
    check(rows[1]==['BIND']+case['bindings'],'binding')
    check(rows[2]==['INPUT',ident(directory/'input.tsv')['sha256']],'input-digest')
    bits=[struct.pack('>d',v).hex() for v in case['profile']]
    check(rows[3]==['PROFILE']+bits,'profile-bits')
    nodes=case['nodes']; nonterm=sum(n['layer']<case['layers']-1 for n in nodes)
    edges=sum(len(n['actions']) for n in nodes)+nonterm
    check(rows[4]==['COUNTS',str(case['layers']),str(len(nodes)),str(edges)],'counts')
    r=rows[5]; check(r[0]=='ROOT' and len(r)==9,'root-fields')
    rid=int(r[1]); op=list(map(float,r[2:4])); pol=list(map(float,r[4:6]))
    gap=float(r[6]); work=int(r[7]); gate=int(r[8]); bound=case['profile'][4]
    check(rid==case['initial'] and 0<work<=10_000_000 and gate==1 and 0<=gap<=1e-8,'root-gate')
    check(Fraction.from_float(gap)>=max(Fraction(0),rf(op[1])-rf(pol[0])),'root-gap-outward')
    nk=['center_point_calls','linear_backups','cosh_terms','log_terms','geometric_nodes','tail_scalar_steps']
    check(rows[6][0]=='NUMERIC' and len(rows[6])==7,'numeric-fields')
    stats=dict(zip(nk,map(int,rows[6][1:])))
    tk=['enabled','cold_roots','zero_nodes','windows','interpolated','fallback','window_rejections',
        'geometric_rows','tail_lookups','cold_started','cold_operations','domain','first','remainder']
    check(rows[7][0]=='TABLE' and len(rows[7])==15,'table-fields')
    table=dict(zip(tk,[int(x) for x in rows[7][1:12]]+[float(x) for x in rows[7][12:]]))
    check((directory/'stderr.log').read_text()=='COLD_TABLE_V1\t'+'\t'.join(rows[7][1:])+'\n','stderr-diagnostics')
    check(rows[8]==['AUTHORITY','DENY_ALL'],'deny-all')
    def interval(values):
        z=list(map(float,values)); check(len(z)==2 and all(map(finite,z)) and -bound<=z[0]<=z[1]<=0,'finite-interval')
        check(z[0]>=-table['domain'],'graph-domain-clipping'); return z
    states=[]; k=9
    for n in nodes:
        row=rows[k]; k+=1; i=n['id']; rem=case['layers']-1-n['layer']
        check(row[:3]==['STATE',str(i),str(n['layer'])] and len(row)==8,'state-fields')
        choice=row[3] if row[3] in ('-','TAIL') else int(row[3])
        st=dict(choice=choice,optimal=interval(row[4:6]),policy=interval(row[6:8]),actions=[])
        for aidx,a in enumerate(n['actions']):
            row=rows[k];k+=1
            check(row[:3]==['ACTION',str(i),str(aidx)] and len(row)==5,'action-fields')
            st['actions'].append(interval(row[3:]))
        if rem:
            row=rows[k];k+=1
            check(row[:3]==['TAIL',str(i),str(rem)] and len(row)==7,'tail-fields')
            st.update(tail=interval(row[3:5]),pruned=int(row[5]),refined=int(row[6]))
            check(st['pruned'] in (0,1) and st['refined']==int(case['profile'][2]>0 and not st['pruned']),'tail-refine-flag')
            candidates=st['actions']+[st['tail']]
            best=max(range(len(candidates)),key=lambda j:candidates[j][0])
            check(choice==('TAIL' if best==len(st['actions']) else best),'lower-bound-selection')
            check(st['optimal']==[candidates[best][0],max(x[1] for x in candidates)],'optimal-interval-selection')
            if choice=='TAIL':check(st['policy']==st['tail'],'selected-tail-value')
            if st['pruned']:check(bool(st['actions']) and st['tail'][1]<=max(x[0] for x in st['actions']),'pruning-bound')
        else:check(choice=='-' and not n['actions'] and st['optimal']==st['policy'],'terminal-contract')
        states.append(st)
    check(k==len(rows),'no-extra-output')
    check(op==states[rid]['optimal'] and pol==states[rid]['policy'],'root-state')
    parsed=dict(root_id=rid,optimal=op,policy=pol,gap=gap,work=work,precision=True,states=states,stats=stats,table=table)
    check(parsed==load(directory/'NATIVE_PARSED.json'),'independent-raw-parser')
    services=sum(len(n['actions']) for n in nodes)
    selected=sum(s['choice'] not in ('TAIL','-') for s in states)
    steps=sum((case['layers']-1-n['layer'])*s.get('refined',0) for n,s in zip(nodes,states))
    nonlinear=case['profile'][2]>0
    check(table['interpolated']+table['fallback']==services+selected+steps,'backup-count')
    check(table['tail_lookups']==nonterm and table['geometric_rows']==(2 if nonlinear else 1)*(case['layers']-1),'tail-cold-count')
    check(stats['center_point_calls']==table['cold_roots']+(table['fallback'] if nonlinear else 0),'point-root-count')
    check(stats['linear_backups']==(0 if nonlinear else table['fallback']) and stats['geometric_nodes']==0 and stats['tail_scalar_steps']==steps,'numeric-count')
    check(stats['cosh_terms']<=32*stats['center_point_calls'] and stats['log_terms']<=256*stats['center_point_calls'],'series-caps')
    if table['enabled']:
        check(nonlinear and 3<=table['cold_roots']<=256 and table['zero_nodes']==1 and table['windows']==table['cold_roots']-2,'cold-grid-shape')
        check(table['first']==-table['cold_roots']/64 and table['window_rejections']==table['fallback'] and table['remainder']<=1e-10,'cold-domain')
    else:check(all(table[k]==0 for k in ('cold_roots','zero_nodes','windows','interpolated','window_rejections')),'cold-disabled')
    if len(nodes)>0:
        check(table['cold_operations']>=table['cold_roots']+table['windows']+table['geometric_rows'],'cold-cost-included')
        check(0<table['cold_started']<table['cold_started']+table['cold_operations']<work,'cold-work-position')
    rho,lam=map(rf,case['profile'][1:3]); a=1+rho-lam
    k4=15*lam**3/a**7+20*lam**2/a**6+6*lam/a**5
    if table['enabled']:check(rf(table['remainder'])>=k4/Fraction(24*64**4),'fourth-derivative-remainder')
    maxfee=max([0]+[n['wait_fee'] for n in nodes if n['layer']<case['layers']-1]+[a['fee'] for n in nodes for a in n['actions']])
    needed=min(rf(bound),Fraction(max(-n['terminal'] for n in nodes)+(case['layers']-1)*maxfee,10**10))
    check(rf(table['domain'])>=needed and table['first']>=-bound,'graph-domain-bound')
    return parsed

ROOT_EQUATIONS = {}
def reference_records(case, parsed, directory):
    ref=load(directory/'REFERENCE.json'); rows=jsonl(directory/'REFERENCE_ROOTS.jsonl')
    exact=case['profile'][2]==0; convert=Fraction if exact else Decimal
    from_float=Fraction.from_float if exact else Decimal.from_float
    rho,lam=map(from_float,case['profile'][1:3]); a=1+rho
    bound=from_float(case['profile'][4]); tol=Fraction(0) if exact else Decimal('1e-75')
    ticks=lambda x: Fraction(x,10**10) if exact else Decimal(x)/Decimal(10**10)
    check(ref['exact']==exact and ref['decimal_precision']==(None if exact else 100),'reference-mode')
    check(convert(ref['decimal_comparison_allowance'])==tol and ref['decimal_allowance_is_formal_roundoff_bound'] is False,'reference-tolerance')
    cache={}; residuals=[]; iterations=[]
    for row in rows:
        rhs,u,res=map(convert,(row['rhs'],row['value'],row['residual']))
        check(row['exact']==exact and -bound<=u<=0 and rhs not in cache,'recorded-root-domain-unique')
        check(type(row['iterations']) is int and 0<=row['iterations']<=80,'recorded-root-iterations')
        key=(float(case['profile'][1]).hex(),float(case['profile'][2]).hex(),row['rhs'],row['value'])
        if key not in ROOT_EQUATIONS:
            if exact:computed=a*u-rhs
            else:computed=a*u+lam*((u.exp()+(-u).exp())/2).ln()-rhs
            ROOT_EQUATIONS[key]=computed
        computed=ROOT_EQUATIONS[key]
        check(computed==res,'recorded-equation-residual')
        check(abs(res)<= (Fraction(0) if exact else Decimal('1e-85')),'root-residual-gate')
        cache[rhs]=u;residuals.append(abs(res));iterations.append(row['iterations'])
    check(len(rows)==ref['scalar_roots'] and max(residuals,default=0)==convert(ref['max_newton_residual']),'root-ledger-summary')
    check(max(iterations,default=0)==ref['max_newton_iterations'],'root-iteration-summary')
    def lookup(rhs):
        check(rhs in cache,'existing-root-lookup')
        return cache[rhs]
    tails=[]
    for n in case['nodes']:
        rem=case['layers']-1-n['layer']; terminal=ticks(n['terminal']); fee=ticks(n['wait_fee'])
        wanted=convert(ref['values'][n['id']]['tail'])
        if exact:
            check(a**rem*wanted==terminal-fee*sum((a**j for j in range(rem)),Fraction(0)),'exact-tail-identity')
        else:
            u=terminal
            for unused in range(rem):u=lookup(u-fee)
            check(wanted==u,'recorded-tail-chain')
        tails.append(wanted)
    values=ref['values']; check(len(values)==len(case['nodes']),'reference-node-count')
    check(all(v['id']==i for i,v in enumerate(values)),'reference-node-order')
    checks_before=COUNTS['reference-containment']
    def contains(interval,value):
        lo,hi=map(from_float,interval);check(lo-tol<=value<=hi+tol,'reference-containment')
    for n,st,v in zip(case['nodes'],parsed['states'],values):
        i=n['id']; rem=case['layers']-1-n['layer']; opt=convert(v['optimal']); sel=convert(v['selected'])
        contains(st['optimal'],opt);contains(st['policy'],sel)
        check(len(v['actions'])==len(n['actions']),'reference-action-count')
        action_values=list(map(convert,v['actions']))
        for edge,av in zip(n['actions'],action_values):
            check(av==lookup(convert(values[edge['next']]['optimal'])-ticks(edge['fee'])),'action-reference-link')
        if not rem:
            check(opt==sel==ticks(n['terminal']),'reference-terminal')
        else:
            check(opt==max([tails[i]]+action_values),'reference-bellman-maximum')
            choice=st['choice']
            selected_expected=tails[i] if choice=='TAIL' else lookup(
                convert(values[n['actions'][choice]['next']]['selected'])-ticks(n['actions'][choice]['fee']))
            check(sel==selected_expected,'full-selected-policy-recurrence')
            contains(st['tail'],tails[i])
            for iv,av in zip(st['actions'],action_values):contains(iv,av)
    check(COUNTS['reference-containment']-checks_before==ref['containment_checks'],'containment-summary')
    root=case['initial'];loss=convert(values[root]['optimal'])-convert(values[root]['selected'])
    check(loss==convert(ref['selected_loss']) and -tol<=loss<=from_float(parsed['gap'])+tol,'selected-global-loss')
    policies=jsonl(directory/'ENUMERATED_POLICIES.jsonl')
    if case['full_enumeration']:
        decisions=[n for n in case['nodes'] if n['layer']<case['layers']-1]
        combinations=list(itertools.product(*[list(range(len(n['actions'])))+['TAIL'] for n in decisions]))
        check(len(policies)==len(combinations)==ref['policy_enumeration_count'],'enumeration-count')
        for record,combo in zip(policies,combinations):
            choices={str(n['id']):choice for n,choice in zip(decisions,combo)}
            check(record['choices']==choices and len(record['values'])==len(values),'enumeration-complete-order')
            pv=list(map(convert,record['values']))
            for n in reversed(case['nodes']):
                i=n['id'];rem=case['layers']-1-n['layer']
                if not rem:check(pv[i]==ticks(n['terminal']),'policy-terminal')
                elif choices[str(i)]=='TAIL':check(pv[i]==tails[i],'policy-tail')
                else:
                    edge=n['actions'][choices[str(i)]]
                    check(pv[i]==lookup(pv[edge['next']]-ticks(edge['fee'])),'policy-service')
        for i,v in enumerate(values):
            check(convert(v['optimal'])==max(convert(x['values'][i]) for x in policies),'full-enumeration-optimum')
    else:check(not policies and ref['policy_enumeration_count'] is None,'large-reference-scope')
    if case['kind']=='forced':
        wrong=lookup(convert(values[root]['optimal']))
        check(from_float(parsed['optimal'][1])+tol<wrong,'no-extra-g')
    if case['kind']=='pruning':check(parsed['states'][0]['pruned']==1 and parsed['states'][0]['choice']==0,'forced-pruning')
    return dict(reference_rows=len(rows),policies=len(policies),exact=exact,
        containment_checks=ref['containment_checks'],max_recorded_residual=ref['max_newton_residual'])

def input_identity(case, directory):
    rows=[['HEPTA_PROGRESS_TAIL_NDU_V1'],['BIND']+case['bindings'],
          ['PROFILE']+[struct.pack('>d',float(x)).hex() for x in case['profile']],
          ['GRAPH',case['layers'],len(case['nodes']),case['counts']['edges'],case['initial'],10**10]]
    for n in case['nodes']:
        rows.append(['NODE',n['id'],n['layer'],len(n['actions'])])
        if n['layer']==case['layers']-1:rows.append(['TERMINAL',n['id'],n['terminal']])
        else:
            rows.append(['TAIL',n['id'],n['terminal'],n['wait_fee']])
            for j,a in enumerate(n['actions']):rows.append(['ACTION',n['id'],j,a['fee'],a['next']])
    expected=('\n'.join('\t'.join(map(str,r)) for r in rows)+'\n').encode()
    check(expected==(directory/'input.tsv').read_bytes(),'case-to-actual-input')
    check([n['id'] for n in case['nodes']]==list(range(len(case['nodes']))),'node-id-order')
    reachable={case['initial']}
    for n in case['nodes']:
        if n['id'] in reachable:reachable.update(a['next'] for a in n['actions'])
        for a in n['actions']:check(case['nodes'][a['next']]['layer']==n['layer']+1,'next-layer-edge')
    check(not any(n['padding'] and n['id'] in reachable for n in case['nodes']),'unreachable-padding')
    counts=case['counts']
    check(counts['states']==len(case['nodes']) and counts['reachable_states']==len(reachable),'real-state-counts')
    check(counts['layer_states']==[sum(n['layer']==k for n in case['nodes']) for k in range(case['layers'])],'layer-widths')

def cost_interval(case, parsed, baseline):
    lo,hi=map(rf,parsed['policy']);blo,bhi=map(rf,baseline)
    rho,lam=map(rf,case['profile'][1:3]);slow,fast=1/(1+rho),1/(1+rho-lam)
    dlow,dhigh=lo-bhi-Fraction(parsed['work'],10**10),hi-blo-Fraction(parsed['work'],10**10)
    lower=dlow*(fast if dlow<0 else slow);upper=dhigh*(slow if dhigh<0 else fast)
    check(-4<=lo-Fraction(10**7+parsed['work'],10**10)<=0 and lower<=upper,'setup-negative-domain')
    return [str(dlow),str(dhigh)],[str(lower),str(upper)],'positive' if lower>0 else 'negative' if upper<0 else 'unresolved'

def selected_path(case, parsed):
    i=case['initial'];path=[]
    while case['nodes'][i]['layer']<case['layers']-1:
        n=case['nodes'][i];ch=parsed['states'][i]['choice']
        if ch=='TAIL':
            path.extend([['wait',i]]*(case['layers']-1-n['layer']));break
        edge=n['actions'][ch];path.append(['service',i,ch,edge['next']]);i=edge['next']
    check(len(path)==case['layers']-1,'full-selected-path')
    return path

def costs(case, parsed, record, inputs):
    baseline_root=BASE/'execution/four_modal_baseline_setup_actual_rog_v1/public_review'
    if case['kind']=='actual_a':
        common=load(baseline_root/'results/COMMON_PROBLEM.json')
        oldq=load(baseline_root/'results/QUALIFICATION.json')
        audit=load(baseline_root/'results/value_audit/VALUE_COMPARISON.json')
        fields=common['explicit_fields']
        check(oldq['values']==audit and oldq['original_A_rerun'] is False and oldq['native_deployment_calls']==0,'prior-A-not-rerun')
        check(common['original_graph_bindings']==case['bindings'] and fields['profile_f64_words']==[struct.pack('>d',float(x)).hex() for x in case['profile']],'common-objective-profile')
        check([fields[k] for k in ('setup_base_ticks','native_work_price_ticks','ticks_per_cu','horizon','deterministic_quotient_variance')]==[10**7,1,10**10,36,0],'common-cost-contract')
        original=BASE/'execution/four_modal_ndu_joint_actual_rog_v1/public_review/results/native_normal'
        check((Q/case['name']/'input.tsv').read_bytes()==(original/'input.tsv').read_bytes(),'old-A-identical-input')
        rows=[x.split('\t') for x in (original/'stdout.tsv').read_text().splitlines()]
        old_states=[]
        for r in rows:
            if r[0]=='STATE':old_states.append(dict(choice=r[3] if r[3] in ('TAIL','-') else int(r[3]),optimal=list(map(float,r[4:6]))))
        check(len(old_states)==len(parsed['states']),'old-A-all-state-count')
        for old,new in zip(old_states,parsed['states']):check(max(old['optimal'][0],new['optimal'][0])<=min(old['optimal'][1],new['optimal'][1]),'old-new-value-overlap')
        check(selected_path(case,parsed)==selected_path(case,dict(states=old_states)),'old-A-selected-path')
        result=record['full_setup_comparison']; check(result==load(Q/'FULL_SETUP_COMPARISON.json'),'full-cost-record')
        check(result['new_declared_native_work']==parsed['work'] and result['new_cold_operations']==parsed['table']['cold_operations'],'new-cost-actual-counter')
        prior={r['policy']:r for r in audit['intervals'] if r['policy']!='ndu'}
        summaries={r['policy']:r for r in oldq['baseline_summaries']}
        check(len(prior)==len(summaries)==len(result['full_setup_comparison'])==26 and set(prior)==set(summaries),'baseline-set')
        for row in result['full_setup_comparison']:
            name=row['policy'];inner,full,sign=cost_interval(case,parsed,prior[name]['generation'])
            check(row['exact_inner_difference']==inner and row['exact_full_setup_difference']==full and row['sign']==sign,'full-setup-exact-Fraction')
            check(summaries[name]['declared_native_work']==0 and summaries[name]['setup_fee_ticks']==10**7,'baseline-host-versus-native-cost')
        best=next(r for r in result['full_setup_comparison'] if r['policy']=='priority_speech_image_text_video')
        check(best==result['versus_best_observed'] and result['original_A_disadvantage']==audit['ndu_minus_best_baseline'],'old-negative-retained')
        REPORT['actual_A_declared_comparison']=dict(best=best,new_work=parsed['work'],cold_work=parsed['table']['cold_operations'],
            same_original_selected_path=True,scope='Frozen successful model, declared per-tick cost only; zero decoder re-executions.')
    elif case['prior_budget'] is not None:
        sealed=load(BASE/'holding_planning_threshold_review_v1/holding_planning_threshold_v2/SEALED_INPUTS.json')
        row=next(r for r in sealed['rows'] if r['budget']==case['prior_budget'])
        check(case['profile']==[1.,.02,.005,.1,4.,.02] and sealed['scale']==10**10,'holding-common-profile')
        inner,full,sign=cost_interval(case,parsed,row['baseline_generation']);result=record['full_setup_comparison']
        check(result['exact_full_setup_difference']==full and result['sign']==sign and result['new_work']==parsed['work'],'holding-exact-cost')
        REPORT.setdefault('holding_declared_comparisons',[]).append(dict(budget=case['prior_budget'],work=parsed['work'],sign=sign,difference=full))

def main():
    REPORT['current_stage']='identity'
    q=load(Q/'QUALIFICATION.json'); final=load(G/'FINAL_SCIENCE_RECEIPT.json')
    exact_file(Q/'QUALIFICATION.json',dict(bytes=115108,sha256='ff27e36796a1a129c9fad334fa0afa2b1d5225450024c9672f11e2c5e8c147dc'))
    exact_file(G/'FINAL_SCIENCE_RECEIPT.json',dict(bytes=2965,sha256='98ce6fe997b542278ed14038e3eda32f9b001c025079e86b2226fd644ccf4e5c'))
    exact_file(G/'ARTIFACT_MANIFEST.json',final['artifact_manifest'])
    manifest=load(G/'ARTIFACT_MANIFEST.json');check(len(manifest['files'])==496,'artifact-count')
    names=[]
    for item in manifest['files']:
        p=Path(item['path']);check(not p.is_absolute() and '..' not in p.parts,'manifest-path-scope')
        names.append(str(p));exact_file(G/p,item)
    check(len(set(names))==496,'artifact-path-uniqueness')
    receipt=load(G/'qualification.receipt.json')
    for prefix,count in [('sources',210),('prior_inputs',22)]:
        before=receipt[prefix+'_before'];after=receipt[prefix+'_after']
        check(len(before)==count and before==after,'before-after-identities')
        for path,expected in before.items():exact_file(path,expected)
    check(final['helper_exit_code']==0 and final['automatic_scientific_retries']==0 and final['passed'] and not final['errors'],'single-scientific-success')
    cleanup=final['cleanup']
    check(cleanup['echild'] and cleanup['subreaper']==1 and cleanup['performed_before_artifact_reads'] and not cleanup['live_descendants_after'] and cleanup['leader_exit_code']==0,'quiet-before-artifacts')
    limits=load(G/'SCIENTIFIC_RESOURCE_LIMITS.json')
    check(len(limits['cpu_affinity'])==1 and limits['address_space_limit_bytes']==[536870912]*2 and limits['memory_max']=='536870912' and limits['cpu_max']=='100000 100000' and limits['own_pid_in_group'],'original-real-resource-limits')
    seal=load(Q/'NATIVE_OUTPUT_SEAL.json')
    check(seal['independent_reference_imported'] is False and seal['old_numeric_output_parsed'] is False and seal['valid_cases']==48 and seal['malformed_cases']==24,'seal-before-reference')
    check(len(seal['raw_artifacts'])==288 and len(seal['sources'])==26 and len(seal['prior_inputs'])==19,'seal-counts')
    for path,expected in seal['raw_artifacts'].items():exact_file(Q/path,expected)
    executions=jsonl(Q/'EXECUTIONS.partial.jsonl'); cases=load(Q/'CASE_DECLARATIONS.json')
    check(len(executions)==72 and len({x['name'] for x in executions})==72 and len(cases)==48,'one-native-per-case')
    check(sum(x['valid'] for x in executions)==48 and len(q['records'])==48 and len(q['rejections'])==24,'all-case-accounting')
    hashes=[]
    for x in executions:
        r=x['receipt'];directory=Q/x['name']; hashes.append(ident(directory/'input.tsv')['sha256'])
        check(r==load(directory/'RECEIPT.json'),'receipt-raw-association')
        check(r['launch_attempts']==1 and r['process_started'] and not r['timed_out'] and r['failure'] is None and r['native_process_group_inherited'],'single-native-no-timeout')
        for name in ('input.tsv','stdout.tsv','stderr.log'):exact_file(directory/name,r[name])
        check(r['returncode']==0 if x['valid'] else r['returncode'] not in (0,None),'native-exit-contract')
    check(len(set(hashes))==72,'distinct-native-inputs')
    check(jsonl(Q/'COMPARISONS.partial.jsonl')==q['records'] and jsonl(Q/'REJECTIONS.partial.jsonl')==q['rejections'],'partial-full-records')
    seen_exact=seen_decimal=0

    with localcontext() as dc:
        dc.prec=100
        for case,record in zip(cases,q['records']):
            REPORT['current_stage']=case['name'];directory=Q/case['name']
            check(case['name']==record['name'],'qualification-case-order')
            input_identity(case,directory)
            parsed=native(case,directory)
            ref=reference_records(case,parsed,directory)
            for key,actual in [('root_optimal',parsed['optimal']),('root_policy',parsed['policy']),
                ('root_gap',parsed['gap']),('work',parsed['work']),('table',parsed['table']),
                ('numeric_stats',parsed['stats']),('precision',True),('passed',True),
                ('exact',ref['exact']),('scalar_reference_calls',ref['reference_rows']),
                ('containment_checks',ref['containment_checks']),('max_newton_residual',ref['max_recorded_residual'])]:
                check(record[key]==actual,'qualification-original-record')
            check(record['enumerated_policies']==(ref['policies'] if case['full_enumeration'] else None),'qualification-enumeration-field')
            if ref['exact']:seen_exact+=ref['policies']
            else:seen_decimal+=ref['policies']
            costs(case,parsed,record,receipt['prior_inputs_before'])
            REPORT['cases'].append(dict(name=case['name'],passed=True,work=parsed['work'],
                root_gap=parsed['gap'],cold_work=parsed['table']['cold_operations'],**ref))
    for r in q['rejections']:
        REPORT['current_stage']=r['name'];directory=Q/r['name'];stderr=(directory/'stderr.log').read_text()
        match=re.search(r'completed_operations: ([0-9]+)',stderr)
        check(not (directory/'stdout.tsv').read_bytes() and match is not None and r['passed'],'rejection-no-partial-plan')
        check(int(match.group(1))==r['attempted_ticks_including_final_rejected_tick'],'rejection-increment-before-checkpoint')
    check(seen_exact==85 and seen_decimal==106 and q['exact_policies']==85 and q['decimal_policies']==106,'all-191-enumerated-policies')
    for key,expected in [('valid_cases',48),('malformed_cases',24),('native_launches_attempted',72),
        ('model_runs',0),('training_steps',0),('old_native_reruns',0),('execution_complete',True),
        ('passed',True),('source_and_binary_unchanged',True),('prior_inputs_unchanged',True),
        ('sealed_raw_unchanged',True),('positive_profit_is_not_acceptance_gate',True)]:
        check(q[key]==expected,'overall-frozen-gate')
    check(abs(sum(x['receipt']['wall_seconds'] for x in executions)-q['native_wall_seconds'])<1e-12,'native-wall-sum')
    REPORT.update(passed=True,current_stage='complete',original_qualification=ident(Q/'QUALIFICATION.json'),
        original_final=ident(G/'FINAL_SCIENCE_RECEIPT.json'),original_resources=limits,
        artifact_count=496,source_count=210,prior_input_count=22,valid_cases=48,malformed_cases=24,
        exact_enumerated_policies=85,decimal_enumerated_policies=106,
        recorded_reference_rows=sum(x['reference_rows'] for x in REPORT['cases']),
        distinct_recorded_equation_evaluations=len(ROOT_EQUATIONS),
        actual_scientific_wall_seconds=q['wall_seconds'],actual_native_wall_seconds=q['native_wall_seconds'],
        host_phases=q['host_phases'],original_cleanup=cleanup)
    check([x['sign'] for x in REPORT['holding_declared_comparisons']]==['negative','negative','positive'],'holding-negative-results-retained')
    for item in manifest['files']:exact_file(G/item['path'],item)

if __name__=='__main__':
    import resource,signal
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
    signal.signal(signal.SIGALRM,lambda s,f: (_ for _ in ()).throw(TimeoutError('read-only audit 150s')))
    signal.alarm(150)
    started=time.monotonic()
    try:main()
    except BaseException as error:REPORT.update(passed=False,error_type=type(error).__name__,error=str(error),traceback=traceback.format_exc())
    finally:
        signal.alarm(0)
        REPORT.update(counters=dict(COUNTS),total_checks=sum(COUNTS.values()),audit_wall_seconds=time.monotonic()-started,
            audit_resources=dict(affinity=sorted(os.sched_getaffinity(0)),address_space=list(resource.getrlimit(resource.RLIMIT_AS))),
            auditor=ident(__file__))
        raw=(json.dumps(REPORT,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
        with (OUT/'REVIEW.json').open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
        print(json.dumps(dict(passed=REPORT['passed'],current_stage=REPORT['current_stage'],
            checks=REPORT['total_checks'],error=REPORT.get('error'),review=ident(OUT/'REVIEW.json'))))
    raise SystemExit(0 if REPORT['passed'] else 1)
