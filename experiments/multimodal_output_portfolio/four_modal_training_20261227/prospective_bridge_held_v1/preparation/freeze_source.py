"""Metadata/source preparation only: AST+compile objects, never exec/import.

This local tool freezes a reviewable source package. It does not write to a
remote host, read media/target/embedding payloads, or launch scientific work.
"""
import ast
import hashlib
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT.parent
OLD = WORK / 'ndu_four_modal_actuator_v2r1_runner'
PRIOR_SOURCE = 'd0001b60af78ef8d1a6e1d873a191f8616f9c83ae0136856d89c3652263c2850'
PRIOR_EXEC = 'a3d11635ba4ee2fc25188077261f2dbe46e30762166a4d5b5be749fc277475dd'
EPISODES = ('P17_01','P17_02','P17_03','P17_04','P37_101','P37_102','P37_103')
REMOTE_OLD = '/home/qian-qi/work/ndu-four-modal-generation-training-29c21622-20261226-v2r1'
REMOTE_NEW = '/home/qian-qi/work/ndu-modal4-prospective-seven-29c21622-20261226-v1'


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def read_meta(relative):
    path = WORK / relative
    raw = path.read_bytes()
    if len(raw) > 1 << 20:
        raise ValueError('Small known metadata source only')
    return json.loads(raw), {'path': str(path), **identity(raw)}


