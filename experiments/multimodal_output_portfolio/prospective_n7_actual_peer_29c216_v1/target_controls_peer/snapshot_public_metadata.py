"""Independent public-source/metadata snapshot only; never imports a candidate.

All source files are read as bytes or parsed with ast.parse. No H, Git, scientific
archive, descriptor, target packet, media, model or candidate function is used.
"""
from pathlib import Path
import ast
import hashlib
import json
import os
import time

HERE = Path(__file__).resolve().parent
EXT = Path('/workspace/scratch/93254713cb3c')
OWN = Path('/workspace/scratch/29c21622cfa1')
PRIOR = OWN / 'repo_audit_new7_existing_s_peer_v1'
TARGET = EXT / 'runtime_audit/public_target_controls_review_v3'
SROOT = EXT / 'new7_s_v2_publication'
GR = EXT / 'runtime_audit/public_new7_GR_actual_v1'
OLD = EXT / 'runtime_audit/public_n7_GR_actual_v1'
REPO_REVIEW = EXT / ('hepta-private-ci/experiments/multimodal_output_portfolio/'
                    'n7_target_controls_source_v3_20261227_9325/REVIEW.json')

def pin(b):
    return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}

def canon(v):
    return (json.dumps(v, ensure_ascii=False, sort_keys=True, indent=2,
                       allow_nan=False) + '\n').encode()

def write(name, b):
    p = HERE / name
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('xb') as f:
        f.write(b); f.flush(); os.fsync(f.fileno())
    if p.read_bytes() != b:
        raise ValueError('Own exact create-only snapshot readback')
    return {'path': str(p), **pin(b)}

origins = []
checks = []

def check(name, condition, detail=None):
    row = {'name': name, 'passed': bool(condition)}
    if detail is not None:
        row['detail'] = detail
    checks.append(row)
    if not condition:
        write('LOCAL_METADATA_FAILURE.json', canon({'checks': checks}))
        raise ValueError(name)

def copy(src, dest, expected=None, full_semantic_read=False):
    b = src.read_bytes()
    check('bounded public file ' + dest, len(b) <= 1 << 20)
    if expected is not None:
        check('exact original pin ' + dest, pin(b) == expected)
    saved = write(dest, b)
    origins.append({'origin': str(src), 'copy': dest, **pin(b),
                    'full_semantic_read_by_reviewer': full_semantic_read})
    return b

def unwrap(v):
    if isinstance(v, dict) and set(v) == {'status', 'value'}:
        if v['status'] != 'fulfilled':
            raise ValueError('Retained tool call was not fulfilled')
        v = v['value']
    if isinstance(v, dict) and 'content' in v:
        if v.get('isError'):
            raise ValueError('Retained tool error')
        if v.get('structuredContent') is not None:
            return v['structuredContent']
        texts = [x['text'] for x in v['content'] if x.get('type') == 'text']
        if len(texts) != 1:
            raise ValueError('One original tool JSON text')
        return json.loads(texts[0])
    return v

def normal(label, paths, expected_job):
    vals = {}
    originals = {}
    for key, p in paths.items():
        b = p.read_bytes()
        originals[key] = {'path': str(p), **pin(b)}
        vals[key] = unwrap(json.loads(b))
    req, start, st, logs = (vals[k] for k in ('request','start','status','logs'))
    check(label + ' same job', start['job']['id'] == st['job_id'] == logs['job_id'] == expected_job)
    check(label + ' normal complete success', start['launch']['ok'] is True
          and st['state'] == 'succeeded' and st['exit_code'] == 0
          and all(st[k] is True for k in ('output_complete','output_durable','terminal_publication_confirmed'))
          and all(st[k] is False for k in ('automatic_retry','timed_out','cancelled')))
    for k in ('args','cwd','executable','host','idempotency_key'):
        check(label + ' request/start ' + k, req[k] == start['job'][k])
    sizes = {}
    for k in ('stdout','stderr'):
        item = logs[k]; b = bytes.fromhex(item['bytes_hex'])
        check(label + ' complete stream ' + k, item['offset'] == 0
              and item['next_offset'] == item['size'] == len(b)
              and item['eof'] is True and item['text'].encode() == b
              and st['log_bytes'][k] == {'seen': len(b), 'stored': len(b)}
              and st['log_errors'][k] is None and st['log_synced'][k] is True
              and st['log_truncated'][k] is False)
        sizes[k] = len(b)
    return {'label': label, 'job_id': expected_job, 'state': st['state'],
            'exit_code': st['exit_code'], 'idempotency_key': req['idempotency_key'],
            'created_unix_ms': start['job'].get('created_unix_ms'),
            'terminal_status_observed_at_unix_ms': st.get('at_unix_ms'),
            'terminal_observation_is_not_exact_finish_time': True,
            'stream_bytes': sizes, 'originals': originals}

