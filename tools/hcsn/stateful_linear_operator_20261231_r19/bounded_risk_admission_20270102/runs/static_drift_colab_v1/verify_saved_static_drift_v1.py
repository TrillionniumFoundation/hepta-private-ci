"""Independently audit saved static-drift records without scientific imports.

No density, quadrature, gradient, posterior candidate, or optimizer is executed.
Serialized density values and the previously qualified gradient intervals remain
explicit numerical trust boundaries. Algebra, input identity, causal records,
mixture arithmetic, original gate outcomes, and resource receipts are checked.
"""
import argparse
from copy import deepcopy
from fractions import Fraction as F
import hashlib
import io
import json
from pathlib import Path
import posixpath
import traceback
import zipfile

FREEZE='6d768eb6559a035e61aaf26d227ebbcc479f8d86e65c9a51347d3b879b30acda'
WRAPPER='52a72325a317251bbaad56f6ba87232f87cac47152b3892f9eaf6bce7d4ea57b'
SOURCE_ZIP='abb18601bc9f6a8dc4fa86f68e056be75ed08f7a480f58695a0bdfd0ecc11483'
CHECKS=[]

def check(ok,label):
    CHECKS.append(dict(id=label,passed=bool(ok)))
    if not ok:raise AssertionError(label)

def sha(raw):return hashlib.sha256(raw).hexdigest()

def js(raw):
    def reject(value):raise ValueError('nonfinite JSON: '+value)
    return json.loads(raw,parse_constant=reject)

def archive(raw,flat):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=z.namelist()
        check(len(names)==len(set(names)),'zip_unique_names')
        check(all(not n.startswith('/') and posixpath.normpath(n)==n and '..' not in n.split('/')
                  and (not flat or '/' not in n) for n in names),'zip_safe_names')
        check(z.testzip() is None,'zip_full_crc')
        return {n:z.read(n) for n in names}

def states(model):
    return [dict(phase=s['phase'],distance_exact=str(F(s['distance'])) if s['phase']=='active' else '0',
                 age_exact='0' if s['phase']=='active' else str(F(s['age'])),future_count=0)
            for s in model['initial_states']]

def contract(model):
    out={k+'_exact':list(map(lambda x:str(F(x)),model[k])) for k in ('diffusion','reset','refractory','caps')}
    out.update(beta_by_environment_exact=[[str(F(v)) for v in row] for row in model['beta_by_environment']],
               prior_one_exact=str(F(model['prior_one'])),absolute_start_exact=str(F(model['absolute_start'])),
               absolute_deadline_exact=str(F(model['absolute_deadline'])),initial_states=states(model))
    return out

def score(model,ss,aa):
    return sum((-(F(b1)-F(b0))*s/(2*F(d))-(F(b1)**2-F(b0)**2)*a/(4*F(d))
                for b0,b1,d,s,a in zip(model['beta_by_environment'][0],model['beta_by_environment'][1],
                                       model['diffusion'],ss,aa)),F(0))

def posterior_identity(post,model,ss,aa,label):
    lo,hi=map(F,post['posterior_one'])
    check(post['precision']==100 and F(post['prior_one_exact'])==F(model['prior_one'])
          and F(post['log_likelihood_ratio_exact'])==score(model,ss,aa),label+':original_prior_and_exact_score')
    check(0<=lo<=hi<=1,label+':posterior_interval_order')
    return lo,hi

def snapshot(state,model,ss,aa,wanted_states,now,windows,label):
    check(state['model_contract']==contract(model),label+':complete_original_model')
    check(state['states']==wanted_states and list(map(F,state['displacement_exact']))==ss
          and list(map(F,state['active_time_exact']))==aa,label+':exact_sufficient_state')
    check(F(state['observed_through_exact'])==now and state['windows']==windows
          and state['completed'] is (now==F(model['absolute_deadline'])),label+':fixed_clock_and_window_count')
    check(state['physical_observations_proved'] is False and state['owner_executions']==0,label+':unproved_physical_source')
    return posterior_identity(state['posterior'],model,ss,aa,label+':posterior')

