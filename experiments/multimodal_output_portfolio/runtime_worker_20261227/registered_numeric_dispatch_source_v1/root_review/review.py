"""Independent saved-byte/source audit; stdlib only, no worker import/run."""
from pathlib import Path
import ast
import hashlib
import json
import math
import zipfile

B = Path(__file__).resolve().parents[1]
D = B / 'runtime_hia_numeric_dispatch_profile_v1'
O = Path(__file__).resolve().parent

def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def read(path):
    return json.loads(Path(path).read_bytes())

def parse_tool(value):
    if value.get('isError'):
        raise ValueError(value)
    if value.get('structuredContent') is not None:
        return value['structuredContent']
    return json.loads(next(x['text'] for x in value['content'] if x['type'] == 'text'))

checks = []
def ck(name, value):
    if not value:
        raise AssertionError(name)
    checks.append(name)

ready = read(D/'READY_HANDOFF.json')
ck('exact frozen handoff', pin((D/'HANDOFF.json').read_bytes()) ==
   {'bytes':11921,'sha256':'0a678e159f58488d575013547ada981ee93d100248ede2587f7c22b740afc469'})
handoff = read(D/'HANDOFF.json')
ck('actual science remains unexecuted in source handoff', handoff['new_scientific_dispatches'] == 0)
ck('exact compact archive', pin((D/'DELIVERY_COMPACT.zip').read_bytes()) ==
   {'bytes':712419,'sha256':'7d418e1137f6facc4fafc61cb3c0be899252fde07737d297a5c0d4ba74853a1f'})
with zipfile.ZipFile(D/'DELIVERY_COMPACT.zip') as z:
    mf = json.loads(z.read('DELIVERY_FILE_MANIFEST.json'))
    ck('exact162 unique compact members', len(z.namelist()) == len(set(z.namelist())) == 162)
    ck('complete compact membership', set(z.namelist()) == set(mf['members']) | {'DELIVERY_FILE_MANIFEST.json'})
    for name, ref in mf['members'].items():
        raw = z.read(name)
        ck('archive complete SHA/CRC/EOF '+name, pin(raw) == ref and raw == (D/name).read_bytes())
index = read(D/'ORIGINAL_FILE_INDEX.json')
for name, ref in index['files'].items():
    ck('local original identity '+name, pin((D/name).read_bytes()) == {k:ref[k] for k in ('bytes','sha256')})

source = D/'source/host_profile_v1'
packet_raw = (D/'artifacts/HOST_SOURCE_PACKET_V1.json').read_bytes()
ck('host source packet pin', pin(packet_raw) == {'bytes':62794,'sha256':'71996419adf2e38130c0c3bc2236a689ee329305b819b80d4be0086c7820b971'})
packet = json.loads(packet_raw)
manifest = read(source/'SOURCE_MANIFEST.json')
ck('host manifest pin', pin((source/'SOURCE_MANIFEST.json').read_bytes()) ==
   {'bytes':1382,'sha256':'19988c237b6a345670fb42d4e74dbbe46e53c4cb8301d8214975c7e9bfb558ef'})
ck('complete host source membership', set(packet['files']) == set(manifest['files']) | {'SOURCE_MANIFEST.json'})
ast_names = []
for name, ref in packet['files'].items():
    raw = (source/name).read_bytes()
    ck('packet and disk agree '+name, raw == ref['text'].encode() and pin(raw) == {k:ref[k] for k in ('bytes','sha256')})
    if name in manifest['files']:
        ck('manifest agrees '+name, pin(raw) == manifest['files'][name])
    if name.endswith('.py'):
        ast.parse(raw, filename=name); ast_names.append(name)
ck('exact3 source AST only', len(ast_names) == 3)

