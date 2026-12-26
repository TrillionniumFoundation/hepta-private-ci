"""Stdlib review of original emitted gates, counts and exact proposal words."""
import ast,hashlib,json,math,struct,time,zipfile
from pathlib import Path

def npy(raw):
    if raw[:6]!=b'\x93NUMPY':raise ValueError('not NPY')
    width=2 if raw[6]==1 else 4
    length=int.from_bytes(raw[8:8+width],'little')
    header=ast.literal_eval(raw[8+width:8+width+length].decode('latin1').strip())
    data=raw[8+width+length:];shape=header['shape']
    formats={'<f8':'d','<f4':'f','<i8':'q'}
    fmt=formats[header['descr']];size=struct.calcsize(fmt)
    if len(data)!=math.prod(shape)*size:raise ValueError('NPY extent differs')
    if header['fortran_order'] and len(shape)==2:
        rows,cols=shape
        data=b''.join(data[(j*rows+i)*size:(j*rows+i+1)*size] for i in range(rows) for j in range(cols))
    elif header['fortran_order'] and len(shape)>2:raise ValueError('unregistered rank')
    return shape,data,[v[0] for v in struct.iter_unpack('<'+fmt,data)]

def main():
    root=Path(__file__).resolve().parent/'results_raw';started=time.perf_counter()
    read=lambda name:json.loads((root/name).read_text())
    result,solver,receipt=read('run/RESULTS.json'),read('run/FLOOR_SOLVER.json'),read('EXECUTION_RECEIPT.json')
    pre,manifest=read('PREDISPATCH_ADMISSION.json'),read('RAW_ARTIFACT_INDEX.json')
    checks={}
    for name,record in manifest.items():
        data=(root/name).read_bytes()
        checks['raw_'+name]=len(data)==record['bytes'] and hashlib.sha256(data).hexdigest()==record['sha256']
    for name,record in receipt['artifacts'].items():
        if name!='RUN_PROTOCOL.json':checks['terminal_'+name]=manifest['run/'+name]==record
    original,dual=result['floor_independent_checks'],result['original_space_dual']
    energy,reduced=solver['energy'],solver['reduced_energy'];scale=max(1.,energy,reduced)
    stationarity_limit=1e-7*max(1.,math.sqrt(2*energy));negative_gap_allowance=64*2.**-52*161*scale
    alpha=-math.log(.95)
    checks.update(
      authoritative_complete=bool(result['complete'] and receipt['complete']),
      candidate_accepted=bool(result['scientific_success'] and solver['accepted'] and result['array_candidate_accepted']),
      input_identity=pre['input_sha256']=='200f628fda3a9de5726c4510946817bac447176246220535aecff3d50868a97c',
      source_freeze=receipt['source_freeze_sha256']=='ae0bb5de9013e80adac253fd5ea86789175332eb3a24cf338398c9d2b229b1c4',
      unchanged=bool(result['source_and_input_unchanged'] and receipt['source_and_input_unchanged']),
      solver_probability=solver['original_full_vocabulary_loss']<=alpha,
      independent_probability=original['complete_vocabulary_nll']<=alpha and original['path_probability_F64']>=.95,
      probability_exp=original['path_probability_F64']==math.exp(-original['complete_vocabulary_nll']),
      protection=solver['original_protection_max']<=1e-8 and original['max_abs_original_P_U']<=1e-8,
      energy_identity=abs(energy-reduced)<=1e-8*scale,
      range_stronger_sufficient_bound=solver['original_range_error']<=1e-8,
      stationarity=solver['original_tangent_stationarity_norm']<=stationarity_limit,
      gap_upper=solver['ordinary_F64_duality_gap']<=1e-6*scale,
      gap_lower=solver['ordinary_F64_duality_gap']>=-negative_gap_allowance,
      dual_probability=dual['original_complete_vocabulary_nll']<=alpha,
      dual_protection=dual['max_abs_P_U_F64']<=1e-8,
      single_dispatch=result['floor_solver_calls']==1 and result['same_q_solver_calls']==1,
      no_model_calls=result['new_model_loads']==result['new_model_forwards']==result['new_network_backprop_calls']==0,
      no_retry=receipt['automatic_retries']==0)
    counts,trace=solver['counts'],solver['inner_trace']
    checks['inner_count']=counts['inner_solves']==len(trace)==19
    checks['grouped_count']=counts['grouped_loss_gradient_evaluations']==counts['lbfgs_objective_gradient_evaluations']+counts['inner_solves']+counts['refinement_grouped_loss_gradient_evaluations']
    for name in trace[0]['refinement']['counts']:
        checks['count_'+name]=counts['refinement_'+name]==sum(item['refinement']['counts'][name] for item in trace)
    for name,maximum in [('refinement_hvp_evaluations','maximum_refinement_hvp_evaluations'),('grouped_loss_gradient_evaluations','maximum_grouped_loss_gradient_evaluations'),('lbfgs_objective_gradient_evaluations','maximum_lbfgs_objective_gradient_evaluations')]:
        checks['budget_'+name]=counts[name]<=solver[maximum]
    with zipfile.ZipFile(root/'run/PROPOSALS.npz') as archive:
        if sum(i.file_size for i in archive.infolist())>33554432:raise ValueError('NPZ cap exceeded')
        arrays={Path(name).stem:npy(archive.read(name)) for name in archive.namelist()}
    for name,(_,data,_) in arrays.items():
        checks['array_hash_'+name]=hashlib.sha256(data).hexdigest()==result['proposals']['array_sha256'][name]
    shape,data,values=arrays['floor_update'];retained=arrays['terminal_floor_candidate'][1]
    in_json=b''.join(struct.pack('<d',value) for row in solver['terminal_candidate_audit']['update'] for value in row)
    word_diff=sum(data[i:i+8]!=retained[i:i+8] for i in range(0,len(data),8))
    json_word_diff=sum(data[i:i+8]!=in_json[i:i+8] for i in range(0,len(data),8))
    checks['proposal_shape_finite']=shape==(128,28) and all(math.isfinite(v) for v in values)
    checks['exact_U_identities']=data==retained==in_json
    fsum_energy=math.fsum(v*v for v in values)/2
    fsum_reference=math.fsum(v*v for v in arrays['same_q_update'][2])/2
    evidence={'U_values':len(values),'accepted_vs_retained_word_differences':word_diff,'accepted_vs_JSON_word_differences':json_word_diff,
      'energy_reported':energy,'independent_fsum_energy':fsum_energy,'fsum_energy_difference':fsum_energy-energy,
      'same_q_energy_reported':result['same_problem_exact_q']['identity_energy'],'same_q_fsum_energy':fsum_reference,
      'stationarity_limit':stationarity_limit,'stationarity':solver['original_tangent_stationarity_norm'],
      'reduced_stationarity':solver['selected_reduced_gradient_norm_after_refinement'],
      'full_N_grouped_stationarity':solver['selected_full_numerical_null_grouped_stationarity_norm'],
      'independent_original_space_stationarity':dual['original_white_stationarity_norm'],
      'negative_gap_allowance':negative_gap_allowance,'gap':solver['ordinary_F64_duality_gap'],
      'strict_dual_gap':dual['strict_equality_gap_diagnostic'],'protection_tolerance_dual_gap':dual['protection_tolerance_gap_diagnostic']}
    report={'schema':'pft.v2.cached-emitted-result-review.v1','passed':all(checks.values()),'checks':checks,'check_count':len(checks),'evidence':evidence,
      'scope':'Recomputed frozen gates/counters from original emitted diagnostics and exact proposal bytes; not another H/P/Z vocabulary or model run. fsum energy differences are reported, not used to replace original gates.',
      'new_solver_calls':0,'new_full_model_calls':0,'new_original_H_P_Z_loads':0,'ordinary_F64_diagnostics_only':True,'same_case_development_only':True,
      'source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'wall_seconds':time.perf_counter()-started}
    (root/'EMITTED_RESULT_REVIEW.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps({'passed':report['passed'],'checks':len(checks),'failed':[k for k,v in checks.items() if not v],'evidence':evidence,'wall_seconds':report['wall_seconds']},indent=2))
    return 0 if report['passed'] else 1

if __name__=='__main__':raise SystemExit(main())
