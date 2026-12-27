"""Prepare Stage471 by reference; only root may invoke --freeze with TIME.json.

The default --preflight reads immutable artifacts and writes a small local
precheck. It does not create PUBLICATION_STATE, GROUP files, timestamps, Git
objects, remote jobs, or candidate scientific returns.
"""
from pathlib import Path, PurePosixPath
import argparse
import ast
import json

import build_stage448 as h
from build_stage462 import add_ref as prior_add_ref
from publication_finalize import finalize

B = Path(__file__).resolve().parent
S = B / 'root_stage471'
BASE = 'experiments/multimodal_output_portfolio/'
PARENT = '9cb1434f19b842695268dce42aa753eb6f28af55'
PARENT_TREE = '90f6dc8efc1b2b7f12614defbde2ec1ec2ce2b78'
GZIP = Path('/tmp/hepta-checkpoint-export-29c21622-v2/EXPORT.original.zip.gz')
GZIP_PIN = {'bytes': 7555399, 'sha256': '8414272f6834fb6b3e549fcc2f0c7e4c6ee65de0b195e6c40714fe9613ac41af'}
ACTIVE = B / 'root_checkpoint_desktop_transport_actual_v1'
PRIVATE_NAME = 'UPLOADS.private.json'

P = {
    'checkpoint_actual': BASE + 'prospective_modal4_20261227/checkpoint_export_actual_v2',
    'checkpoint_peer': BASE + 'prospective_modal4_20261227/checkpoint_export_root_reader_peer_v1',
    'windows_install': BASE + 'prospective_modal4_20261227/windows_source_install_v2',
    'global_kl': BASE + 'research_formulation_20261227/global_policy_trust_region_v1',
    'global_kl_peer': BASE + 'research_formulation_20261227/global_policy_trust_region_peer_v1',
    'robust_kl': BASE + 'research_formulation_20261227/robust_action_kl_v1',
    'static_oracle': BASE + 'four_modal_training_20261227/static_menu_oracle_v1',
    'gpu_v3': BASE + 'prospective_modal4_20261227/gpu_encoder_v3',
    'gpu_unknown': BASE + 'prospective_modal4_20261227/gpu_metadata_unknown_recovery_v1',
    'unknown_design': BASE + 'prospective_modal4_20261227/owned_unknown_retirement_design_v1',
    'gpu_peer_v2': BASE + 'prospective_modal4_20261227/gpu_encoder_peer_v2_hold',
    'gpu_peer_v3': BASE + 'prospective_modal4_20261227/gpu_encoder_peer_v3',
    'n7_source': BASE + 'prospective_modal4_20261227/evaluator_v2',
    'verification': BASE + 'verification_stage471/publication',
}

CHECKS = []


def require(condition, name):
    CHECKS.append({'check': name, 'passed': bool(condition)})
    if not condition:
        raise ValueError(name)


def load(path):
    return json.loads(Path(path).read_bytes())


def check(path, expected):
    actual = h.pin(Path(path).read_bytes())
    require(all(actual[k] == expected[k] for k in ('bytes', 'sha256')), 'exact bytes/SHA: ' + str(path))
    return actual


def safe_relative(name):
    path = PurePosixPath(name)
    require(bool(name) and not path.is_absolute() and '..' not in path.parts and '.' not in path.parts,
            'relative publication member: ' + name)
    return path.as_posix()


def add_ref(path, origin):
    """Use the old reference helper, adding explicit NPZ binary handling only."""
    origin = Path(origin)
    resolved = origin.resolve(strict=True)
    require(PRIVATE_NAME not in origin.parts and PRIVATE_NAME not in PurePosixPath(path).parts,
            'private upload body excluded: ' + path)
    require(not origin.is_relative_to(ACTIVE) and not resolved.is_relative_to(ACTIVE.resolve()),
            'active desktop transport excluded: ' + path)
    if origin.suffix == '.npz':
        if path in h.mapping:
            raise ValueError('Duplicate path ' + path)
        raw = origin.read_bytes()
        h.mapping[path] = {'local': str(resolved), **h.pin(raw), 'encoding': 'base64'}
    else:
        prior_add_ref(path, origin)


