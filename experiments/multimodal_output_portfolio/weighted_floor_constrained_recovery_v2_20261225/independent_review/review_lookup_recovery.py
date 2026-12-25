"""Independent retained-law audit; no physical generator execution."""
from decimal import Decimal,localcontext
import csv,gzip,hashlib,importlib.util,json,struct,sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
PACKAGE=ROOT/'code_audit/weighted_floor_constrained_recovery_v2_20261225'
MATH=PACKAGE/'math_solver'
RESULTS=PACKAGE/'results/recovery_v2'
GRID=MATH/'results/recovery_v2'
EXPECTED={
'exports/recovery_v2/MODEL_EXPORT.json':'564e903111656c6ab318e508f1063c74d7db427d67d269bc66f90ed767aeb076',
'math_solver/RECOVERY_SOURCE_MANIFEST.json':'4849cd3e276c5dca790ec636beaffe32718b0b49200f6566cede3ee7c3f521be',
'RUNTIME_SOURCE_MANIFEST.json':'c641608a286a3f621cd0bb6bdf6c73da16a19b3137b62b185b6d54c9dd8b0571',
'math_solver/results/recovery_v2/MATH_QUALIFICATION.json':'c3bd02e861f18a2c7299bc316f5d13f90695f052f64dcfb9accd4efe7ce9c7f7',
'math_solver/results/recovery_v2/ALL_ROOT_CANDIDATES.csv.gz':'52d4411a0a3c06773a84ede5ea2039127f661ed43d35519aba75dc16f82180c3',
'math_solver/results/recovery_v2/SELECTED_POLICY.json':'f155367d623c907d24de7d3aab97ada81df1aac5523626a31f826bd535bf5be5',
'results/recovery_v2/RUNTIME_QUALIFICATION.json':'a81022061e01377e46e27eef26e45bacaa3076810bed97cc1ced6304b0d7feed',
'results/recovery_v2/REPLAY_ARRAYS.npz':'751c3eccb07293050dae3168cfea68eb59c4fd04be715934a7c1569e885f6524'}
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path):return json.loads(path.read_bytes())
def check_manifest(path,groups):
    manifest=read(path);count=0
    for group in groups:
        for name,entry in manifest[group].items():
            expected=entry['sha256'] if isinstance(entry,dict) else entry
            assert sha(path.parent/name)==expected
            if isinstance(entry,dict) and 'bytes' in entry:assert (path.parent/name).stat().st_size==entry['bytes']
            count+=1
    return count
def check_results(path):
    for name,entry in read(path).items():
        assert sha(path.parent/name)==entry['sha256']
        assert (path.parent/name).stat().st_size==entry['bytes']
def visible_key(observed,generation,remaining,state):
    words=lambda x:np.asarray(x,dtype='<f8').tobytes(order='C')
    return hashlib.sha256(b'hepta.public-observation-key.v1'+words(observed)
        +struct.pack('<II',generation,remaining)+words(state)).hexdigest()

def main():
    for name,expected in EXPECTED.items():assert sha(PACKAGE/name)==expected
    counts={
      'runtime':check_manifest(PACKAGE/'RUNTIME_SOURCE_MANIFEST.json',('execution_files','reference_files','admitted_input_files')),
      'math':check_manifest(MATH/'RECOVERY_SOURCE_MANIFEST.json',('execution_files','reference_files')),
      'export':check_manifest(PACKAGE/'EXPORT_SOURCE_MANIFEST.json',('execution_files','reference_files'))}
    check_results(GRID/'MATH_RESULT_MANIFEST.json')
    check_results(RESULTS/'RUNTIME_RESULT_MANIFEST.json')
    report,grid=read(RESULTS/'RUNTIME_QUALIFICATION.json'),read(GRID/'MATH_QUALIFICATION.json')
    export=read(PACKAGE/'exports/recovery_v2/MODEL_EXPORT.json')
    assert report['passed'] and grid['passed'] and not grid['failures']
    assert report['source_before']==report['source_after']
    eligible,best,total=0,None,0
    with gzip.open(GRID/'ALL_ROOT_CANDIDATES.csv.gz','rt') as stream:
        for rank,row in enumerate(csv.DictReader(stream)):
            assert int(row['rank'])==rank
            assert row['eligible']==row['reference90_feasible']==row['reference120_feasible']
            assert row['guard_ambiguous']=='False'
            if row['eligible']=='True':
                eligible+=1
                criterion=(float(row['ndu_order_moment']),rank)
                if best is None or criterion<best:best=criterion
            total+=1
    assert total==118100 and eligible==66260 and best[1]==59049
    assert grid['complete_enumeration_winner']['candidate_id']=='selected:v:000:000'
    integrated=integrate_retained(report,export)
    bound_binding=bind_actor_bounds(export,grid)
    result={'passed':True,'reviewed_artifact_identities':EXPECTED,'manifest_entries_checked':counts,
      'complete_csv_rows_checked':total,'eligible_rows':eligible,'selected_rank':best[1],
      'all_csv_and_selected_policy_bytes_equal_original_receipts':True,
      'new_export_and_runtime_are_explicit_recovery_v2':True,
      'independent_actual_path_integration':integrated,'actual_actor_bound_binding':bound_binding,
      'physical_model_rerun':False,'new_media_or_contexts_read':False,
      'recursive_ndu_reestimated_from_terminal_returns':False,'outward_rounded_machine_intervals':False,
      'scope':'finite frozen two-context/two-model grid and actual replay; no global neural optimum'}
    out=Path(__file__).with_name('LOOKUP_RECOVERY_INDEPENDENT_REVIEW.json')
    with out.open('x') as stream:stream.write(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'passed':True,'path':str(out),'sha256':sha(out),'integration':integrated}))