def reference_audit(ref,model,windows,label):
    dps=ref['dps']; tolerance=F(1,10**(dps-12)); prior=F(model['prior_one'])
    check(dps in (200,240) and ref['candidate_score_calls']==ref['candidate_imports']==0
          and ref['rigorous_reference_interval'] is False
          and ref['source']=='killed_image_difference_and_first_hit_density',label+':reference_scope')
    expected=[]
    for w,window in enumerate(windows):
        for cell,records in enumerate(window['records_by_cell']):
            for k,record in enumerate(records):expected.append((w,cell,k,record['kind']))
    rows=ref['density_records']
    check([(r['window'],r['cell'],r['record'],r['kind']) for r in rows]==expected,label+':full_density_record_identity')
    products=[F(1),F(1)]
    for index,row in enumerate(rows):
        pair=list(map(F,row['density_by_environment']))
        check(len(pair)==2 and all(v>0 for v in pair),label+':positive_record_density:'+str(index))
        if row['kind']=='wait':check(pair==[1,1],label+':wait_unit_density:'+str(index))
        for theta in (0,1):products[theta]*=pair[theta]
    likelihood=list(map(F,ref['likelihood_by_environment']))
    for theta in (0,1):
        check(likelihood[theta]>0 and abs(likelihood[theta]-products[theta])
              <=tolerance*max(likelihood[theta],products[theta]),label+':density_product_rounding:'+str(theta))
    weighted=[(1-prior)*likelihood[0],prior*likelihood[1]]
    saved=list(map(F,ref['unnormalized_posterior']))
    for theta in (0,1):
        check(abs(weighted[theta]-saved[theta])<=tolerance*max(abs(weighted[theta]),abs(saved[theta])),
              label+':prior_weighted_likelihood:'+str(theta))
    exact_ratio=weighted[1]/sum(weighted); point=F(ref['posterior_one'])
    check(0<=point<=1 and abs(point-exact_ratio)<=tolerance,label+':serialized_Bayes_arithmetic')
    return point

def coefficient_audit(rows,state,model,reference_point,label):
    now=F(state['observed_through_exact']);end=F(model['absolute_deadline']);n=len(model['diffusion'])
    if now==end:
        check(rows==[],label+':no_coefficients_at_deadline');return 0
    check(len(rows)==2,label+':both_frozen_weight_vectors')
    for index,row in enumerate(rows):
        tag=label+':'+str(index);weights=[1]*n if index==0 else [0]+[1]*(n-1)
        check(row['posterior']==state['posterior'] and row['resource_weights']==weights
              and F(row['absolute_start_exact'])==now and F(row['absolute_end_exact'])==end
              and F(row['absolute_deadline_exact'])==end,tag+':fixed_time_and_posterior_identity')
        check(row['bound_semantics']=='conditional_expected_drift_prepayment' and row['pathwise_drift_bound'] is False
              and row['debited'] is False and row['physical_observations_proved'] is False
              and row['owner_executions']==0,tag+':conditional_read_only_scope')
        plo,phi=map(F,row['posterior']['posterior_one']);check(plo<=reference_point<=phi,tag+':reference_inside_posterior')
        check(len(row['environment_coefficients'])==len(row['coefficient_upper_exact'])==n,tag+':coefficient_shape')
        for i,pair in enumerate(row['environment_coefficients']):
            check(len(pair)==2,tag+':environment_pair:'+str(i));uppers=[]
            for theta,primitive in enumerate(pair):
                lo,hi=map(F,primitive['interval']);b=F(model['beta_by_environment'][theta][i]);d=F(model['diffusion'][i])
                reset=F(model['reset'][i]);cap=F(model['caps'][i]);drift=b-cap
                check(0<=lo<=hi and F(primitive['high_exact'])==1/reset+max(F(0),drift)/(6*d)
                      and F(primitive['first_constant_exact'])==max(F(0),-drift)/d,
                      tag+':primitive_algebra_metadata:'+str(i)+':'+str(theta))
                if weights[i]==0:check(lo==hi==0 and primitive['regime']=='zero',tag+':zero_resource_primitive:'+str(theta))
                uppers.append(hi)
            mixed=max((1-p)*uppers[0]+p*uppers[1] for p in (plo,phi))
            check(F(row['coefficient_upper_exact'][i])==mixed
                  and mixed>=(1-reference_point)*uppers[0]+reference_point*uppers[1],tag+':exact_conditional_mixing:'+str(i))
    return len(rows)