def indexed(prefix, root, manifest_name, *, expected_count=None, extras=()):
    root = Path(root)
    index = load(root / manifest_name)
    members = index['files']
    require(type(members) is dict, 'dictionary manifest: ' + str(root / manifest_name))
    if expected_count is not None:
        require(len(members) == expected_count, 'manifest member count: ' + str(root / manifest_name))
    for name, pin in sorted(members.items()):
        name = safe_relative(name)
        origin = root / name
        if 'path' in pin:
            require(Path(pin['path']).resolve() == origin.resolve(), 'manifest physical path: ' + name)
        check(origin, pin)
        h.add(prefix + '/' + name, origin)
    for name in (manifest_name, *extras):
        if prefix + '/' + name not in h.mapping:
            h.add(prefix + '/' + name, root / name)
    return index


def verify_source_manifest(root, name='SOURCE_MANIFEST.json', count=None):
    root = Path(root)
    obj = load(root / name)
    members = obj['files']
    if type(members) is dict:
        rows = [(n, v) for n, v in members.items()]
    else:
        require(type(members) is list, 'list source manifest: ' + str(root / name))
        rows = [(row['name'] if 'name' in row else str(Path(row['path']).relative_to(root)), row)
                for row in members]
    if count is not None:
        require(len(rows) == count, 'source manifest count: ' + str(root / name))
    for rel, pin in rows:
        check(root / safe_relative(rel), pin)
    return obj


def peer(prefix, folder, *, expected_status=None):
    root = B / folder
    handoff = load(root / 'HANDOFF.json')
    if expected_status is not None:
        require(handoff['status'] == expected_status, 'peer status: ' + folder)
    for pin in handoff.get('files', []):
        path = Path(pin['path'])
        require(path.is_relative_to(root), 'peer member stays inside source root: ' + str(path))
        check(path, pin)
    h.directory(prefix, root)
    return handoff