fresh = read(O/'FRESH_NORMAL_TOOL_ORIGINALS.json')
normal_rows = []
for name, job, prefix, counts in [
    ('build','1a2b5c30a1d-d253-3980a','DISPATCH_BUILD_V3',(598,0)),
    ('recovery','1a2b5cd329c-d253-39981','PREPARE_RECOVERY_V3',(507,0)),
    ('admission','1a2b5d992de-d253-39b92','HOST_PREPARE_V1',(515,0)),
]:
    status = parse_tool(fresh['status_'+name]); logs = parse_tool(fresh['logs_'+name])
    oldstatus = read(D/'artifacts'/f'{prefix}_STATUS.original.json')
    oldlogs = read(D/'artifacts'/f'{prefix}_LOGS.original.json')
    ck(name+' fresh successful durable terminal', status['job_id'] == job and status['state'] == 'succeeded'
       and status['exit_code'] == 0 and status['output_complete'] and status['output_durable']
       and status['terminal_publication_confirmed'] and not status['timed_out'] and not status['cancelled'])
    ck(name+' terminal matches retained original', all(status[k] == oldstatus[k] for k in
       ('job_id','state','exit_code','output_complete','output_durable','log_bytes','log_errors','log_synced','log_truncated')))
    for stream, n in zip(('stdout','stderr'),counts):
        row = logs[stream]; raw = bytes.fromhex(row['bytes_hex'])
        ck(name+' '+stream+' complete original bytes', row['offset'] == 0 and row['next_offset'] == row['size'] == n
           and row['eof'] and len(raw) == n and raw == row['text'].encode() and row == oldlogs[stream]
           and status['log_bytes'][stream] == {'seen':n,'stored':n} and status['log_synced'][stream]
           and status['log_errors'][stream] is None and not status['log_truncated'][stream])
    normal_rows.append({'name':name,'job':job,'stdout':counts[0],'stderr':counts[1]})

build = read(D/'artifacts/build_v3/RESULT.json')
ck('real Rust types compiled without stubs/science', build['passed'] and not build['error'] and not build['finalization_errors']
   and build['result']['cargo_build']['exit_code'] == 0 and build['result']['real_types']
   and not build['result']['stub_types'] and build['scientific_calls'] == 0)
for stream in ('stdout','stderr'):
    ck('whole Cargo '+stream, pin((D/f'artifacts/build_v3/CARGO_BUILD.{stream}.original').read_bytes()) ==
       {k:build['result']['cargo_build'][stream][k] for k in ('bytes','sha256')})

recovery = D/'artifacts/recovery_v3/prepared_inputs_v2'
saved_checks = read(recovery/'CHECKS.json')
ck('230 original recovery checks all passed', len(saved_checks) == 230 and all(r['passed'] for r in saved_checks))
recovered = read(recovery/'OWNER_RECOVERY.json'); metadata = read(recovery/'INPUT_METADATA.json')
ck('learned22 exact declared owner and no construction', recovered['projected_owner_identity'] ==
   '4723a5044662dd1ebf0ab97dde227eb19bb40c8ecea1d780ea60a76444eecef0' == metadata['owner_identity']
   and recovered['owner_or_tree_objects_constructed'] == 0 and recovered['scientific_calls'] == 0)