def cases_audit(files,protocol):
    total_windows=0;total_coefficients=0;total_densities=0;max_width=F(0);max_difference=F(0);case_outputs={}
    for case in protocol['cases']:
        name=case['name'];model=case['model'];data=js(files['CASE_'+name+'_OBSERVATIONS.json']);case_outputs[name]=data
        check(data['name']==name and data['input_case']==case,name+':exact_frozen_input')
        n=len(model['diffusion']);ss=[F(0)]*n;aa=[F(0)]*n;phase=states(model);now=F(model['absolute_start'])
        initial=data['initial'];lo,hi=snapshot(initial,model,ss,aa,phase,now,0,name+':initial')
        check(lo<=F(model['prior_one'])<=hi,name+':root_prior_contained')
        total_coefficients+=coefficient_audit(data['root_coefficients'],initial,model,F(model['prior_one']),name+':root_coefficients')
        check(len(data['windows'])==len(case['windows']),name+':complete_window_set');previous=initial
        for j,(window,frame) in enumerate(zip(case['windows'],data['windows'])):
            tag=name+':window:'+str(j);check(frame['index']==j and frame['before']==previous,tag+':complete_causal_before')
            end=F(window['absolute_end']);actions=list(map(F,window['actions']));normalized=[]
            check(now<end<=F(model['absolute_deadline']) and len(actions)==n,tag+':common_fixed_interval')
            for i,records in enumerate(window['records_by_cell']):
                check(-F(model['caps'][i])<=actions[i]<=F(model['caps'][i]),tag+':known_action_box:'+str(i))
                elapsed=F(0);normalized_cell=[]
                for k,record in enumerate(records):
                    kind=record['kind'];dt=F(record['duration']);check(dt>0,tag+':positive_duration:'+str(i)+':'+str(k));elapsed+=dt
                    st=phase[i];item=dict(kind=kind,duration_exact=str(dt))
                    if kind=='wait':
                        check(st['phase']=='refractory',tag+':wait_phase:'+str(i)+':'+str(k))
                        age=F(st['age_exact'])+dt;refractory=F(model['refractory'][i]);check(age<=refractory,tag+':known_release_bound:'+str(i)+':'+str(k))
                        if age==refractory:st.update(phase='active',distance_exact=str(F(model['reset'][i])),age_exact='0')
                        else:st['age_exact']=str(age)
                    else:
                        check(kind in ('nohit','hit') and st['phase']=='active',tag+':active_phase:'+str(i)+':'+str(k))
                        before=F(st['distance_exact']);after=F(record['end_distance']) if kind=='nohit' else F(0)
                        check(before>0 and (kind=='hit' or after>0),tag+':positive_active_position:'+str(i)+':'+str(k))
                        ss[i]+=after-before-actions[i]*dt;aa[i]+=dt
                        item.update(start_distance_exact=str(before),end_distance_exact=str(after))
                        if kind=='hit':st.update(phase='refractory',distance_exact='0',age_exact='0',future_count=st['future_count']+1)
                        else:st['distance_exact']=str(after)
                    normalized_cell.append(item)
                check(elapsed==end-now,tag+':complete_cell_coverage:'+str(i));normalized.append(normalized_cell)
            accepted=frame['accepted'];after=frame['after']
            expected=dict(window=j,absolute_start_exact=str(now),absolute_end_exact=str(end),actions_exact=list(map(str,actions)),
                          records=normalized,displacement_exact=list(map(str,ss)),active_time_exact=list(map(str,aa)),
                          posterior=after['posterior'],physical_observations_proved=False,owner_executions=0)
            check(accepted==expected,tag+':complete_accepted_record_reconstruction')
            lo,hi=snapshot(after,model,ss,aa,phase,end,j+1,tag+':after')
            check(after['posterior']['numerical_status']=='enclosed' and hi-lo<=F(protocol['maximum_nominal_posterior_interval_width']),
                  tag+':original_nominal_width_gate')
            check(ss==list(map(F,window['expected_S'])) and aa==list(map(F,window['expected_A']))
                  and [s['phase'] for s in phase]==window['expected_phases']
                  and [s['future_count'] for s in phase]==window['expected_counts']
                  and [F(s['distance_exact']) for s in phase]==list(map(F,window['expected_distances']))
                  and [F(s['age_exact']) for s in phase]==list(map(F,window['expected_ages'])),tag+':explicit_fixture_statistics_and_states')
            refs=frame['references'];check([r['dps'] for r in refs]==[200,240],tag+':both_reference_precisions')
            points=[reference_audit(r,model,case['windows'][:j+1],tag+':reference:'+str(r['dps'])) for r in refs]
            for r in refs:check(r['reference_domain']==protocol['reference_domain'],tag+':reference_domain')
            check(all(lo<=p<=hi for p in points),tag+':both_reference_points_contained')
            delta=abs(points[1]-points[0]);check(delta<=F(protocol['reference_max_precision_difference'])
                  and F(frame['reference_precision_difference_exact'])==delta
                  and F(frame['candidate_interval_width_exact'])==hi-lo
                  and frame['reference_points_contained'] is True,tag+':original_difference_gate_and_saved_arithmetic')
            if 'posterior_structural_exact' in case:
                check(lo==hi==points[0]==points[1]==F(case['posterior_structural_exact']),tag+':exact_independent_structure')
            total_coefficients+=coefficient_audit(frame['planned_coefficients'],after,model,points[-1],tag+':coefficients')
            max_width=max(max_width,hi-lo);max_difference=max(max_difference,delta);total_densities+=len(refs)
            now=end;previous=after;total_windows+=1
        check(data['final']==previous,name+':final_complete_state')
    for case in protocol['cases']:
        if 'complement_of' not in case:continue
        left=case_outputs[case['name']]['windows'];right=case_outputs[case['complement_of']]['windows']
        for j,(a,b) in enumerate(zip(left,right)):
            check(abs(F(a['references'][-1]['posterior_one'])+F(b['references'][-1]['posterior_one'])-1)
                  <=F(protocol['reference_max_precision_difference']),case['name']+':label_complement:'+str(j))
            check(F(a['after']['posterior']['log_likelihood_ratio_exact'])==-F(b['after']['posterior']['log_likelihood_ratio_exact']),
                  case['name']+':exact_label_score_antisymmetry:'+str(j))
    check(total_windows==17 and total_coefficients==56 and total_densities==34,'all_nominal_saved_records_complete')
    return case_outputs,dict(nominal_cases=12,nominal_windows=17,nominal_coefficient_rows=56,
        saved_density_reference_calls=34,max_nominal_interval_width_exact=str(max_width),
        max_reference_precision_difference_exact=str(max_difference))