def collect():
    """Build all artifact references, excluding generated ledger/progress."""
    global CHECKS
    CHECKS = []
    h.S, h.F, h.mapping, h.add = S, S / 'files', {}, add_ref
    prior = load(B / 'root_stage470/PUBLICATION_STATE.json')
    require(prior['verified'] is True and prior['commit'] == PARENT and prior['tree'] == PARENT_TREE,
            'verified exact Stage470 parent and tree')

    actual = B / 'root_modal4_checkpoint_export_actual_v2'
    review_path = actual / 'ROOT_FULL_ARCHIVE_REVIEW.json'
    check(review_path, {'bytes': 33513, 'sha256': 'bffbb787e9ee49225c8fcba1965dd842e1da9082102c8caa182bf26fc0057b4d'})
    review = load(review_path)
    require(review['passed'] is True and review['all39_members_full_SHA_EOF_CRC'] is True
            and review['all58_array_words_and_finiteness_checked'] is True
            and review['normal_exit0_complete70_0_and_durable'] is True,
            'complete checkpoint actual normal/archive/58-array review passed')
    require(review['model_freeze_identity'] == 'a43b7cbc0cdc41e49a356c55885228ee2292c1c3e07b73852726c0a6108f99b9',
            'actual checkpoint freeze identity')
    require(review['compressed'] == GZIP_PIN, 'full compressed checkpoint report pin')
    check(GZIP, GZIP_PIN)
    require(review['new_generation_training_encoder_target_calls'] == 0,
            'checkpoint exporter did not add science or target calls')
    for name, pin in load(actual / 'LOCAL_DELIVERY_MANIFEST.json')['files'].items():
        if PRIVATE_NAME not in PurePosixPath(name).parts:
            check(actual / safe_relative(name), pin)
    for path in sorted((actual / 'export_originals').iterdir()):
        if path.is_file() and path.name in review['archive_members']:
            check(path, review['archive_members'][path.name])
    h.directory(P['checkpoint_actual'], actual, exclude=(PRIVATE_NAME,))
    h.add(P['checkpoint_actual'] + '/full_archive/EXPORT.original.zip.gz', GZIP)
    cp = B / 'repo_audit_checkpoint_export471_peer_v1/REVIEW.json'
    cp_review = load(cp)
    require(cp_review['status'] == 'NO_DEFINITE_BLOCKER_IN_REVIEWED_FIXED_ORIGINAL_SCOPE',
            'checkpoint reader source peer scope')
    check(B / 'verify_checkpoint_export471.py', cp_review['source'])
    h.directory(P['checkpoint_peer'], cp.parent)

    windows = B / 'repo_audit_prospective_windows_sourceprep_v2'
    wh = load(windows / 'HANDOFF.json')
    require(wh['passed'] is True and wh['normal']['exit_code'] == 0
            and wh['normal']['complete'] is True and wh['normal']['durable'] is True,
            'windows source-only actual normal passed')
    require(wh['scope']['select_HEAD_window_collect_calls'] == 0
            and wh['scope']['CSV_media_target_reads'] == 0,
            'windows preparation is zero selection/media/target calls')
    require(wh['archive']['whole_and_all_members_SHA_CRC_EOF_verified'] is True,
            'windows preparation whole archive/member verification')
    check(windows / 'STATIC.original.zip', wh['archive'])
    indexed(P['windows_install'], windows, 'PUBLICATION_INDEX.json', expected_count=33,
            extras=('HANDOFF.json', 'READY.json'))

    global_root = B / 'ndu_global_policy_trust_region_v1'
    global_result = load(global_root / 'DIAGNOSTICS.json')
    require(global_result['passed'] is True and global_result['checks_passed'] == 60
            and len(global_result['records']) == 11, 'global KL saved diagnostic 11 returns/60 checks')
    require(global_result['new_model_target_codec_native_calls'] == 0,
            'global KL diagnostic adds zero model/target/codec/native calls')
    for name, pin in global_result['source'].items():
        check(global_root / safe_relative(name), pin)
    h.directory(P['global_kl'], global_root)
    peer(P['global_kl_peer'], 'repo_audit_global_policy_trust_region_peer_v1')

    robust = B / 'ndu_robust_action_kl_v1'
    rh = load(robust / 'HANDOFF.json')
    require(rh['actual_local_exit_code'] == 0 and rh['new_pure_synthetic_function_execution'] == 1,
            'robust KL finite synthetic qualification actual scope')
    check(robust / 'first_qualification_v1/RESULT.json', rh['actual_result'])
    require(load(robust / 'first_qualification_v1/RESULT.json')['passed'] is True,
            'robust KL retained qualification passed')
    verify_source_manifest(robust, count=4)
    indexed(P['robust_kl'], robust, 'DELIVERY_MANIFEST.json', expected_count=40, extras=('HANDOFF.json',))

    oracle = B / 'ndu_modal4_static_menu_oracle_v1'
    oh = load(oracle / 'HANDOFF.json')
    require(oh['actual_local_exit_code'] == 0 and oh['actual_checks'] == 656
            and oh['new_scientific_model_codec_score_native_encoder_target_calls'] == 0,
            'static-menu oracle saved-only actual scope and checks')
    check(oracle / 'first_saved_analysis_v1/RESULT.json', oh['result'])
    require(oh['baseline_exact_paid_difference'] == '-1/2000'
            and oh['shared_row_oracle_masks'] == [0, 11]
            and oh['shared_best_global_static_mask'] == 9, 'static-menu result identities')
    verify_source_manifest(oracle, count=6)
    indexed(P['static_oracle'], oracle, 'DELIVERY_MANIFEST.json', expected_count=14, extras=('HANDOFF.json',))

    gpu = B / 'runtime_hia_colab_encoder_execution_v1'
    gh = load(gpu / 'HANDOFF_V3.json')
    require(gh['source_manifest']['sha256'] == 'b4d497def333ea55d98e9f3b941cef4100ac3ec92059ffa4e679b494728cdefa',
            'GPU V3 current source identity, not V1/V2')
    for name, pin in [('source_v3/SOURCE_MANIFEST.json', gh['source_manifest']),
                      ('SOURCE_PACKET_V3.json', gh['source_packet']),
                      ('STATIC_REVIEW_V3.json', gh['static_review']),
                      ('SOURCE_V3_DIFF.patch', gh['exact_diff'])]:
        check(gpu / name, pin)
    verify_source_manifest(gpu / 'source_v3', count=40)
    packet = load(gpu / 'SOURCE_PACKET_V3.json')
    require(len(packet['files']) == 68, 'GPU V3 packet exact 68 originals')
    gpu_names = set()
    for row in packet['files']:
        name = safe_relative(row['name'])
        require(name not in gpu_names, 'GPU V3 unique member: ' + name)
        gpu_names.add(name)
        check(gpu / name, row)
        if 'text' in row:
            require((gpu / name).read_bytes() == row['text'].encode('utf-8'), 'GPU packet text original: ' + name)
        h.add(P['gpu_v3'] + '/' + name, gpu / name)
    for name in ('SOURCE_PACKET_V3.json', 'HANDOFF_V3.json'):
        h.add(P['gpu_v3'] + '/' + name, gpu / name)
    require(sum(name.startswith('final_metadata_v3/') for name in gpu_names) == 19,
            'GPU V3 exact 19 final metadata originals')
    require(gh['scientific_STARTs'] == 0 and gh['model_loads'] == 0
            and gh['environment_ten_source_actual_pins'] is None,
            'GPU source-only, actual ten-source lock pending')

    recovery = gpu / 'metadata_recovery_v1'
    recovery_index = load(recovery / 'FILE_INDEX.json')
    require(type(recovery_index['files']) is list and len(recovery_index['files']) == 22,
            'UNKNOWN recovery exact indexed originals')
    for row in recovery_index['files']:
        origin = Path(row['path'])
        require(origin.is_relative_to(recovery), 'UNKNOWN indexed original root')
        check(origin, row)
        h.add(P['gpu_unknown'] + '/' + str(origin.relative_to(recovery)), origin)
    h.add(P['gpu_unknown'] + '/FILE_INDEX.json', recovery / 'FILE_INDEX.json')
    ext = recovery_index['external_iopub_original']
    check(ext['path'], ext)
    h.add(P['gpu_unknown'] + '/external_original/IOPUB_INFO_V3.tool.json', ext['path'])
    require(load(recovery / 'RECOVERY_REVIEW.json')['state'] == 'unknown',
            'original UNKNOWN not relabelled stopped or absent')

    design = B / 'runtime_hia_owned_unknown_retirement_design_v1'
    dh = load(design / 'HANDOFF.json')
    require(dh['status'] == 'DESIGN_ONLY_NOT_DEPLOYABLE' and dh['new_remote_requests'] == 0
            and dh['ledger_writes'] == 0 and dh['SDK_calls'] == 0,
            'UNKNOWN retirement is undeployed design only')
    verify_source_manifest(design, count=5)
    h.directory(P['unknown_design'], design)
    peer(P['gpu_peer_v2'], 'repo_audit_gpu_owned_encoder_peer_v2', expected_status='HOLD')
    peer(P['gpu_peer_v3'], 'repo_audit_gpu_owned_encoder_peer_v3',
         expected_status='SOURCE_DELTA_ACCEPTED_FOR_PURE13_ONLY')

    n7 = B / 'ndu_modal4_prospective_evaluator_v2'
    nh = load(n7 / 'HANDOFF.json')
    check(n7 / 'PUBLICATION_FILES.json', nh['publication_files'])
    check(n7 / 'frozen_source/SOURCE_MANIFEST.json', nh['source_manifest'])
    check(n7 / 'execution/EXECUTOR_MANIFEST.json', nh['executor_manifest'])
    require(nh['unchanged_dependencies']['GPU_V3_source_manifest'] == gh['source_manifest']['sha256'],
            'N7 is pinned to formal GPU V3')
    require(nh['actual_model_freeze_identity'] == review['model_freeze_identity'],
            'N7 binds actual exported checkpoint')
    require(nh['new_window_selection'] == 0 and nh['new_GPU_model_native_LP_or_encoder_calls'] == 0
            and nh['new_candidate_imports_or_functions'] == 0 and nh['new_scientific_success_claim'] is False,
            'N7 source-only remains zero scientific execution')
    verify_source_manifest(n7 / 'frozen_source', count=177)
    verify_source_manifest(n7 / 'execution', name='EXECUTOR_MANIFEST.json', count=3)
    indexed(P['n7_source'], n7, 'PUBLICATION_FILES.json', expected_count=218, extras=('HANDOFF.json',))
    require(sum(path.startswith(P['n7_source'] + '/') for path in h.mapping) == 220,
            'N7 exact 218 members plus publication index and handoff only')

    for name in ('build_stage471.py', 'build_stage462.py', 'publication_finalize.py',
                 'verify_checkpoint_export471.py', 'save_checkpoint_chunk471.py',
                 'prepare_modal4_export470.py', 'prepare_checkpoint_transport_source471.py',
                 'checkpoint_transport_base64_codec471.js'):
        h.add(P['verification'] + '/' + name, B / name)
    require(not any(PRIVATE_NAME in path for path in h.mapping), 'final mapping excludes private upload body')
    require(not any('root_checkpoint_desktop_transport_actual_v1' in row['local'] for row in h.mapping.values()),
            'final mapping excludes still-active desktop transport')
    return prior


