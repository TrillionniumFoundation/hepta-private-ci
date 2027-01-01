"""Verify the completed matrix and the failed, terminal predecessor without solving."""
from pathlib import Path
from bounded_io import need, unique, pin
from predecessor_checks import unwrap

PREPARE_NAMES={'START.json','CSR_DATA.f64le','CSR_COLUMNS.i32le','CSR_ROWPTR.i32le',
    'BOUNDS.f64le','ROW_AXIS.u32le','ROW_BOX_OBSTRUCTION.u8','OBJECTIVE.f64le',
    'SUPPORT_INDEX.json','MATRIX_SEAL.json','OPEN_AUDIT.json','SOURCE_READS.json','RESULT.json'}
SOLVE_NAMES={'START.json','SOLVER_PROFILE_BEFORE.json','SOLVER_CALL_STARTED.json',
    'OPEN_AUDIT.json','SOURCE_READS.json','RESULT.json'}
UNCHANGED=('prepare_matrix.py','teacher_support.py','teacher_geometry.py','teacher_inputs.py',
    'support_witness.py','bounded_io.py','input_io.py','exact_budget.py','cached_program.py',
    'joint_deploy.original.py','ORIGINAL_NUMERIC_PROFILE.json')

def verify(protocol,read,identity):
    prior=protocol['sealed_prepare_reuse']
    start=unwrap(unique(read(prior['H_start'])))['job']
    status=unwrap(unique(read(prior['H_status'])))
    logs=unwrap(unique(read(prior['H_logs'])))
    need(start['id']==status['job_id']==logs['job_id']==prior['job_id'] and
        start['idempotency_key']==prior['event'] and start['request_digest']==prior['request_digest'] and
        start['args'][1]==prior['protocol']['sha256'],'same original failed request and protocol')
    need(status['state']=='failed' and status['exit_code']==1 and status['output_complete'] is True and
        status['output_durable'] is True and status['terminal_publication_confirmed'] is True and
        status['timed_out'] is False and status['cancelled'] is False,'original durable failure, not UNKNOWN')
    for label in ('stdout','stderr'):
        row=logs[label];raw=bytes.fromhex(row['bytes_hex'])
        need(row['offset']==0 and row['eof'] is True and row['size']==row['next_offset']==len(raw) and
            status['log_bytes'][label]==dict(seen=len(raw),stored=len(raw)) and
            status['log_synced'][label] is True and status['log_truncated'][label] is False and
            status['log_errors'][label] is None,'entire original failed log channel')
    printed=unique(bytes.fromhex(logs['stdout']['bytes_hex']))
    old=unique(read(prior['protocol']))
    need(old['event']==prior['event'] and old['status']=='FROZEN_REVIEWED_ONCE' and
        old['selected_inputs']==protocol['selected_inputs'] and old['fixed_teacher']==protocol['fixed_teacher'],
        'same original teacher/input identity')
    need(all(old['source_files'][n]==protocol['source_files'][n] for n in UNCHANGED),
        'all mathematical preparation and parameter-source bytes unchanged')
    for key in ('worlds','full_states','variables','protected_words','strict_earlier_sufficient_margin',
        'later_margin','objective','extra_metadata','original_numeric_profile','roles_per_case'):
        need(old[key]==protocol[key],'original scientific target and exact gates unchanged')
    parent=unique(read(prior['parent_result']))
    need(printed['result']==prior['parent_result'] and printed['complete'] is False and
        parent['complete'] is False and parent['all_children_terminal'] is True and
        parent['event']==prior['event'] and parent['protocol_sha256']==prior['protocol']['sha256'] and
        parent['released_phases']==['prepare','solve'],'complete prior failure and release boundary')
    children=parent['children']
    need(set(children)=={'prepare','solve','qualify'} and children['prepare']['returncode']==0 and
        children['prepare']['released'] is True and children['solve']['returncode']==1 and
        children['solve']['released'] is True and children['qualify']['released'] is False and
        type(children['qualify']['returncode']) is int,'successful prepare and terminal uncompleted solve; no qualifier release')
    for child in children.values():
        need(child['log_setup_complete'] is True and all(v['complete'] is True for v in child['logs'].values()),
            'all original child logs complete')
        for row in child['logs'].values():identity(Path(row['path']),row)
    manifests={}
    for phase,names in (('prepare',PREPARE_NAMES),('solve',SOLVE_NAMES)):
        contract=prior[phase];end=unique(read(contract['end']));manifest=unique(read(contract['manifest']))
        need(end['event']==prior['event'] and end['phase']==phase and
            end['protocol_sha256']==prior['protocol']['sha256'] and end['manifest']==contract['manifest'] and
            end['result']==contract['result'],'bound old phase manifest/result')
        need(end['complete'] is (phase=='prepare') and len(manifest)==len(names) and
            {r['name'] for r in manifest}==names,'entire old output set without a returned proposal')
        origin=Path(contract['result']['path']).parent
        for row in manifest:
            need(row['path']==str(origin/row['name']),'original direct phase member')
            identity(origin/row['name'],row)
        identity(Path(contract['end']['path']),contract['end'])
        identity(Path(contract['manifest']['path']),contract['manifest'])
        need({k:end['result'][k] for k in ('bytes','sha256')}==
            {k:next(r for r in manifest if r['name']=='RESULT.json')[k] for k in ('bytes','sha256')},
            'result belongs to complete original manifest')
        manifests[phase]=end
    need(parent['phases']['prepare']['end']==prior['prepare']['end'] and
        parent['phases']['prepare']['result']==prior['prepare']['result'],'original parent admitted the whole matrix phase')
    failure=unique(read(prior['solve']['result']))
    need(failure['complete'] is False and failure['error_type']=='MemoryError' and
        failure['error']=='std::bad_alloc' and
        manifests['solve']['ledger']['phase']=='sole_solver_call_started','retained native allocation failure, no feasibility claim')
    started=unique(read(prior['solver_call_started']))
    need(started['calls_started']==1 and started['calls_completed']==0 and
        started['matrix']==prior['matrix_seal'],'one prior wrapper attempt recorded, not a zero-call fiction')
    prepared=unique(read(prior['prepare']['result']));matrix=unique(read(prior['matrix_seal']))
    need(prepared['complete'] is True and prepared['matrix_seal']==prior['matrix_seal'] and
        prepared['rows']==matrix['rows']==4569 and prepared['nonzeros']==matrix['nonzeros']==202321 and
        prepared['support_states']==matrix['support_states']==1377 and matrix['support_positive_edges']==1200 and
        matrix['worlds']==177 and matrix['full_states']==76984 and matrix['variables']==147 and
        matrix['LP_should_start'] is True and matrix['single_row_box_obstructions']==0 and
        matrix['original_source_index']==protocol['selected_inputs'],'entire frozen matrix, no new support traversal')
    refs=[*matrix['rows_artifacts'].values(),matrix['objective'],matrix['support_index']]
    saved=matrix['complete_artifact_readback']
    need(len(refs)==len(saved)==8 and len({r['path'] for r in refs})==8 and
        {r['path']:r for r in saved}=={r['path']:r for r in refs},'all eight original matrix/support artifacts sealed')
    for ref in refs:identity(Path(ref['path']),ref)
    return prepared,dict(complete=True,original_job_id=prior['job_id'],original_failure_retained=True,
        original_matrix=prior['matrix_seal'],all_prepared_artifacts_full_bytes_verified=True,
        previous_solver_wrapper_attempts=1,previous_native_iterations_unknown=True,
        new_BFS=0,new_matrix_construction=0,new_DP=0,new_head=0)
