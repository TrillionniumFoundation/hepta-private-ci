"""Bind the successful original preparation and read only four old CSR arrays."""
from pathlib import Path
from bounded_io import need,unique,pin
from predecessor_checks import unwrap,durable_receipt
from interval_farkas import decode_csr

ARRAYS=('CSR_DATA.f64le','CSR_COLUMNS.i32le','CSR_ROWPTR.i32le','BOUNDS.f64le')
CONTROL_NAMES={'matrix_seal','original_protocol','prepare_result','prepare_end',
    'current_protocol','current_parent_result','current_reused_record',
    'current_H_start','current_H_status','current_H_logs',
    'generator_geometry','generator_prepare'}


def load(index,reader):
    need(index['schema']=='hepta.q147-interval-farkas-saved-inputs.v1' and
        index['source_worlds']==177 and index['rows']==4569 and index['columns']==147 and
        index['nonzeros']==202321,'the one prior actual matrix axis')
    controls=index['controls'];arrays=index['arrays']
    need(set(controls)==CONTROL_NAMES and set(arrays)==set(ARRAYS),'closed original control and array roles')
    refs=list(controls.values())+list(arrays.values())
    need(len({r['path'] for r in refs})==len(refs),'unique fixed input objects')
    reader.scope.reads.update(r['path'] for r in controls.values())
    raw={name:reader.read(ref) for name,ref in controls.items()}
    values={name:unique(data) for name,data in raw.items() if not name.startswith('generator_')}
    current=values['current_protocol'];original=values['original_protocol']
    parent=values['current_parent_result'];reused=values['current_reused_record']
    start=unwrap(values['current_H_start'])
    need(start['job']['id']=='1a29dbf729e-d253-a46b' and
        start['job']['idempotency_key']==current['event'] and
        start['job']['request_digest']=='f1652e49acd1c094116eae984ec7fce8efbf49a3f9f69e3b5cb871684203df13',
        'original actual one-thread request identity')
    protocol_pin=pin(raw['current_protocol'])
    need(start['job']['args'][-1]==protocol_pin['sha256']==parent['protocol_sha256'],
        'original launched frozen source contract')
    durable=durable_receipt(values['current_H_status'],values['current_H_logs'],start['job']['id'])
    logs=unwrap(values['current_H_logs']);outer=unique(logs['stdout']['text'].encode())
    need(outer['result']==controls['current_parent_result'] and outer['complete'] is True,
        'original full terminal stdout binds the saved parent bytes')
    need(parent['complete'] is True and parent['failure'] is None and parent['all_children_terminal'] is True and
        parent['released_phases']==['solve'] and parent['children']['solve']['returncode']==0 and
        parent['children']['qualify']['released'] is False,
        'completed former scientific event with unstarted weight qualification')
    need(reused==parent['reused_preparation'] and reused['complete'] is True and
        reused['all_prepared_artifacts_full_bytes_verified'] is True and
        reused['new_matrix_construction']==reused['new_BFS']==reused['new_DP']==reused['new_head']==0,
        'previous complete immutable preparation reuse')
    seal=values['matrix_seal'];prepared=values['prepare_result'];end=values['prepare_end']
    need(current['sealed_prepare_reuse']['matrix_seal']==controls['matrix_seal'] and
        current['sealed_prepare_reuse']['protocol']==controls['original_protocol'] and
        reused['original_matrix']==controls['matrix_seal'] and
        current['sealed_prepare_reuse']['prepare']['result']==controls['prepare_result'] and
        current['sealed_prepare_reuse']['prepare']['end']==controls['prepare_end'],
        'whole original preparation source/terminal/matrix chain')
    need(prepared['complete'] is True and prepared['matrix_seal']==controls['matrix_seal'] and
        end['complete'] is True and end['result']==controls['prepare_result'] and
        end['protocol_sha256']==pin(raw['original_protocol'])['sha256'],
        'successful original matrix construction')
    for role,name in [('generator_geometry','teacher_geometry.py'),('generator_prepare','prepare_matrix.py')]:
        need(pin(raw[role])==original['source_files'][name]==current['source_files'][name],
            'original exact comparison and RN conversion source bytes')
    need(original['strict_earlier_sufficient_margin']==current['strict_earlier_sufficient_margin']=='1/1099511627776' and
        original['fixed_teacher']==current['fixed_teacher']=='filtered_direct_q147' and
        original['variables']==current['variables']==147 and original['protected_words']==current['protected_words']==49,
        'unchanged fixed strengthened directional-box problem')
    need(seal['schema']=='hepta.filtered-teacher-single-LP-matrix.v1' and seal['complete'] is True and
        seal['worlds']==177 and seal['rows']==4569 and seal['variables']==147 and seal['nonzeros']==202321 and
        seal['support_states']==1377 and seal['support_positive_edges']==1200 and
        seal['single_row_box_obstructions']==0 and seal['LP_should_start'] is True,
        'one full original finite normalized row axis')
    expected_sizes=(1618568,809284,18280,36552)
    origin=Path(controls['matrix_seal']['path']).parent
    for name,size in zip(ARRAYS,expected_sizes):
        need(arrays[name]==seal['rows_artifacts'][name] and arrays[name]['path']==str(origin/name) and
            arrays[name]['bytes']==size,'same sealed original numeric array identity')
    reader.scope.reads.update(r['path'] for r in arrays.values())
    payload=tuple(reader.read(arrays[name]) for name in ARRAYS)
    need(sum(map(len,payload))==2482684,'only four original numeric payloads')
    matrix=decode_csr(*payload,rows=4569,columns=147)
    provenance=dict(complete=True,original_durable_execution=durable,
        original_matrix_seal=controls['matrix_seal'],original_exact_row_sha256=seal['exact_row_sha256'],
        numerical_payload_files=4,numerical_payload_bytes=2482684,
        metadata_files=len(controls),no_world_or_hidden_array_reads=True,
        new_teacher_support_or_matrix_construction=0,original_zero_and_rounding_contract_bound=True,
        source_margin='1/1099511627776',source_teacher='filtered_direct_q147')
    return payload,matrix,provenance