def make_ledger(prior, now):
    ledger = load(prior['files'][BASE + 'RESEARCH_BLOCKERS_20261225.json']['local'])
    ledger.update(
        schema='hepta.output-portfolio.research-blockers.v53', recorded_at_utc=now,
        research_head=prior['commit'], source_observation_commit=prior['commit'],
        all_original_blockers_closed=False, twenty_hours_continuous_research_claimed=False,
        scheduled_continuation_tasks_created=0,
        previous_ledger={'commit': prior['commit'], 'path': BASE + 'RESEARCH_BLOCKERS_20261225.json'},
    )
    changes = {
        'true_four_modality_control_hamiltonian_and_allocation': (
            'B2_checkpoint_export_actual_full_review_closed_fixed_table_control_limits_quantified',
            'Checkpoint exporter normal1a2b742e59a-d253-3d4b6 succeeded0 complete70/0. Root verified all39 ZIP members and58 arrays, exact freeze a43b7cbc. Global-KL 11 saved returns/60 checks and robust interval six-case qualification do not solve whole-network optimization. Even optimistic per-context16-mask oracle after the existing critic price remains below shared global mask9 by about0.000106174736 on the two development rows.',
            ['checkpoint_actual', 'global_kl', 'global_kl_peer', 'robust_kl', 'static_oracle']),
        'unseen_quality_and_foundation_scale': (
            'actual_checkpoint_frozen_windows_source_installed_N7_source_closed_GPU_environment_pending',
            'Four fixed arms exported before new selection; shared-static and development-selected intentionally duplicate mask9. Seven videos are two participant clusters P17/P37, not seven independent participants. Windows source-only actual preparation16AST/448checks and N7 exact218-member publication set are complete. No new windows,28 GPU encoder pairs or N7 scientific evaluation yet. Whole annotation exposure/unknown history remain disclosed.',
            ['checkpoint_actual', 'windows_install', 'n7_source', 'gpu_v3', 'gpu_peer_v3']),
        'risk_advantage_critic': (
            'fixed_action_global_and_robust_KL_derived_saved_static_menu_cost_limit_verified_visible_error_coverage_open',
            'Global CE/KL reduction is conditional on fixed action values, fees and context law. Robust interval guarantee requires actual simultaneous coverage and realizable policy; current pure qualification supplies neither. A label-side16-mask oracle cannot be deployed as a visible critic, and its paid two-row aggregate upper bound is already negative against best global static.',
            ['global_kl', 'global_kl_peer', 'robust_kl', 'static_oracle']),
    }
    for row in ledger['items']:
        if row['id'] in changes:
            status, message, keys = changes[row['id']]
            row['status'] = status
            row['observed'] += '\nStage471: ' + message
            row['evidence'] = list(dict.fromkeys(row.get('evidence', []) + [P[k] for k in keys]))
    ledger['current_source_and_agent_observations'] = {
        'checkpoint': 'Actual exporter, original full gzip/ZIP and58 arrays verified; no new model or target calls.',
        'prospective': 'Exact N7 source set and frozen four arms published; windows/GPU28/N7 actual are pending.',
        'development_scope': 'P18_08/P31_06 development is separate from prospective P17/P37; no population or never-exposed-label claim.',
        'cloud': 'Formal GPU V3 source/peer accepts pure13 preparation only. Original owned metadata job UNKNOWN remains active under the existing gate. No actual ten-source encoder lock or scientific run.',
        'unknown_retirement': 'Design-only finite-state checks; no runtime retirement, unassign, ledger mutation or new allocation.',
        'control_theory': 'Fixed-payoff global/robust KL and paid16-menu oracle; conditional real proofs are separate from floating diagnostics and whole-model NDU.',
        'active_desktop_transport_included': False,
        'main_and_HIA_refs_changed': False,
        'private_target_bodies_published': False,
        'all_original_blockers_closed': False,
    }
    return ledger


