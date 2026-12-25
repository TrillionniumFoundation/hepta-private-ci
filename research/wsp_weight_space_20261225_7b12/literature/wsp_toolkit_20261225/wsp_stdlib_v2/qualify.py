"""Pinned public WSP primitives and exact actual-E6 static qualification.

Zero model forwards, gradients, DP calls, or production-weight writes.
"""
from pathlib import Path
from fractions import Fraction
import base64, collections, gzip, hashlib, importlib.util, json, math, os
import resource, signal, sys, time, types
import numpy as np
from strict_patch_gate import check_patch, squared_norm, encoded

ROOT = Path(__file__).resolve().parent
VENDOR = ROOT.parent / 'wsp_stdlib_v1' / 'vendor'
E6 = Path('/workspace/scratch/7b12a506fb38/restored_library/confirmation256/root/runs/confirmation_local_v1/work/models/e6.json.gz')

def sha(b): return hashlib.sha256(b).hexdigest()
def clean(x):
    if isinstance(x, np.ndarray): return clean(x.tolist())
    if isinstance(x, np.generic): return clean(x.item())
    if isinstance(x, float) and not math.isfinite(x): return {'nonfinite': str(x)}
    if isinstance(x, dict): return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (tuple, list)): return [clean(v) for v in x]
    return x
def save(name, x):
    p = ROOT / name
    with p.open('x') as f:
        json.dump(clean(x), f, sort_keys=True, indent=2, allow_nan=False); f.write('\n')
        f.flush(); os.fsync(f.fileno())
def verify_pins():
    pins = json.loads((ROOT / 'SOURCE_PINS.json').read_text())
    for row in pins['files']:
        b = (VENDOR / row['path']).read_bytes()
        assert len(b) == row['bytes'] and sha(b) == row['sha256']
        assert hashlib.sha1(b'blob ' + str(len(b)).encode() + b'\0' + b).hexdigest() == row['git_sha']
    freeze = json.loads((ROOT / 'QUALIFICATION_FREEZE.json').read_text())
    for path, digest in freeze['local_inputs'].items(): assert sha((ROOT/path).read_bytes()) == digest
    assert sha(E6.read_bytes()) == freeze['E6_gzip_sha256']
    return freeze
def module(name):
    path = VENDOR / 'src/wsp_toolkit' / (name + '.py')
    spec = importlib.util.spec_from_file_location('wsp_toolkit.' + name, path)
    obj = importlib.util.module_from_spec(spec); sys.modules[spec.name] = obj
    spec.loader.exec_module(obj); return obj

def audit_ledger():
    master = json.loads((VENDOR/'results/paper2_master_summary.json').read_text())
    rows = master['runs']; keys = [(r['task'], r['model'], r['arm'], int(r['sample'])) for r in rows]
    by_arm = {}
    for arm in ['raw', 'hints', 'sdk', 'cli', 'mcp']:
        rr = [r for r in rows if r['arm'] == arm]
        money = [(r.get('telemetry') or {}).get('cost_usd') for r in rr]
        field = {'sdk':'verified_sdk_calls','cli':'verified_cli_calls','mcp':'verified_mcp_calls'}.get(arm)
        by_arm[arm] = {'rows': len(rr), 'verify_ok': sum(r.get('verify_ok') is True for r in rr),
            'quarantined': sum(bool(r.get('quarantined')) for r in rr),
            'verified_adoption': sum((r.get('telemetry') or {}).get(field,0) > 0 for r in rr) if field else None,
            'score_positive_not_task_success': sum(float(r['s_wb_eff']) > 0 for r in rr),
            'cost_known_count': sum(x is not None for x in money), 'cost_unknown_count': sum(x is None for x in money),
            'reported_cost_known_sum_usd': sum(float(x) for x in money if x is not None),
            'complete_cost_total_usd': None if any(x is None for x in money) else sum(float(x) for x in money)}
    inventory = []; timeout_records = []
    for path in sorted((VENDOR/'results/runs').glob('*.json')):
        d = json.loads(path.read_text()); rr = d.get('results', d.get('runs', d)) if isinstance(d,dict) else d
        rr = rr if isinstance(rr,list) else []
        completed, planned, other = 0,0,0
        for index,r in enumerate(rr):
            if not isinstance(r,dict): other += 1; continue
            if 'rc' in r:
                completed += 1
                if r['rc'] == -1:
                    cfg = r.get('cfg') or {}; key = (cfg.get('task_id'),cfg.get('model'),cfg.get('arm'),int(cfg.get('sample') or 0))
                    timeout_records.append({'file':path.name,'row':index,'key':key,'later_completed_key_present':key in keys,
                        'unique_execution_identity':r.get('run_id'),'record_sha256':sha(json.dumps(r,sort_keys=True,separators=(',',':')).encode())})
            elif 'task_id' in r or 'cfg' in r: planned += 1
            else: other += 1
        inventory.append({'file':path.name,'rows':len(rr),'rows_with_return_code':completed,
            'planned_configuration_rows':planned,'other_rows':other})
    return {'schema':'hepta-wsp-public-ledger-audit-v1','repository_commit':'ca2afba7a241038b22952af3921e6131fb4e285f',
        'master_declared_runs':master['n_runs'],'master_rows':len(rows),'unique_run_ids':len({r['run_id'] for r in rows}),
        'unique_task_model_arm_sample':len(set(keys)),'author_headline_verified_runs':222,
        'headlined_verified_minus_visible_master':222-len(rows),'by_arm':by_arm,
        'run_file_inventory':inventory,'timeout_artifact_rows':timeout_records,
        'timeout_rows_are_not_proven_distinct_executions':True,
        'author_analysis_omits_timeout_keys_that_later_completed':True,
        'new_agent_experiments':0,'coverage_note':'Pinned public archive counts differ from the documented headline. This establishes a coverage gap in this snapshot, not a contradiction in unseen full data.'}

