"""Read-only exact aggregate audit of three frozen TRAIN native result packets."""
from pathlib import Path
from fractions import Fraction as F
import hashlib,json,math,resource,struct,sys,time,traceback
HERE=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def enc(v):return (json.dumps(v,sort_keys=True,indent=2)+'\n').encode()
def ieee(x):
    word=int.from_bytes(struct.pack('<d',x),'little');sign=-1 if word>>63 else 1
    e=(word>>52)&2047;m=word&((1<<52)-1)
    assert e!=2047
    n=sign*(m if e==0 else m+(1<<52));shift=-1074 if e==0 else e-1075
    return F(n<<shift) if shift>=0 else F(n,1<<(-shift))
def scalar(x):
    e=x['binary_exponent'];n=int(x['numerator_hex'],16);d=x['denominator_u64']
    assert type(e)is int and type(d)is int and d>0
    return F(n<<e,d) if e>=0 else F(n,d<<(-e))
def band(x):return [scalar(x[k]) for k in ('lo','hi')]
def main():
    resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,)*2);resource.setrlimit(resource.RLIMIT_CPU,(15,20))
    started=time.monotonic();pr=(HERE/'PLAN.json').read_bytes();p=json.loads(pr)
    assert sys.argv[1:]==[sha(pr)] and sha(Path(__file__).read_bytes())==p['source_sha256']
    report={'schema':'hepta.terminal-three-compact-independent.v1','status':'RUNNING','plan_sha256':sha(pr),
        'source_sha256':p['source_sha256'],'model_forward_calls':0,'new_policy_DP_calls':0,'optimizer_calls':0,
        'source_graphs_reloaded':False,'margins_recomputed_from_parameters':False,'methods':[]}
    count=0;raws={};reference_worlds={}
    def ck(ok,label):
        nonlocal count
        count+=1
        if not ok:raise ValueError(label)
    def counts(d):
        ck(d['nonnegative']==d['strict_positive']+d['exact_zero']+d['nonnegative_boundary'],'sign decomposition')
        ck(d['total']==d['nonnegative']+d['strict_negative']+d['unresolved'],'sign coverage')
        ck(d['all_nonnegative']==(d['strict_negative']==d['unresolved']==0),'sign flag')
    try:
        for item in p['inputs']:
            raw=Path(item['path']).read_bytes();raws[item['path']]=raw
            ck(len(raw)==item['bytes'] and sha(raw)==item['sha256'],'input identity')
            d=json.loads(raw);ws=d['worlds'];method=item['method']
            ck(d['status']=='COMPARISON_COMPLETED' and d['inputs_unchanged'],'completed immutable input')
            ck(d['original_sha256']==p['original_sha256'] and d['environment_reference_sha256']==p['reference_sha256'],'fixed baseline/reference')
            ck(d['candidate_sha256']==item['candidate_sha256'],'fixed candidate')
            ck([w['ordinal'] for w in ws]==list(range(64)),'full ordered 64')
            ck(d['linear_model_calls']==d['ndu_model_calls']==32 and d['native_model_calls']==64,'full call counts')
            ck(len(d['calls'])==64,'64 retained call receipts')
            for kind in ('linear','ndu'):
                calls=[c for c in d['calls'] if c['kind']==kind]
                ck([c['ordinals'] for c in calls]==[[i,i+1] for i in range(0,64,2)],'call pair coverage')
                for c in calls:
                    ck(c['first_error'] is None and c['cleanup']['reaped'] is True and c['cleanup']['returncode']==0,'actual successful reap')
            linear=[];native=[];ndu=[];states=knots=queries=changes=0
            sums={k:0 for k in ('native_negative_states','native_unresolved_states','independent_negative_states','independent_unresolved_states',
                'ndu_negative_knots','ndu_unresolved_knots','ndu_zero_cost_negative_states','ndu_zero_cost_unresolved_states')}
            positive=zero=negative=unresolved=0
            for w in ws:
                q=w['native_quality'];nq=w['ndu_native_quality'];iq=w['ndu_independent']
                ck(q['profile']==p['linear_profile'] and nq['profile']==p['ndu_profile'],'actual profiles')
                ck(q['environment_reference_sha256']==nq['environment_reference_sha256']==p['reference_sha256'],'world reference')
                ck(q['public_sha256']==nq['public_sha256']==w['public_sha256'],'world public identity')
                ck(q['states_checked']==q['states_enumerated']==nq['native_states']==iq['native_states']==w['states'],'state coverage')
                ck(q['changed_actions']==w['actual_changed_actions'],'change count')
                identity=(w['public_sha256'],q['environment_graph_sha256'],nq['fee_conversion_sha256'],band(nq['root_baseline_value']))
                if method=='T61':reference_worlds[w['ordinal']]=identity
                else:ck(identity==reference_worlds[w['ordinal']],'same world/law/fee/baseline across methods')
                l=list(map(F,w['independent_root_gain']));n=[ieee(q['root_gross_gain'][k]) for k in ('lo','hi')]
                z=list(map(F,iq['root_gain_exact']));nz=band(nq['root_cost_only_ndu_gain'])
                ck(l[0]<=l[1] and n[0]<=l[0] and l[1]<=n[1],'linear interval containment')
                ck(z[0]<=z[1] and z==nz,'native and independent NDU exact interval')
                for key in ('canonical_comparison_knots_sha256','canonical_comparison_values_sha256','canonical_query_domain_sha256',
                            'canonical_query_values_sha256','canonical_suffix_terms_sha256','comparison_knots','evaluation_queries',
                            'all_comparison_knots','zero_cost_states','baseline_terminal_type_fee_terms','candidate_terminal_type_fee_terms'):
                    ck(nq[key]==iq[key],'NDU full compact evidence agreement '+key)
                counts(iq['all_comparison_knots']);counts(iq['zero_cost_states']);counts(nq['evaluation_query_diagnostics'])
                ck(iq['all_comparison_knots']['total']==iq['comparison_knots'],'knot count')
                ck(iq['zero_cost_states']['total']==w['states'],'C0 count')
                ck(nq['evaluation_query_diagnostics']['total']==iq['evaluation_queries'],'query count')
                ck(nq['accepted']==iq['all_comparison_knots']['all_nonnegative'],'NDU acceptance scope')
                signs=w['independent_state_signs']
                ck(sum(signs.values())==w['states'],'linear independent partition')
                ck(q['accepted']==(q['certified_negative_states']==q['unresolved_states']==0),'linear acceptance')
                ck(q['certified_negative_states']<=signs['negative'],'linear negative count containment')
                linear.append(l);native.append(n);ndu.append(z)
                states+=w['states'];knots+=iq['comparison_knots'];queries+=iq['evaluation_queries'];changes+=w['actual_changed_actions']
                sums['native_negative_states']+=q['certified_negative_states'];sums['native_unresolved_states']+=q['unresolved_states']
                sums['independent_negative_states']+=signs['negative'];sums['independent_unresolved_states']+=signs['unresolved']
                sums['ndu_negative_knots']+=iq['all_comparison_knots']['strict_negative'];sums['ndu_unresolved_knots']+=iq['all_comparison_knots']['unresolved']
                sums['ndu_zero_cost_negative_states']+=iq['zero_cost_states']['strict_negative'];sums['ndu_zero_cost_unresolved_states']+=iq['zero_cost_states']['unresolved']
                if z[0]>0:positive+=1
                elif z[0]==z[1]==0:zero+=1
                elif z[1]<0:negative+=1
                else:unresolved+=1
            means={name:[sum((v[j] for v in values),F(0))/64 for j in (0,1)] for name,values in [('independent',linear),('native',native),('ndu',ndu)]}
            for name,value in means.items():
                ck(value==list(map(F,d[name+'_mean_gain'])),'exact '+name+' mean')
                ck([float(x) for x in value]==d[name+'_mean_display'],'display '+name+' mean')
            for key,value in sums.items():ck(value==d[key],'aggregate '+key)
            ck(states==29215 and knots==d['ndu_comparison_knots'] and queries==d['ndu_evaluation_queries'],'complete graph aggregates')
            ck(d['native_all_state_accepted']==all(w['native_quality']['accepted'] for w in ws),'all-state flag')
            ck(d['native_mean_strict_positive']==(means['native'][0]>0),'mean flag')
            ck(d['selected_root_gain']==[str(x) for x in linear[d['selected_root']['ordinal']]],'selected linear root')
            ck(d['selected_root_ndu_gain']==[str(x) for x in ndu[d['selected_root']['ordinal']]],'selected NDU root')
            ck(d['all_nonnegative_real_costs_certified']==all(w['ndu_native_quality']['accepted'] for w in ws),'all-cost flag')
            for key in ('fresh64_accessed','blind256_accessed','production_adoption','full_runtime_owner_qualified'):
                ck(d[key] is False,'scope '+key)
            report['methods'].append({'method':method,'candidate_sha256':d['candidate_sha256'],'worlds':64,'native_states':states,
                'comparison_knots':knots,'evaluation_queries':queries,'changed_actions':changes,'counts':sums,
                'mean_exact':{k:list(map(str,v)) for k,v in means.items()},'mean_display':{k:list(map(float,v)) for k,v in means.items()},
                'ndu_root_signs':dict(strict_positive=positive,exact_zero=zero,strict_negative=negative,unresolved=unresolved),
                'joint_qualified_as_reported':d['joint_all_cost_TRAIN_reference_qualified'],
                'margin_violations_not_recomputed':d.get('serialized_margin_violations',d['native_margin_failures'])})
        report['status']='PASS'
    except BaseException as e:report.update(status='FAIL',error_type=type(e).__name__,error=str(e),traceback=traceback.format_exc())
    finally:
        same=all(Path(path).read_bytes()==raw for path,raw in raws.items()) and (HERE/'PLAN.json').read_bytes()==pr and sha(Path(__file__).read_bytes())==p['source_sha256']
        report.update(inputs_unchanged=same,check_count=count,wall_seconds=time.monotonic()-started)
        if not same:report['status']='FAIL_INPUT_CHANGED'
        raw=enc(report)
        with (HERE/'RESULT.json').open('xb') as f:f.write(raw)
        print(json.dumps({'status':report['status'],'checks':count,'wall_seconds':report['wall_seconds'],'result_sha256':sha(raw),'error':report.get('error')}))
    return 0 if report['status']=='PASS' else 1
if __name__=='__main__':raise SystemExit(main())