def remaining_audit(files,protocol,cases):
    stats=js(files['STATISTIC_BOUNDARIES.json']);check(len(stats)==len(protocol['statistic_boundary_cases'])==3,'three_statistic_boundaries')
    unresolved=0
    for row,case in zip(stats,protocol['statistic_boundary_cases']):
        result=row['result'];check(row['input']==case,'statistic_input:'+case['name'])
        posterior_identity(result,case,list(map(F,case['S'])),list(map(F,case['A'])),'statistic:'+case['name'])
        check(result['numerical_status']==case['expected_status']
              and list(map(F,result['posterior_one']))==list(map(F,case['expected_interval'])),case['name']+':original_unresolved_gate')
        if result['numerical_status']=='numeric_domain_unresolved':
            unresolved+=1;check(list(map(F,result['posterior_one']))==[0,1],case['name']+':unresolved_kept_wide')
    check(unresolved==2,'both_original_unresolved_cases_retained')
    masses=js(files['DENSITY_MASS.json']);check(len(masses)==len(protocol['density_mass_cases'])==6,'six_mass_cases')
    for row,case in zip(masses,protocol['density_mass_cases']):
        check(row['input']==case,case['name']+':mass_input');refs=row['references']
        check([r['dps'] for r in refs]==[200,240],case['name']+':mass_both_precisions')
        for ref in refs:
            tag=case['name']+':mass:'+str(ref['dps']);tol=F(1,10**(ref['dps']-12))
            survival,hit_mass,total,residual,flux,hit,flux_residual=[F(ref[k]) for k in
                ('survival_mass','hit_mass','total_mass','mass_residual','boundary_flux','hit_density','flux_residual')]
            check(survival>=0 and hit_mass>=0 and hit>0 and ref['rigorous_reference_interval'] is False,tag+':numerical_reference_scope')
            check(abs(survival+hit_mass-total)<=tol and abs(total-1-residual)<=tol
                  and abs(flux-hit-flux_residual)<=tol*max(abs(flux),abs(hit)),tag+':serialized_reference_arithmetic')
            check(abs(residual)<=F(protocol['reference_mass_residual_tolerance'])
                  and abs(flux_residual)/hit<=F(protocol['reference_flux_relative_residual_tolerance']),tag+':original_mass_flux_gates')
        for key in ('survival_mass','hit_mass'):
            difference=abs(F(refs[0][key])-F(refs[1][key]));check(difference==F(row[key+'_precision_difference_exact'])
                and difference<=F(protocol['reference_max_precision_difference']),case['name']+':mass_difference:'+key)
    guards=js(files['GUARDS.json']);check(len(guards)==len(protocol['guard_names'])==37
        and {g['id'] for g in guards}==set(protocol['guard_names']),'all_original_guard_identities')
    atomic=0
    for row in guards:
        check(row['status']=='rejected' and row['exception'] in ('ValueError','ArithmeticError','OverflowError'),row['id']+':ordinary_rejection')
        if row['before'] is not None:
            atomic+=1;check(row['after']==row['before'],row['id']+':full_state_atomicity')
    integrity=js(files['STATE_INTEGRITY.json']);canonical=cases[protocol['cases'][5]['name']]['windows'][0]['after']
    check(integrity['alias_after']==canonical,'alias_after_matches_unmodified_canonical_observation')
    zero=integrity['zero_horizon'];check(zero['completed'] is True and zero['windows']==0
        and zero['displacement_exact']==zero['active_time_exact']==['0']
        and list(map(F,zero['posterior']['posterior_one']))==[F(1,2),F(1,2)],'zero_horizon_exact_prior')
    cap=integrity['zero_cap'];check(cap['actions_exact']==['0'] and cap['displacement_exact']==['-3/20']
        and cap['active_time_exact']==['1/4'],'zero_cap_known_action_statistics')
    corr=protocol['correlation_algebra'];p=F(corr['prior_one']);pp=[[F(v) for v in x] for x in corr['cell_hit_probabilities_by_environment']]
    joint=(1-p)*pp[0][0]*pp[0][1]+p*pp[1][0]*pp[1][1]
    product=((1-p)*pp[0][0]+p*pp[1][0])*((1-p)*pp[0][1]+p*pp[1][1]);saved=js(files['CORRELATION_ALGEBRA.json'])
    check(joint==F(corr['expected_joint_both'])==F(saved['joint_exact'])==F(41,100)
        and product==F(corr['incorrect_product_of_marginals'])==F(saved['incorrect_independent_product_exact'])==F(1,4)
        and joint!=product and saved['algebra_only'] is True and saved['physical_simulations']==0,'shared_latent_mixture_before_product')
    return dict(numeric_unresolved_retained=unresolved,mass_cases=6,mass_reference_calls=12,
                guard_count=37,guard_state_atomicity_records=atomic)

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--artifact',required=True);parser.add_argument('--sha256',required=True)
    parser.add_argument('--output',required=True);args=parser.parse_args();out=Path(args.output);out.mkdir(parents=True,exist_ok=False)
    result=dict(schema='hcsn-static-drift-saved-record-audit-v1',scientific_replays=0,candidate_imports=0,
        numeric_primitive_calls=0,new_quadrature_calls=0,optimizer_calls=0,owner_executions=0,
        physical_observations_proved=False,complete_mixed_root_controller_tested=False,
        reference_rigorous_interval_claim=False,all_hcsn_blockers_closed=False,
        trust_boundary=['saved_200_and_240_digit_density_and_quadrature_values','previously_qualified_gradient_intervals'])
    try:
        data=Path(args.artifact).read_bytes();check(sha(data)==args.sha256,'original_full_artifact_sha256')
        files=archive(data,True);manifest=js(files['MANIFEST.json'])['files']
        check(set(manifest)==set(files)-{'MANIFEST.json'},'artifact_manifest_exact_coverage')
        for name,item in manifest.items():check(item==dict(bytes=len(files[name]),sha256=sha(files[name])),'artifact_member:'+name)
        check(sha(files['RUN_FROZEN_V1.py'])==WRAPPER and sha(files['SOURCE_INPUT.zip'])==SOURCE_ZIP,'exact_wrapper_and_input_zip')
        source=archive(files['SOURCE_INPUT.zip'],False);post=archive(files['SOURCE_AFTER.zip'],False)
        check(source==post and len(source)==18,'all_post_source_bytes_preserved_and_equal')
        freeze=source['partial_observation/STATIC_DRIFT_SOURCE_FREEZE.json'];check(sha(freeze)==FREEZE,'exact_seventeen_source_freeze')
        frozen=js(freeze)['sha256'];check(len(frozen)==17,'seventeen_original_sources')
        normalized={posixpath.normpath('partial_observation/'+name):h for name,h in frozen.items()}
        normalized['partial_observation/STATIC_DRIFT_SOURCE_FREEZE.json']=FREEZE
        check(set(source)==set(normalized),'frozen_layout_exact')
        for name,want in normalized.items():check(sha(source[name])==want,'source_identity:'+name)
        for name in ('SOURCE_BEFORE.json','SOURCE_AFTER.json'):check(js(files[name])==frozen,'scientific_source_map:'+name)
        for name in ('WRAPPER_SOURCE_BEFORE.json','WRAPPER_SOURCE_AFTER.json'):check(js(files[name])==normalized,'wrapper_source_map:'+name)
        limits=js(files['CHILD_LIMITS.json']);wrapper=js(files['WRAPPER_RECEIPT.json']);environment=js(files['REFERENCE_ENVIRONMENT.json'])
        for key,value in [('cpu_seconds',[480,480]),('address_space_bytes',[1073741824,1073741824]),('file_size_bytes',[67108864,67108864])]:
            check(limits['observed_'+key]==limits['observed_'+key+'_after']==value,'actual_limit_before_after:'+key)
        check(limits['before_qualifier_import'] is True and limits['limits_verified'] is True
            and limits['reference_dependency_verified'] is True and limits['post_qualifier_finally_reached'] is True,'limits_and_dependency_before_import')
        check(environment['distribution_version']==environment['imported_version']==environment['version_after']=='1.3.0'
            and environment['source_hashes_before']==environment['source_hashes_after']
            and environment['source_file_count']==len(environment['source_hashes_before'])>0
            and environment['package_installations']==environment['package_switches']==0,'same_existing_mpmath_source_before_after')
        check(wrapper['science_entries']==wrapper['science_process_submissions']==1 and wrapper['exit_code']==0
            and wrapper['limits_verified'] is True and wrapper['limits_after_verified'] is True
            and wrapper['reference_dependency_unchanged'] is True,'single_bounded_scientific_entry')
        check(wrapper['requested_child_wall_seconds']==510 and wrapper['requested_provider_wall_seconds']==540
            and wrapper['provider_artifact_aggregate_limit_bytes']==33554432 and len(data)<=33554432,'wall_and_aggregate_artifact_limits')
        summary=js(files['SUMMARY.json']);original_checks=js(files['CHECKS.json']);protocol=js(source['partial_observation/STATIC_DRIFT_PROTOCOL.json'])
        check(summary['status']=='qualified_finite_observation_panel'
            and summary['assertions']==summary['passed']==len(original_checks)
            and all(r['passed'] is True for r in original_checks),'original_scientific_assertions_all_pass')
        expected=dict(constructor_attempts=27,successful_constructions=17,observation_attempts=38,accepted_windows=19,
            coefficient_attempts=62,accepted_coefficients=57,statistic_attempts=6,density_record_reference_calls=34,
            density_mass_reference_calls=12,shared_gradient_reference_calls=156)
        check(summary['counts']==expected and summary['nominal_cases_retained']==12 and summary['nominal_windows_retained']==17
            and summary['expected_numeric_unresolved']==2 and summary['mpmath_version']=='1.3.0','original_fixed_call_counts_and_unresolved')
        check(summary['physical_observations_proved'] is False and summary['complete_mixed_root_controller_tested'] is False
            and summary['reference_rigorous_interval_claim'] is False and summary['optimizer_calls']==summary['owner_executions']==summary['simulated_paths']==0,
            'honest_scientific_scope')
        cases,more=cases_audit(files,protocol);result.update(more,**remaining_audit(files,protocol,cases))
        result.update(status='passed',saved_record_checks=len(CHECKS),artifact_bytes=len(data),artifact_sha256=sha(data),
            scientific_assertions=summary['assertions'],scientific_wall_seconds=summary['elapsed_seconds'],scientific_cpu_seconds=summary['cpu_seconds'],
            child_peak_rss_kib_linux=limits['peak_rss_kib_linux'],mpmath_source_files=environment['source_file_count'],
            source_freeze_sha256=FREEZE,verifier_sha256=sha(Path(__file__).read_bytes()))
        for name in ('SUMMARY.json','CHILD_LIMITS.json','WRAPPER_RECEIPT.json','REFERENCE_ENVIRONMENT.json','MANIFEST.json'):
            (out/name).write_bytes(files[name])
    except Exception:
        result.update(status='failed',failure=traceback.format_exc(),saved_record_checks=len(CHECKS));raise
    finally:
        (out/'READBACK_VERIFICATION.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
        (out/'READBACK_CHECKS.json').write_text(json.dumps(CHECKS,sort_keys=True,indent=2)+'\n')
        print(json.dumps(result,sort_keys=True))

if __name__=='__main__':main()