started = time.time_ns()
tmraw = copy(TARGET / 'MANIFEST.json', 'target_controls/MANIFEST.json', full_semantic_read=True)
tm = json.loads(tmraw)
check('public controls snapshot declares no T and no formal plan',
      tm['T_target_reads'] == 0 and tm['formal_release_plan_frozen'] is False)
for n, item in tm['files'].items():
    copy(TARGET / n, 'target_controls/' + n, item, full_semantic_read=True)
review_raw = copy(REPO_REVIEW, 'target_controls/INDEPENDENT_V3_REVIEW.original.json', full_semantic_read=True)
review = json.loads(review_raw)
review_files = {Path(v['path']).name: {k:v[k] for k in ('bytes','sha256')} for v in review['files']}
source_mf = json.loads((TARGET/'SOURCE_REVIEW_MANIFEST.original.json').read_bytes())
check('four source review pins exactly match V3 source', review_files == source_mf)
check('V3 source review remains conditional on final plan and gate',
      review['passed'] is True and review['formal_release_plan_and_actual_gate_still_required'] is True
      and review['private_target_reads'] == review['science_calls'] == 0)
asts = []
for n in tm['files']:
    if n.endswith('.py'):
        ast.parse((TARGET/n).read_bytes(), filename=n)
        asts.append(n)

s_names = ['ROOT_SOURCE_REVIEW.json','REVIEW.json','SOURCE_REVIEW_ZH.md',
           'ROOT_QUALIFICATION_STATUS.json','ROOT_QUALIFICATION_LOGS.json',
           'SOURCE_FREEZE.json','frozen_source/SOURCE_MANIFEST.json',
           'frozen_source/PROTOCOL.json','source_api_qualification_v1/RESULT.json']
for n in s_names:
    copy(SROOT/n, 'S_v2_additions/'+n, full_semantic_read=n != 'source_api_qualification_v1/RESULT.json')
smfraw = (SROOT/'frozen_source/SOURCE_MANIFEST.json').read_bytes()
check('fixed S V2 manifest', pin(smfraw) == {'bytes':1048,
      'sha256':'b5d505caa296524028fa8638a149f7960a04a0fc87645b6d59f892cad98d0395'})
sm = json.loads(smfraw)
for n, item in sm['files'].items():
    b = (SROOT/'frozen_source'/n).read_bytes()
    check('current S file pinned ' + n, pin(b) == item)
    check('current S equals prior sealed snapshot ' + n,
          b == (PRIOR/'S_v2_snapshot/frozen_source'/n).read_bytes())
for k in ('request','start','status','logs'):
    pass
timeline = [
    normal('new G', {k:GR/'G_NORMAL'/(k.upper()+'.json') for k in ('request','start','status','logs')}, '1a2b8e286e9-49c7-b3d'),
    normal('new R', {k:GR/'R_NORMAL'/(k.upper()+'.json') for k in ('request','start','status','logs')}, '1a2b8ee0147-49c7-c0c'),
    normal('new G/R final admission', {k:GR/'FINAL_ADMISSION_NORMAL'/(k.upper()+'.original.json') for k in ('request','start','status','logs')}, '1a2b8f4d300-49c7-c64'),
    normal('S V2 source freeze', {'request':SROOT/'normal/newS_v2_freeze_request.json',
           'start':SROOT/'normal/newS_v2_freeze_start.json','status':SROOT/'normal/newS_v2_freeze_result_0.json',
           'logs':SROOT/'normal/newS_v2_freeze_result_1.json'}, '1a2b9011ad6-49c7-d50'),
    normal('S V2 source-only qualification', {'request':SROOT/'normal/newS_v2_qual_request.json',
           'start':SROOT/'normal/newS_v2_qual_start.json','status':SROOT/'ROOT_QUALIFICATION_STATUS.json',
           'logs':SROOT/'ROOT_QUALIFICATION_LOGS.json'}, '1a2b90201c2-49c7-d5b')]