ck('22-block original layout', len(recovered['blocks']) == len(metadata['parameters']) == 22
   and sum(r['bytes']//8 for r in recovered['blocks'].values()) == 829263)
for name, row in recovered['blocks'].items():
    r = metadata['parameters'][name]
    ck('metadata links original block '+name, r['shape'] == row['shape'] and r['artifact'] ==
       {k:row[k] for k in ('bytes','sha256')} and math.prod(row['shape'])*8 == row['bytes'])
ck('36 original CAS records', len(metadata['cas_files']) == 36 and sum(x['bytes'] for x in metadata['cas_files'].values()) == 6780109)
rr = read(recovery/'RESULT.json')
ck('original recovery no model or target', rr['passed'] and rr['parameter_words'] == 829263
   and rr['new_encoder_model_native_codec_FD_VJP_calls'] == rr['private_targets_opened'] == 0)

ad = D/'artifacts/host_preparation_v1/artifact_validation_v1'
admission = read(ad/'ACTUAL_RETURN.json')
ck('real Rust artifact-only admission', admission['passed'] and admission['native_intent_validated']
   and admission['new_python_child_calls'] == admission['new_scientific_calls'] == 0
   and admission['authority'] == 'DENY_ALL' and not admission['execution_authorized'])
ck('835449 tensor words/84 leaf words/36 originals admitted', admission['actual_body_summary'] ==
   {'bytes':6780109,'leaf_words':84,'retained_leaf_origin':'8249335e124deb54bf3567c8ee1d47ded8e83297c4ff1d9bb4fa03d1fe6faa29',
    'tensor_words':835449,'unique_artifacts':36})
ck('worker 225 files unchanged in actual preparation', read(ad/'WORKER_SOURCE_AFTER.json')['unchanged']
   and len(read(ad/'WORKER_SOURCE_AFTER.json')['files']) == 225)
plan = read(source/'HOST_PLAN.json'); contract = read(source/'SCIENTIFIC_CONTRACT.json')
profile = read(source/'HOST_PROFILE.template.json')
ck('profile no execution in template', profile['execution_authorized'] is False and profile['scientific_entry_admitted'] is False)
ck('all actual inputs bound to profile', profile['input_bindings'] == metadata['input_bindings'] and profile['expected']['owner_identity'] == metadata['owner_identity'])
ck('single finite N2 numerical graph', contract['dynamic_trees'] == 1 and contract['static_trees'] == 0
   and contract['nodes'] == 21 and contract['edges'] == 20 and contract['q_step_calls'] == 320
   and contract['native_LINEARIZE'] == contract['native_VJP'] == contract['edges'] == 20
   and contract['whole_graph_VJP'] == 1 and contract['head_pullbacks'] == 21)
ck('no fresh target encoder hard-score FD or training', all(contract[k] == 0 for k in
   ('new_FD','new_encoder_calls','new_hard_scores','new_targets','new_training_updates')))
ck('research boundary explicit', not contract['product_MP1_dispatch'] and not contract['main_Q24_cast']
   and contract['ordered_modalities'] == ['Text','Image','Audio','Video'] and contract['authority'] == 'DENY_ALL')
ck('fixed budgets separate whole normal and worker', plan['resources'] == contract['resources'] ==
   {'wall_millis':600000,'cpu_millis':450000,'memory_bytes':3<<30,'retained_bytes':6<<30}
   and plan['outer']['minimum_free_bytes'] == 13<<30 and plan['outer']['normal_wall_seconds'] == 900)

result = {'schema':'ndu.root-numeric-dispatch-preparation-review.v1','passed':True,
    'source_manifest':pin((source/'SOURCE_MANIFEST.json').read_bytes()),
    'compact_original':pin((D/'DELIVERY_COMPACT.zip').read_bytes()),'compact_members':162,
    'local_index_files_verified':len(index['files']),'source_AST_only':ast_names,
    'fresh_normal_terminals_and_complete_streams':normal_rows,'checks_passed':len(checks),
    'checks':checks,'scientific_actual_at_review':0,'new_candidate_imports':0,
    'new_model_native_VJP_FD_target_calls':0,'full_remote_CAS_or_large_archive_read_claimed':False,
    'manual_source_review':[
      'Full three Python host modules and real Rust dispatcher reviewed. Native invocation is reconstructed and validated by real types before exactly one published adapter call.',
      'Fresh RuntimeReceipt must match intent, Completed/DENY_ALL/exit0, durable group close, original scientific RESULT, and both archives. Validation-only has zero science child.',
      'CPU450 seconds is Python425 plus native25, not whole-job aggregate. Rust supervisor and outer retention are separately bounded and reported.',
      'Saved G/M define one local continuous anchor. This is numerical Runtime integration, not hard-output quality, full model training, or a cross-request FD oracle.'
    ],
    'execution_condition':'Publish exact host source, fill actual root publication/authorization pins, then one stable-key normal dispatch. User already authorized this work.'}
(O/'ROOT_SOURCE_AND_PREPARATION_REVIEW.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,sort_keys=True)+'\n')
print(json.dumps({k:v for k,v in result.items() if k not in ('checks','manual_source_review')},ensure_ascii=False))