def integrate_retained(report,export):
    answers={};state_count=0
    with np.load(RESULTS/'REPLAY_ARRAYS.npz',allow_pickle=False) as arrays,localcontext() as context:
        context.prec=120
        D=Decimal.from_float
        assert len(arrays.files)==325
        for name in ('anchor','selected'):
            model=next(x for x in export['models'] if x['name']==name)
            record=report['actual_model_executions'][name]
            paths=record['actual_paths'];assert len(paths)==42
            serial=[0,0];mass_sum=[Decimal(0),Decimal(0)]
            moment,work,gross=Decimal(0),Decimal(0),Decimal(0)
            max_mass_error=Decimal(0)
            for row in paths:
                index=row['context'];number=serial[index];serial[index]+=1
                ctx=model['contexts'][index];visits=row['actual_visits'];path=row['path']
                assert len(visits)==len(path)+1
                assert row['work_units']==4+18*len(path)
                assert row['remaining_units']==40-row['work_units']
                assert sum(e['units'] for e in row['ledger'])==row['work_units']
                assert all(e['status']=='completed' for e in row['ledger'])
                mass=Decimal(1)
                for depth,visit in enumerate(visits):
                    state=arrays[f'{name}_{index}_{number}_{depth}_state']
                    node=ctx['nodes'][visit['public_key']]
                    assert state.shape==(1,400) and np.isfinite(state).all()
                    assert np.array_equal(state[0],np.asarray(node['state'],dtype=np.float64))
                    assert visit['public_key']==visible_key(ctx['observed'],depth,39-18*depth,state)
                    assert visit['generation']==depth and visit['remaining_before_controller']==39-18*depth
                    state_count+=1
                    action=visit['action'];mass*=D(visit['probability'][action])
                    expected=(node['original_pi'] if name=='anchor' else
                        ([1.,0.,0.] if depth==2 else [14/16,1/16,1/16]))
                    assert visit['probability']==expected
                    if depth<len(path):
                        assert action==path[depth][0]
                        sign=visit['sampled_sign_for_audit_only'];assert sign==path[depth][1]
                        plus=visit['actual_probability_plus']
                        edge=node['refinements'][str(action)]
                        assert plus==edge['p_plus']
                        assert visits[depth+1]['public_key']==edge['plus' if sign==1 else 'minus']
                        mass*=D(plus) if sign==1 else 1-D(plus)
                    else:assert action==0
                assert abs(row['original_terminal_ce']-node['terminal_ce'])<=2e-13
                mass_sum[index]+=mass
                max_mass_error=max(max_mass_error,abs(mass-D(row['mass'])))
                moment+=mass*(-4*D(row['external_net_terminal_ce'])).exp()/2
                gross+=mass*(-4*D(row['original_terminal_ce'])).exp()/2
                work+=mass*row['work_units']/2
            assert serial==[21,21] and all(abs(m-1)<Decimal('2e-13') for m in mass_sum)
            values={'moment':moment,'external_net_ce':-moment.ln()/4,
                    'gross_terminal_ce':-gross.ln()/4,'mean_work':work}
            errors={k:abs(v-D(record['metrics'][k])) for k,v in values.items()}
            assert max(errors.values())<Decimal('2e-12') and max_mass_error<Decimal('2e-13')
            answers[name]={'decimal_precision':120,'actual_paths':len(paths),
                'context_masses':list(map(str,mass_sum)),
                'metrics':{k:str(v) for k,v in values.items()},
                'errors_from_reported_binary64':{k:str(v) for k,v in errors.items()},
                'maximum_mass_error':str(max_mass_error)}
    assert state_count==228
    assert len(report['rejections']['preflight_rejections'])==6
    assert [x['units'] for x in report['rejections']['paid_failures']]==[2,20,2]
    alias=report['visible_state_alias_probe']
    assert alias['unique_public_nodes']==3 and alias['private_history_conflict_rejected']
    assert alias['strict_tree_solver_rejected_alias_DAG']
    answers['complete_retained_state_vectors_checked']=state_count
    return answers