for i in range(4):
    check('observed chronology link %d'%i,
          timeline[i]['terminal_status_observed_at_unix_ms'] < timeline[i+1]['created_unix_ms'])

final = json.loads((GR/'FULL_ADMISSION/G_R_FROZEN_BINDINGS_v1__RESULT.json').read_bytes())
check('complete new cohort and no T release flag',
      final['passed'] is True and final['T_access_permitted'] is False
      and final['G_named'] == 5271 and final['G_phases'] == 21
      and final['G_bundles'] == 280 and final['G_payloads'] == final['R_payloads_read_in_full'] == 1120)
qual = json.loads((SROOT/'source_api_qualification_v1/RESULT.json').read_bytes())
check('actual qualification remains zero science',
      qual['passed'] is True and qual['new_science_calls'] == 0
      and qual['new_target_or_public_data_reads'] == 0
      and qual['target_admission_generation_native_score_API_called'] is False)

source_refs = {}
def ref(name, p, remote=None, scope='exact public metadata bytes'):
    b = p.read_bytes(); source_refs[name] = {'local': str(p), **pin(b), 'scope':scope}
    if remote is not None:
        source_refs[name]['remote'] = remote

newroot = '/home/qian-qi/work/ndu-modal4-prospective-new-candidates-93254713-v1'
sremote = '/home/qian-qi/work/ndu-new7-candidate-scoring-93254713-20261227-v2'
ref('new_G_R_complete',GR/'FULL_ADMISSION/G_R_FROZEN_BINDINGS_v1__RESULT.json',newroot+'/G_R_FROZEN_BINDINGS_v1/RESULT.json')
ref('new_G_binding',GR/'FULL_ADMISSION/stage_controls_R_v1__GENERATION_BINDING.json',newroot+'/stage_controls_R_v1/GENERATION_BINDING.json')
ref('new_R_binding',GR/'FULL_ADMISSION/G_R_FROZEN_BINDINGS_v1__READBACK_BINDING.json',newroot+'/G_R_FROZEN_BINDINGS_v1/READBACK_BINDING.json')
ref('scoring_manifest',SROOT/'frozen_source/SOURCE_MANIFEST.json',sremote+'/frozen_source/SOURCE_MANIFEST.json')
ref('scoring_source_qualification',SROOT/'source_api_qualification_v1/RESULT.json',sremote+'/source_api_qualification_v1/RESULT.json')
ref('scoring_source_review',SROOT/'REVIEW.json','/home/qian-qi/work/ndu-new7-S-final-review-93254713-20261227-v2/REVIEW.json')
ref('operator_source_review',REPO_REVIEW,scope='full public V3 review; remote location not established by this file')
ref('reviewed_operator_four_source_manifest',TARGET/'SOURCE_REVIEW_MANIFEST.original.json',
    '/home/qian-qi/work/ndu-n7-target-operator-source-review-93254713-v3/MANIFEST.json')
ref('formal_freeze_constructor',TARGET/'construction/FREEZE_OPERATOR.py',scope='reviewed existing constructor; not executed by this auditor')
ref('two_entry_qualifier',TARGET/'construction/QUALIFY_TWO_ENTRIES.py',scope='reviewed source; future --help imports are not a scientific run')
ref('previous_conditional_handoff',PRIOR/'HANDOFF.json',scope='immutable previous independent review')
for n in ('dependencies/window/source/pp_io.py','source/n7_contract.py'):
    ref('dependency_'+Path(n).stem, PRIOR/'dependency_source'/n,
        '/home/qian-qi/work/ndu-modal4-prospective-evaluator-93254713-runtime-v3/frozen_source/'+n,
        scope='full source semantic read; no import')