def preflight():
    prior = collect()
    for name in ('build_stage471.py', 'publication_finalize.py', 'build_stage462.py'):
        tree = ast.parse((B / name).read_text(), filename=name)
        compile(tree, name, 'exec')
    progress = h.pin((B / 'PROGRESS_471_ZH.md').read_bytes())
    by_prefix = {
        key: {'files': sum(p.startswith(prefix + '/') for p in h.mapping),
              'bytes': sum(v['bytes'] for p, v in h.mapping.items() if p.startswith(prefix + '/')),
              'git_tree_sha': h.subtree(prefix)}
        for key, prefix in P.items()
    }
    report = {
        'schema': 'hepta.stage471.local-publication-preflight.v1', 'passed': True,
        'parent': prior['commit'], 'parent_tree': prior['tree'],
        'artifact_files': len(h.mapping), 'artifact_bytes': sum(v['bytes'] for v in h.mapping.values()),
        'expected_final_file_count_after_ledger_and_progress': len(h.mapping) + 2,
        'prefixes': P, 'subtrees': by_prefix,
        'files': h.mapping, 'progress': progress,
        'checks_passed': len(CHECKS), 'checks': CHECKS,
        'scope': {'Git_calls': 0, 'scientific_STARTs': 0, 'candidate_imports': 0,
                  'new_target_or_media_reads': 0, 'PUBLICATION_STATE_created': False,
                  'timestamp_created': False, 'active_desktop_transport_included': False,
                  'UPLOADS_private_body_included': False,
                  'all_original_blockers_closed': False, 'twenty_hours_claimed': False},
        'binary_extensions': ['.zip', '.gz', '.bin', '.zlib', '.f64le', '.f32', '.raw', '.npy', '.npz'],
        'root_next': 'Review this mapping and progress; write TIME.json; root alone runs --freeze and publishes Git.',
    }
    S.mkdir(exist_ok=True)
    out = S / 'LOCAL_PRECHECK.json'
    raw = h.enc(report)
    if out.exists() and out.read_bytes() != raw:
        raise FileExistsError('Preserve existing precheck; use a distinct reviewed revision')
    if not out.exists():
        out.write_bytes(raw)
    print(json.dumps({'passed': True, 'path': str(out), **h.pin(raw),
                      'artifact_files': len(h.mapping), 'final_files': len(h.mapping) + 2,
                      'checks': len(CHECKS), 'PUBLICATION_STATE_created': False}))


def freeze():
    """Root-only finalization; no clock call, no Git call, no scientific call."""
    require(not (S / 'PUBLICATION_STATE.json').exists(), 'no previous frozen Stage471 state')
    prior = collect()
    previous = load(S / 'LOCAL_PRECHECK.json')
    require(previous['passed'] is True and previous['parent'] == prior['commit'], 'preflight exact parent')
    require(previous['files'] == h.mapping, 'all references unchanged since preflight')
    require(previous['progress'] == h.pin((B / 'PROGRESS_471_ZH.md').read_bytes()),
            'progress unchanged since preflight')
    now = load(S / 'TIME.json')['recorded_at_utc']
    require(type(now) is str and bool(now), 'root supplied final timestamp')
    h.own(BASE + 'RESEARCH_BLOCKERS_20261225.json', h.enc(make_ledger(prior, now)))
    h.own(BASE + 'PROGRESS_471_ZH.md', (B / 'PROGRESS_471_ZH.md').read_bytes())
    finalize(471, prior, P, now)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--preflight', action='store_true', help='local read-only artifact checks; default')
    group.add_argument('--freeze', action='store_true', help='root only, requires actual TIME.json')
    args = parser.parse_args()
    freeze() if args.freeze else preflight()