def bind_actor_bounds(export,grid):
    verifier=ROOT/'finite_actor_realization/verify_bounds.py'
    assert sha(verifier)=='e01f5ef9e5d6c380538862d2f0e04904b1106bfa7dbf4ce354a9587aef3e4d46'
    actual_root=ROOT/'code_audit/finite_actor_realization_20261225/results/first_v1'
    qualification=actual_root/'QUALIFICATION.json'
    arrays=actual_root/'RETAINED_ARRAYS.npz'
    assert sha(qualification)=='e8de345618808607341670a2c1047bb2bfaf0fdd3c5211fabcf5304ec8bd3f67'
    assert sha(arrays)=='4a2faef44931a673bc6f9b8dac7f634c1b27a34cae5c33e18f869465af6752f6'
    actual=read(qualification)
    with np.load(arrays,allow_pickle=False) as archive:
        bias=archive['finite_parameter_actor_b']
        assert np.array_equal(bias,np.array(actual['actual_f64_bias']))
        actual_bias=float(bias[0])
    spec=importlib.util.spec_from_file_location('restored_finite_actor_bounds',verifier)
    module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module
    spec.loader.exec_module(module)
    assert module.EXPORT_SHA256=='2b355f6dc153229af40a009b12bdac3a3558d0d55c8c82bdb179ebc0cffa28a9'
    assert module.GRID_QUALIFICATION_SHA256=='512c7fe307e05563ad518008081a43c4b3d9cbad94d48908389d916928a50ae4'
    bounds=module.calculate(export,grid,actual_bias)
    assert bounds['exact_rational_inequality_checks_passed']
    margins=bounds['frozen_numerical_literal_margins']
    assert margins['moment_gap_exceeds_real_sufficient_bound'] and margins['ndu_gain_exceeds_real_sufficient_bound']
    vertex=grid['complete_enumeration_winner']
    moment_difference=abs(actual['actual_path_metrics']['external_moment']-vertex['moment'])
    ndu_difference=abs(actual['finite_metrics']['root_recursive_utility']-vertex['ndu'])
    assert moment_difference<1/1145 and ndu_difference<.0123
    bounds['recovery_binding']={
      'new_physical_export_sha256':sha(PACKAGE/'exports/recovery_v2/MODEL_EXPORT.json'),
      'new_grid_qualification_sha256':sha(GRID/'MATH_QUALIFICATION.json'),
      'actual_neural_first_qualification_sha256':sha(qualification),
      'actual_parameter_archive_sha256':sha(arrays),'original_verifier_source_sha256':sha(verifier),
      'original_fixed_identity_cli_guard_changed':False,
      'call':'calculate(export, grid, actual_bias) pure function with explicitly new input binding',
      'original_lost_BOUNDS_json_claimed_restored':False,
      'original_BOUNDS_sha256_receipt':'f74c81e62bebbd3d8b34680fda8bba67876385e42fcdd5fbc506b8bad2e28986',
      'actual_numeric_external_moment_difference_from_recovered_vertex':moment_difference,
      'actual_numeric_ndu_difference_from_recovered_vertex':ndu_difference,
      'new_model_or_physical_execution':False}
    output=Path(__file__).with_name('FINITE_ACTOR_RECOVERY_BOUNDS.json')
    with output.open('x') as stream:stream.write(json.dumps(bounds,indent=2)+'\n')
    return {'path':str(output),'sha256':sha(output),'actual_bias_hex':actual_bias.hex(),
            'exact_rational_checks_passed':True,'recorded_numeric_margins_passed':True,
            'old_CLI_guard_unmodified':True,'original_lost_result_recreation_claimed':False}

if __name__=='__main__':main()