receipt = OWN/'root_n7_select_actual_v1/actual_recovery/first_collect.RECEIPT.json'
ref('prior_collect_receipt',receipt,scope='metadata receipt only; member RESULT bytes were not reread here')
c = json.loads(receipt.read_bytes())
source_refs['source_collect_metadata_needed'] = {
    'origin_host':'desktop','origin_path':
    '/home/qian-qi/HeptaRuntimeTasks/ndu-modal4-prospective-windows-29c21622-20261226-v2/root_continuation_93254713_v1/window_recovery_v1/first_collect/RESULT.json',
    **c['archive']['members']['RESULT.json'],
    'identity_provenance':str(receipt),'full_body_reviewed_this_turn':False,
    'ROG_local_path_for_freeze_constructor':None,
    'remaining_condition':'Use an already verified ROG exact copy, or root performs one metadata-only original-byte transfer; do not use a summary.'}

reg = json.loads((EXT/'runtime_audit/public_new7_frozen_v1/frozen_source/REGISTRATION.json').read_bytes())
source_refs['original_checkpoint_binding'] = reg['original_checkpoint_binding']
source_refs['original_N7_G_binding'] = reg['original_N7_G_binding']
source_refs['original_N7_R_binding'] = reg['original_N7_R_binding']

observed_dirs = []
for root in (TARGET,SROOT,EXT/'runtime_audit/public_new7_GR_actual_v1'):
    observed_dirs.append({'root':str(root),'relative_paths':sorted(p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file())})
write('PUBLIC_FILENAME_OBSERVATION.json',canon({'schema':'repo_audit.new7.public-filename-observation.v1',
      'observed_at_unix_ns':time.time_ns(),'directories':observed_dirs,
      'is_global_or_remote_inventory':False,'no_actual_T_or_S_job_in_this_public_snapshot':True,
      'formal_release_plan_not_in_this_snapshot':True,
      'future_or_unpublished_remote_work_not_excluded':True}))
write('SOURCE_REFERENCES.json',canon({'schema':'repo_audit.new7.TS.minimum-source-references.v1',
      'references':source_refs,'formal_operator_manifest_sha256':None,
      'gate_job_id':None,'assembler_job_id':None,'actual_T_job_id':None,'actual_new_S_job_id':None}))
write('ACTUAL_CHRONOLOGY.json',canon({'schema':'repo_audit.new7.observed-pre-T-chronology.v1',
      'normals':timeline,'not_timestamp_proof_of_first_target_read':True,
      'final_GR_absence_check':'The executed final admission source checks that the one fixed original T output directory does not exist; this is a snapshot-specific absence check.',
      'future_causality_required':'Final operator source including RELEASE_PLAN -> exact successful gate normal -> complete gate RESULT readback -> 35 acquisitions through the reviewed JS -> actual assembler -> actual original T -> actual new S.'}))
write('ORIGIN_INDEX.json',canon({'schema':'repo_audit.new7.public-followup-origins.v1','files':origins}))
write('METADATA_VERIFICATION.json',canon({'schema':'repo_audit.new7.public-followup-verification.v1',
      'passed':all(c['passed'] for c in checks),'checks':checks,'check_count':len(checks),
      'ast_only_files':asts,'candidate_imports_or_calls':0,'H_calls':0,'Git_calls':0,
      'target_descriptor_payload_or_private_packet_reads':0,
      'scientific_archive_or_array_reads':0,'new_science':0,
      'elapsed_seconds':(time.time_ns()-started)/1e9,
      'earlier_interactive_diagnostic_failure':{'type':'KeyError','field':'stdout',
         'reason':'The source-only normal wrapper had status/value around the tool object; no candidate was called. The unwrapping is explicit in this metadata-only script.'}}))
print(json.dumps({'metadata_checks':len(checks),'all_passed':all(c['passed'] for c in checks),
                  'source_AST_only':len(asts),'actual_T_job_id':None,'actual_S_job_id':None,
                  'snapshot_originals':len(origins),'candidate_calls':0},sort_keys=True))