def save(name, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
    path = ROOT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    if path.read_bytes() != raw:
        raise OSError('Complete local create-only readback differs')
    return identity(raw)


def old_closure(directory, filename, expected):
    root = OLD / directory; raw = (root/filename).read_bytes()
    if identity(raw)['sha256'] != expected:
        raise ValueError('Unchanged original manifest identity')
    manifest = json.loads(raw); files = manifest['files']; result = {}
    observed = {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
    if observed != set(files) | {filename}:
        raise ValueError('Complete original source membership')
    for name, pin in files.items():
        path = root / name
        if path.is_symlink() or identity(path.read_bytes()) != pin:
            raise ValueError('Original source member changed: '+name)
        result[name] = {'path': str(path), **pin}
    return {'directory': str(root), 'manifest': {'path': str(root/filename), **identity(raw)},
            'files': result, 'read_scope': 'source and saved source metadata; no payload path followed'}


def placeholder(path=None):
    return {'path': path, 'bytes': None, 'sha256': None}


def stage(which):
    root = REMOTE_OLD + ('/first_generation_q1' if which == 'A' else '/first_training_q1')
    value = {'root': root, 'job_id': None,
        'normal_originals': {k: placeholder() for k in ('request','start','status','logs')},
        'result': placeholder(root+'/science/RESULT.json'),
        'science_receipt': placeholder(root+'/control/science.RECEIPT.json'),
        'outer_receipt': placeholder(root+'/OUTER_RECEIPT.json'),
        'science_archive': placeholder(root+'/science.original.zip'),
        'control_archive': placeholder(root+'/control.original.zip')}
    value['handoff_manifest_sha256' if which == 'A' else 'training_capture_manifest_sha256'] = None
    return value


def main():
    start = time.monotonic()
    source = old_closure('source', 'SOURCE_MANIFEST.json', PRIOR_SOURCE)
    execution = old_closure('execution', 'EXECUTOR_MANIFEST.json', PRIOR_EXEC)
    selections, inventory_pin = read_meta('ndu_text_block_prospective_evaluation_v2/IDENTITY_SELECTION_INPUT.proposed.json')
    findings, findings_pin = read_meta('repo_audit_prospective_evaluation_metadata_v1/METADATA_FINDINGS.json')
    scope, scope_pin = read_meta('root_metadata_scope_review_v1/RESULT.json')
    prior_freeze, freeze_pin = read_meta('repo_audit_prospective_evaluation_metadata_v1/EVALUATION_FREEZE_CONTRACT.json')
    residual, residual_pin = read_meta('ndu_withheld_metadata_audit_v1/RESIDUAL_INVENTORY_AND_GATES.json')
    rows = selections['all_seven_test_candidate_identities']
    if (tuple(r['episode_id'] for r in rows) != EPISODES or len(rows) != 7
            or any(r['all_history_unexposed_proved'] is not False
                   or r['whole_media_sha256'] is not None
                   or r['new_window_or_observation_identity'] is not None for r in rows)
            or scope['passed'] is not True or tuple(scope['remaining_videos']) != EPISODES
            or scope['population_or_unseen_training_claim'] is not False):
        raise ValueError('Exact previously reviewed seven-video metadata projection')
    metadata = {'schema': 'ndu.modal4.prospective-seven-metadata-projection.v1',
        'source': inventory_pin, 'field': 'all_seven_test_candidate_identities', 'rows': rows,
        'new_development_episodes': ['P18_08','P31_06'], 'new_development_ordinals': [2,3],
        'old_P25_P30_protocol_preserved_and_not_relabelled': True,
        'known_historical_metadata_audit': findings_pin, 'parent_scope_review': scope_pin,
        'previous_freeze_contract': freeze_pin, 'old_four_new_group_failure': residual_pin,
        'whole_annotation_CSV_previous_access': True,
        'complete_global_owner_history_proved': False, 'encoder_pretraining_overlap': 'UNKNOWN',
        'never_labels_read_claim': False, 'population_IID_claim': False,
        'same_participant_all_seven_inventory_videos_kept': True,
        'no_new_observed_payload_embedding_window_target_or_media_read': True,
        'actual_new_producer_or_encoder_success_asserted': False,
        'scope': 'prospective frozen-method evaluation after metadata selection; not globally unseen data'}
    save('metadata/SEVEN_VIDEO_METADATA.json', metadata)
    save('MISSING_GATES.json', {'schema': 'ndu.modal4.prospective-missing-gates.v1',
        'complete_scientific_profile_ready': False, 'science_authorized': False,
        'gates': [
          {'id':'B_CHECKPOINT','status':'WAIT_ACTUAL_SUCCESS_AND_ROOT_PINS',
           'need':['original B complete normal and two archives','unique training snapshot manifest SHA',
                   'new source publication and separately authorized readonly export'],
           'implemented':['admit_B','58 exact-array export','fixed four arms from saved development selection']},
          {'id':'SEVEN_PUBLIC_PRODUCERS','status':'NO_ACTUAL_PRODUCER_IN_KNOWN_METADATA',
           'need':['one pre-fixed input-only window per seven video identities','actual observation/mask identity and whole/source media evidence',
                   'same frozen encoder/model lock and28 actual raw/unit F32 pairs','source/normal/full archive independent upstream admission'],
           'implemented':['identity-only preparation plan','strict seven-row public projection','original F32 admission and promotion']},
          {'id':'N7_GENERATION_NORMAL_AND_R','status':'CORE_COMPONENTS_ONLY',
           'need':['freeze whole workload/normal resource/source/environment closure','record complete normal and science/control archives',
                   'independent whole N7 normal/archive/source admission around typed/payload verifier'],
           'implemented':['selected static real forward','visible-policy9 fresh branches','35 auxiliary typed phases','all112_or336 payload readback'],
           'not_equivalent_to_old_N2_seal':True},
          {'id':'POST_GENERATION_TARGET_SCORE','status':'PRODUCER_ABI_AND_EXECUTION_GATE_PENDING',
           'need':['new actual7 private descriptor commitments and28 target identities','operator release after complete cohort generation plus independentR',
                   'all transfer attempts/refusals/unknowns retained separately from accepted distinct originals',
                   'exact-once7+28 scientific release and28 target decodes','new bounded score normal/native callback retention'],
           'implemented':['original hard reward over released tuples','same-fee static and recursive NDU','fixed participant-weighted descriptive metrics'],
           'unimplemented_target_reader_intentionally_not_replaced_by_passed_flag':True}],
        'unknown_global_history_is_disclosed_not_converted_to_unexposed':True,
        'no_target_based_replacement_or_test_reselection':True})
    save('templates/CHECKPOINT_INPUT_BINDING.template.json', {
        'schema':'ndu.modal4.prospective-checkpoint-input.v1','stage_A':stage('A'),'stage_B':stage('B')})
    save('templates/ROOT_CHECKPOINT_PUBLICATION.template.json', {
        'schema':'ndu.modal4.prospective-checkpoint.publication.v1','commit':None,
        'source_manifest_sha256':None,'binding_sha256':None,
        'authorize_once':'first_checkpoint_export_v1','source_full_readback_passed':False,
        'original_B_normal_and_archives_verified':False,
        'reserved_media_embedding_target_access_authorized':False})
    save('templates/PENDING_CHECKPOINT_NORMAL_REQUEST.json', {
        'host':'rog','executable':'/usr/bin/python3.14','cwd':REMOTE_NEW,
        'args':['-I','-B',REMOTE_NEW+'/source/export_checkpoint_once.py',
            '--original-source',REMOTE_OLD+'/source','--original-execution',REMOTE_OLD+'/execution',
            '--output',REMOTE_NEW+'/first_checkpoint_export_v1',
            '--binding',REMOTE_NEW+'/ROOT_CHECKPOINT_INPUT_BINDING.json',
            '--publication',REMOTE_NEW+'/ROOT_CHECKPOINT_PUBLICATION.json',
            '--source-manifest','PENDING_ACTUAL_SOURCE_MANIFEST',
            '--binding-sha256','PENDING_ACTUAL_BINDING_SHA256',
            '--publication-sha256','PENDING_ACTUAL_PUBLICATION_SHA256',
            '--published-commit','PENDING_ACTUAL_SOURCE_COMMIT'],
        'env':{'PYTHONDONTWRITEBYTECODE':'1','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1',
               'MKL_NUM_THREADS':'1','NUMEXPR_NUM_THREADS':'1'},
        'timeout_seconds':960,'memory_max_bytes':2<<30,'cpu_quota_percent':100,'nice':15,
        'idempotency_key':'ndu-modal4-prospective-checkpoint-first-29c21622-20261226-v1'})
    meta_pins = [inventory_pin,findings_pin,scope_pin,freeze_pin,residual_pin]
    pins = {'schema':'ndu.modal4.prospective-source-pins.v1',
        'development_published_source_commit':'50ec1553d53cd2250db6d2b6e07a259aa9dcd371',
        'source':source,'execution':execution,'metadata':meta_pins,
        'source_files_not_copied_or_modified':True,'new_private_payload_reads':0,
        'metadata_historical_labels_disclosed_not_hidden':True}
    save('SOURCE_PINS.json', pins)
    py = sorted((ROOT/'source').glob('*.py'))
    if len(py) != 7:
        raise ValueError('Seven new runtime modules; preparation is separately counted')
    compiled=[]
    for p in [*py,Path(__file__).resolve()]:
        raw = p.read_bytes(); tree = ast.parse(raw, filename=str(p))
        compile(tree,str(p),'exec',dont_inherit=True,optimize=0)
        compiled.append({'name':p.relative_to(ROOT).as_posix(),**identity(raw),
                         'AST_and_compile_object_only':True,'executed_or_imported':False})
    # Literal reading and integer arithmetic only: no candidate function is
    # loaded, imported, eval'ed, or executed to produce this static matrix.
    independent = {'input_named':7*17,'static_named_max':7*(19+27+27+27),
        'visible_selected_named_max':7*(19+27+27+319),'static_bundles':7*4,
        'visible_selected_bundles':7*(3+9),'static_payloads':7*4*4,
        'visible_selected_payloads':7*(3+9)*4,'q_steps_max':7*8*16,
        'native_LINEARIZE_max':7*4,'native_original_callbacks_max':7*23,
        'aggregate_CE_calls':4*2*3,'score_named_max':9*7*(3+9)+7*6+4*2*3,
        'checkpoint_arrays':23+2+3*11,'candidate_numeric_calls':0}
    save('STATIC_CALL_MATRIX.json', {'schema':'ndu.modal4.prospective-static-matrix.v1',
        'arithmetic_from_source_contract':independent,
        'actual_declared_matrix_depends_only_on_B_frozen_mode':True,
        'not_a_scientific_qualification':True})
    payload_names = [p.relative_to(ROOT).as_posix() for p in py]
    payload_names += ['BRIDGE_CONTRACT_ZH.md','MISSING_GATES.json','metadata/SEVEN_VIDEO_METADATA.json',
        'templates/CHECKPOINT_INPUT_BINDING.template.json','templates/ROOT_CHECKPOINT_PUBLICATION.template.json',
        'templates/PENDING_CHECKPOINT_NORMAL_REQUEST.json','SOURCE_PINS.json','STATIC_CALL_MATRIX.json',
        'preparation/freeze_source.py']
    frozen = {n:identity((ROOT/n).read_bytes()) for n in sorted(payload_names)}
    mf = save('SOURCE_MANIFEST.json', {'schema':'ndu.modal4.prospective-source-manifest.v1',
        'profile':'ndu.modal4.prospective-seven-fixed-forward.v1','files':frozen,
        'candidate_import_or_scientific_execution':0})
    # Source-after is a byte re-read, not an extra scientific test.
    if any(identity((ROOT/n).read_bytes()) != p for n,p in frozen.items()):
        raise ValueError('New source changed during static preparation')
    old_closure('source','SOURCE_MANIFEST.json',PRIOR_SOURCE)
    old_closure('execution','EXECUTOR_MANIFEST.json',PRIOR_EXEC)
    report = {'schema':'ndu.modal4.prospective-source-static.v1','passed':True,
        'source_manifest':mf,'new_runtime_AST':7,'preparation_AST':1,'compiled_objects':compiled,
        'prior_source_members_verified':76,'prior_executor_members_verified':6,
        'prior_source_and_execution_members_unchanged':True,
        'new_source_before_after_unchanged':True,'metadata_rows_retained_exact':7,
        'metadata_sources_read':meta_pins,'independent_static_counts':independent,
        'author_source_review_scope':'all7 runtime modules and referenced B/graph/owner/fee/CE interfaces; not independent peer',
        'static_issue_closed_before_freeze':'full paid-row tapes must not pass32768-node materialize; full validate then small root-field projection',
        'python':sys.version,'elapsed_seconds':time.monotonic()-start,
        'candidate_imports':0,'candidate_function_calls':0,'model_codec_native_solver_calls':0,
        'new_media_embedding_private_target_reads':0,'remote_process_START':0,'Git_ref_changes':0,
        'B_checkpoint_export_or_7video_science_completed':False}
    pin=save('STATIC_REPORT.json',report)
    print(json.dumps({'passed':True,'source_manifest':mf,'static_report':pin,
        'runtime_AST':7,'source_members':len(frozen),'scientific_execution':0},sort_keys=True))


if __name__ == '__main__':
    main()