def main():
    for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
        assert os.environ.get(name) == '1', name
    resource.setrlimit(resource.RLIMIT_CPU,(45,50)); resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3)); signal.alarm(60)
    freeze = verify_pins()
    save('QUALIFICATION_INTENT.json', {'freeze_sha256':sha((ROOT/'QUALIFICATION_FREEZE.json').read_bytes()),
        'scientific_invocation_bounds':[0,1],'new_forward_calls':0,'new_gradient_steps':0,'new_DP_calls':0})
    cpu = time.process_time(); wall = time.monotonic()
    package = types.ModuleType('wsp_toolkit'); package.__path__ = [str(VENDOR/'src/wsp_toolkit')]
    sys.modules['wsp_toolkit'] = package
    io_ops = module('io_ops'); forensics = module('forensics'); linear = module('linear_patch'); verify = module('verify_ops')
    payload = gzip.decompress(E6.read_bytes()); assert sha(payload) == freeze['E6_raw_sha256']
    model = json.loads(payload); base = {k:np.array(v,dtype=np.float64) for k,v in model['network'].items()}
    assert sum(a.size for a in base.values()) == 4324
    base['core.raw'] = np.array(model['core']['raw'],dtype=np.float64)
    assert base['core.raw'].shape == (8,) and model['parameter_count'] == 4332
    assert sum(a.size for a in base.values()) == 4332 and base['w1'].shape == (48,85)
    private = ROOT/'private'; private.mkdir(exist_ok=False)
    np.savez(private/'E6_declared_parameters_float64.npz',**base)
    bp = private/'E6_declared_parameters_float64.npz'
    full_profile = forensics.gram_spectral_profile(base['w1'],mode='input')
    w1_f64_sq = squared_norm(base['w1']); default_w1 = io_ops.load_weight_tensors(bp,['w1'])['w1']
    actual = {'source_gzip_sha256':sha(E6.read_bytes()),'source_raw_sha256':sha(payload),
        'parameter_shapes':{k:list(v.shape) for k,v in base.items()},'network_parameters':4324,'core_raw_parameters':8,'total_parameters':4332,
        'w1_cost_column_index':3,'w1_cost_column_exact_nonzeros':int(np.count_nonzero(base['w1'][:,3])),
        'exact_zero_columns':np.flatnonzero(np.all(base['w1']==0,axis=0)), 'w1_gram_profile':full_profile,
        'default_loader_dtype':str(default_w1.dtype),'original_dtype':'float64',
        'default_loader_is_byte_preserving':bool(default_w1.dtype==base['w1'].dtype and default_w1.tobytes()==base['w1'].tobytes()),
        'original_w1_squared_norm':encoded(w1_f64_sq),'default_loaded_w1_squared_norm':encoded(squared_norm(default_w1)),
        'max_absolute_cast_change':float(np.max(np.abs(default_w1.astype(np.float64)-base['w1']))),
        'new_model_forwards':0,'private_weights_published':False}
    small = np.zeros_like(base['w1'],dtype=np.float32);small[0,3]=np.float32(2.0**-16)
    zero = np.zeros_like(small)
    bad = small.copy();bad[0,0]=np.nan
    cases = [('rank_and_l0_fail',{'w1':small},Fraction(0),0,'all_requested',Fraction(1),False),
        ('l0_fail_rank_pass_all',{'w1':small},Fraction(0),1,'all_requested',Fraction(1),False),
        ('l0_fail_rank_pass_any',{'w1':small},Fraction(0),1,'any_requested',Fraction(1),True),
        ('exact_budget_boundary',{'w1':small},Fraction(1,4332),1,'all_requested',Fraction(1),True),
        ('zero_norm_budget_fail',{'w1':small},Fraction(1),1,'all_requested',Fraction(0),False),
        ('zero_delta',{'w1':zero},Fraction(1),1,'all_requested',Fraction(1),False),
        ('nonfinite',{'w1':bad},Fraction(1),1,'all_requested',Fraction(1),False),
        ('wrong_shape',{'w1':small[:1]},Fraction(1),1,'all_requested',Fraction(1),False),
        ('unknown_key',{'absent':np.ones((1,1),dtype=np.float32)},Fraction(1),1,'all_requested',Fraction(1),False)]
    reports=[]
    for name,delta,l0,rank,logic,norm,expected in cases:
        dp=private/(name+'.npz');np.savez(dp,**delta)
        vendor=verify.inspect_delta_patch(dp,bp,max_l0=float(l0),max_rank=rank)
        strict=check_patch(base,delta,max_l0=l0,max_rank=rank,budget_logic=logic,max_relative_norm=norm)
        reports.append({'name':name,'vendor':vendor,'strict':strict,'expected_strict_admissible':expected,
            'expected_matches':strict['admissible']==expected,'delta_archive_sha256':sha(dp.read_bytes())})
    tiny_base={'w':np.eye(2,dtype=np.float64)};tiny={'w':np.diag(np.array([1.,2.**-30],dtype=np.float32))}
    np.savez(private/'tiny_base.npz',**tiny_base);np.savez(private/'tiny_delta.npz',**tiny)
    vend=verify.inspect_delta_patch(private/'tiny_delta.npz',private/'tiny_base.npz',max_l0=1.,max_rank=1)
    exact=check_patch(tiny_base,tiny,max_l0=Fraction(1),max_rank=1,budget_logic='all_requested',max_relative_norm=Fraction(1))
    reports.append({'name':'F32_numerical_rank_vs_exact_rank','vendor':vend,'strict':exact,
        'expected_strict_admissible':False,'expected_matches':not exact['admissible']})
    zeros=forensics.delta_svd_forensics(np.zeros((2,2),dtype=np.float64))
    patch_rows=[]
    for name,kbg in [('low_variance_full_rank',np.diag(np.array([1.,2.]))),('exact_null_direction',np.array([[0.,1.]]))]:
        ke=np.array([[1.,0.]]);vd=np.array([[1.]])
        out=linear.nullspace_linear_patch(ke,vd,k_bg=kbg,null_frac=.5,ridge=0.,max_rank=1)
        dw=out['delta_w'];pred=ke@dw.astype(np.float64).T;bg=kbg@dw.astype(np.float64).T
        patch_rows.append({'name':name,'stored_dtype':str(dw.dtype),'stored_delta':dw,'diagnostics_pre_cast':out['diagnostics'],
            'stored_edit_rel_err':float(np.linalg.norm(pred-vd)/np.linalg.norm(vd)),
            'stored_bg_mean_output_norm':float(np.mean(np.linalg.norm(bg,axis=-1))),
            'stored_squared_norm_exact':encoded(squared_norm(dw)),
            'stored_background_exact_zero':bool(np.all(bg==0))})
    save('PUBLIC_LEDGER_AUDIT.json',audit_ledger())
    save('ACTUAL_E6_STATIC_REPORT.json',actual)
    save('PATCH_GATE_QUALIFICATION.json',{'cases':reports,'all_expected_strict_results':all(r['expected_matches'] for r in reports),
        'stored_rank_definition':'exact dyadic algebraic rank; SVD numerical rank remains a separate diagnostic',
        'budget_logic_must_be_explicit':True})
    save('LINEAR_PRIMITIVE_QUALIFICATION.json',{'zero_delta_svd':zeros,'nullspace_cases':patch_rows,
        'background_products_are_static_linear_probe_checks_not_model_forward':True})
    verify_pins()
    save('RESULT.json',{'schema':'hepta-wsp-stdlib-qualification-v2','CPU_seconds':time.process_time()-cpu,
        'wall_seconds':time.monotonic()-wall,'total_process_CPU_seconds_so_far':time.process_time(),
        'numpy_version':np.__version__,'new_model_forwards':0,'new_gradients':0,'new_DP_calls':0,
        'actual_checkpoint_weights_changed':False,'source_identity_rechecked':True,
        'strict_case_count':len(reports),'all_strict_expected_results':all(r['expected_matches'] for r in reports),
        'vendor_module_import':'Four exact pinned files imported through an isolated package namespace; package __init__, CLI and agent guard benchmark not executed.',
        'paper_full_interface_study_reproduced':False,'end_to_end_improvement_claimed':False})
    print(json.dumps(json.loads((ROOT/'RESULT.json').read_text())),flush=True)

if __name__=='__main__':main()
