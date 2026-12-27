"""Stage471 V2 local preflight; root alone may finalize using --freeze.

Preserves the V1 preparation and N7 HOLD; adds the representation repair and
actual pure ABI evidence. No Git, candidate, model, target or remote START.
"""
import argparse
import ast
from pathlib import Path
import build_stage471 as old

h = old.h
B, S, BASE = old.B, old.S, old.BASE
P = dict(old.P)
P.update({
    'n7_hold_peer': BASE + 'prospective_modal4_20261227/evaluator_peer_v2_hold',
    'n7_revision': BASE + 'prospective_modal4_20261227/evaluator_v2r1',
    'n7_revision_peer': BASE + 'prospective_modal4_20261227/evaluator_peer_v2r1',
    'preparation_v1_history': BASE + 'verification_stage471/preparation_v1_before_N7_HOLD',
    'verification_v2': BASE + 'verification_stage471/publication_v2',
})
NEW_SOURCE = '0ed9c9a501ba99170fb92fbc84375fb8197a59a52d22b21e193d6a92618758a3'
OLD_SOURCE = '735052e06ae5cb3217c2960542ff9998d340a84c74dfe051ff1143ff9d2c6b6d'
EXECUTOR = '1c156c943149982d9993ebcd9e45b5c04e21b593f470d634bdff9055d27d6505'
KNOWN_BLOB = '2d3b583d35629319aff845af71aa3769e6c69aed'
HISTORY_PINS = {
    'build_stage471.py': (23630, '014adba1383ffc42c1df1b019ecd2daa8cd5cef0a8b1e96a712df99aa38246fe'),
    'PROGRESS_471_ZH.md': (7851, '524afa1499698d194c77d593a09684e06703dd6575ed2ea74850864305a4a3aa'),
    'root_stage471/LOCAL_PRECHECK.json': (707821, 'db8c33ef4c0cfbff5aca0281e86dd965daf5ecb981004a858e25523846ef78a5'),
    'root_stage471/LOCAL_PREPARATION_HANDOFF.json': (6336, 'a275315498a6c0acec63ba76a3ba84fdb8cb2b4ee279410f2fa0ab13128a3888'),
    'root_stage471/PREFLIGHT_ATTEMPT_01.json': (591, '0d4c2effa2024b960992c6162bd427be7223be11c9af44ebbd38cda6752721cc'),
    'root_stage471/PREFLIGHT_ATTEMPT_01.stdout.original': (344, '83563070f688f9bf32bc2aad9410c811c77eec0b7e07f70f20d0733f1ac63560'),
    'root_stage471/PREFLIGHT_ATTEMPT_01.stderr.original': (0, 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'),
}


def require(condition, name):
    old.require(condition, name)


def add_peer(folder, prefix, *, hold):
    root = B / folder
    hand = old.load(root / 'HANDOFF.json')
    require(hand['source_manifest_sha256'] == (OLD_SOURCE if hold else NEW_SOURCE), 'peer exact source')
    require(hand['executor_manifest_sha256'] == EXECUTOR, 'peer unchanged executor identity')
    if hold:
        require(hand['status'] == 'HOLD' and hand['remaining_definite_issues'] == 1
                and hand['scientific_target_calls'] == 0, 'original V2 semantic HOLD is preserved')
        members = hand['members']
    else:
        require(hand['status'] == 'PASS_SOURCE_DELTA_NO_NEW_DEFINITE_BLOCKER'
                and hand['no_candidate_execution'] is True and hand['old_V2_HOLD_unchanged'] is True
                and hand['pure8_originals_verified'] is True, 'new peer exact scope/status, not full N7')
        review = old.load(root / 'INDEPENDENT_REVIEW.json')
        require(review['new_scientific_STARTs'] == 0 and review['new_targets_media_F32_reads'] == 0
                and review['candidate_imports_or_calls'] == 0 and review['pure8_replayed_by_peer'] is False,
                'peer saved-only algebra/identity, no repeated candidate qualification')
        members = hand['files']
    for name, expected in members.items():
        path = root / old.safe_relative(name)
        require(Path(expected['path']).resolve() == path.resolve(), 'peer exact member locator: ' + name)
        old.check(path, expected)
        h.add(prefix + '/' + name, path)
    h.add(prefix + '/HANDOFF.json', root / 'HANDOFF.json')
    return hand


def collect():
    prior = old.collect()
    original_mapping = dict(h.mapping)
    for name, (size, sha) in HISTORY_PINS.items():
        old.check(B / name, {'bytes': size, 'sha256': sha})
        if name != 'build_stage471.py':
            h.add(P['preparation_v1_history'] + '/' + Path(name).name, B / name)
    previous = old.load(S / 'LOCAL_PRECHECK.json')
    require(previous['parent'] == prior['commit'] and previous['scope']['scientific_STARTs'] == 0,
            'historical identity precheck did not execute N7')
    require(previous['files'] == original_mapping, 'all original Stage471 artifact references unchanged')
    add_peer('repo_audit_n7_evaluator_peer_v2', P['n7_hold_peer'], hold=True)
    add_peer('repo_audit_n7_evaluator_peer_v2r1', P['n7_revision_peer'], hold=False)
    root = B / 'ndu_modal4_prospective_evaluator_v2r1'
    hand = old.load(root / 'HANDOFF.json')
    require(hand['status'] == 'SOURCE_ONLY_DELTA_REVIEWED_FEE_ABI_PURE8_PASS', 'source plus narrow ABI final status')
    require(hand['source_manifest']['sha256'] == NEW_SOURCE and hand['executor_manifest']['sha256'] == EXECUTOR,
            'new source and unchanged executor manifest')
    require(hand['new_N7_scientific_STARTs'] == 0 and hand['full_N7_success_claim'] is False,
            'no new N7 science or full qualification claim')
    require(hand['old_V2_status'] == 'HOLD' and hand['old_V2_source_manifest_sha256'] == OLD_SOURCE,
            'revision does not relabel original V2')
    require(hand['changed_source_members'] == ['PLAN.json', 'source/n7_contract.py', 'source/n7_score.py']
            and hand['other_source_members_byte_identical'] == 174, 'exact three source changes;174 preserved')
    old.check(root / 'frozen_source/SOURCE_MANIFEST.json', hand['source_manifest'])
    old.check(root / 'execution/EXECUTOR_MANIFEST.json', hand['executor_manifest'])
    old.verify_source_manifest(root / 'frozen_source', count=177)
    old.verify_source_manifest(root / 'execution', name='EXECUTOR_MANIFEST.json', count=3)
    static = old.load(root / 'STATIC_SOURCE_REPORT.json')
    require(len(static['python_AST_and_compile_only']) == 128
            and static['candidate_imports_or_calls_by_source_preparation'] == 0, '128 AST-only/no candidate import')
    proc = old.load(root / 'source_preparation_v1/PROCESS.json')
    require(proc['exit_code'] == 0 and proc['error'] is None and proc['source_unchanged'] is True,
            'actual source preparation complete exit0')
    for name in ('request', 'stdout', 'stderr', 'builder_after'):
        old.check(proc[name]['path'], proc[name])
    pure = old.load(root / 'pure_abi/first_regression_v1/RESULT.json')
    proc = old.load(root / 'pure_abi/PROCESS.json')
    require(proc['exit_code'] == 0 and pure['passed'] is True and pure['completed_cases'] == 8,
            'one actual eight-case fee ABI regression passed')
    require(pure['actual_full_N7_pass_claim'] is False and pure['new_scientific_calls'] == 0
            and pure['pure_calls_scope']['candidate_module_imports'] == 0
            and pure['pure_calls_scope']['arrays_constructed'] == 0, 'pure representation scope, not full N7')
    require(pure['packet_admission_and_array_projection_branches_not_qualified'] is True,
            'synthetic count-carrier and array-scope limits retained')
    for name in ('request', 'stdout', 'stderr', 'source_after'):
        old.check(proc[name]['path'], proc[name])
    old.check(root / 'PUBLICATION_FILES.json', hand['publication_files'])
    old.indexed(P['n7_revision'], root, 'PUBLICATION_FILES.json',
                expected_count=hand['publication_member_count'], extras=('HANDOFF.json',))
    require(hand['peer_review']['sha256'] == h.pin((B / 'repo_audit_n7_evaluator_peer_v2r1/HANDOFF.json').read_bytes())['sha256'],
            'new handoff pins exact independent delta peer')
    blob_path = S / 'CHECKPOINT_BLOB_CREATE.tool.json'
    blob = old.load(blob_path)
    require(blob.get('isError') is False and blob['structuredContent']['sha'] == KNOWN_BLOB,
            'root actual checkpoint blob create original')
    require(h.mapping[P['checkpoint_actual'] + '/full_archive/EXPORT.original.zip.gz']['git_blob_sha'] == KNOWN_BLOB,
            'known blob exactly matches complete local gzip Git identity')
    for name, path in (('build_stage471_v2.py', B / 'build_stage471_v2.py'),
        ('PROGRESS_471_V2_ZH.md', B / 'PROGRESS_471_V2_ZH.md'), ('CHECKPOINT_BLOB_CREATE.tool.json', blob_path)):
        h.add(P['verification_v2'] + '/' + name, path)
    require(not any(old.PRIVATE_NAME in path for path in h.mapping), 'V2 private upload body excluded')
    require(not any('root_checkpoint_desktop_transport_actual_v1' in x['local'] for x in h.mapping.values()),
            'V2 active desktop transport excluded')
    return prior


def make_ledger(prior, now):
    ledger = old.make_ledger(prior, now)
    for row in ledger['items']:
        if row['id'] == 'unseen_quality_and_foundation_scale':
            row['status'] = 'N7_V2_HOLD_retained_V2R1_fee_ABI_repaired_pure8_pass_full_prospective_pending'
            row['observed'] += (
                '\nStage471 V2: original N7 MF735052e0 remains HOLD: raw Fraction fees reached plain JSON digest. '
                'Independent MF0ed9c9a5 applies the original producer public projection; only score logic and '
                'profile/root/key metadata differ.174 other source members and all3 executors are byte-identical. '
                'One eight-case fee ABI regression and128 AST-only source preparation passed. '
                'Synthetic count-only packet fixtures do not certify real packet admission or full N7. '
                'GPU/window/28 pairs/G/R/T/S actual gates remain separate; no new science or target calls.')
            row['evidence'] = list(dict.fromkeys(row['evidence'] + [P['n7_hold_peer'], P['n7_revision'],
                P['n7_revision_peer'], P['preparation_v1_history']]))
    observations = ledger['current_source_and_agent_observations']
    observations['prospective'] = (
        'Original N7 V2 is semantic HOLD. V2R1 fee public projection has pure8 ABI/source delta review only. '
        'Actual seven-window/GPU28/N7 evaluation remains unexecuted; no new backend implied.')
    observations['publication_preparation'] = (
        'V1 builder/progress/precheck preserved before discovery. V2 adds HOLD, minimal repair and actual '
        'ABI originals. Complete gzip Git blob already exists. Root alone writes final state/ref.')
    return ledger


def preflight():
    prior = collect()
    for name in ('build_stage471_v2.py', 'build_stage471.py', 'publication_finalize.py', 'build_stage462.py'):
        compile(ast.parse((B / name).read_bytes(), filename=name), name, 'exec', dont_inherit=True)
    report = {
        'schema': 'hepta.stage471.local-publication-preflight.v2', 'passed': True,
        'parent': prior['commit'], 'parent_tree': prior['tree'],
        'artifact_files': len(h.mapping), 'artifact_bytes': sum(x['bytes'] for x in h.mapping.values()),
        'expected_final_file_count_after_ledger_and_progress': len(h.mapping) + 2,
        'prefixes': P, 'subtrees': {key: {
            'files': sum(path.startswith(prefix + '/') for path in h.mapping),
            'bytes': sum(row['bytes'] for path, row in h.mapping.items() if path.startswith(prefix + '/')),
            'git_tree_sha': h.subtree(prefix)} for key, prefix in P.items()},
        'files': h.mapping, 'progress': h.pin((B / 'PROGRESS_471_V2_ZH.md').read_bytes()),
        'checks_passed': len(old.CHECKS), 'checks': old.CHECKS,
        'old_N7_source_HOLD': OLD_SOURCE, 'new_N7_source': NEW_SOURCE,
        'known_checkpoint_blob': KNOWN_BLOB, 'known_extra': [KNOWN_BLOB],
        'old_precheck_and_progress_unchanged': True,
        'scope': {'Git_calls': 0, 'scientific_STARTs': 0, 'candidate_imports': 0,
            'new_target_or_media_reads': 0, 'PUBLICATION_STATE_created': False, 'timestamp_created': False,
            'active_desktop_transport_included': False, 'UPLOADS_private_body_included': False,
            'all_original_blockers_closed': False, 'twenty_hours_claimed': False},
        'binary_extensions': ['.zip', '.gz', '.bin', '.zlib', '.f64le', '.f32', '.raw', '.npy', '.npz'],
        'root_next': 'Review V2 mapping;root supplies TIME.json and alone runs build_stage471_v2.py --freeze then Git.',
    }
    raw = h.enc(report)
    path = S / 'LOCAL_PRECHECK_V2.json'
    with path.open('xb') as stream:
        stream.write(raw)
    if path.read_bytes() != raw:
        raise OSError('Complete V2 precheck readback')
    print(old.json.dumps({'passed': True, 'path': str(path), **h.pin(raw),
        'artifact_files': len(h.mapping), 'final_files': len(h.mapping) + 2,
        'checks': len(old.CHECKS), 'PUBLICATION_STATE_created': False}, sort_keys=True))


def freeze():
    """Root-only finalization; this agent does not invoke it."""
    require(not (S / 'PUBLICATION_STATE.json').exists(), 'no previous frozen Stage471 state')
    prior = collect()
    previous = old.load(S / 'LOCAL_PRECHECK_V2.json')
    require(previous['passed'] is True and previous['parent'] == prior['commit'], 'V2 preflight exact parent')
    require(previous['files'] == h.mapping, 'all V2 references unchanged since preflight')
    require(previous['progress'] == h.pin((B / 'PROGRESS_471_V2_ZH.md').read_bytes()), 'V2 progress unchanged')
    now = old.load(S / 'TIME.json')['recorded_at_utc']
    require(type(now) is str and bool(now), 'root supplied final timestamp')
    h.own(BASE + 'RESEARCH_BLOCKERS_20261225.json', h.enc(make_ledger(prior, now)))
    h.own(BASE + 'PROGRESS_471_ZH.md', (B / 'PROGRESS_471_V2_ZH.md').read_bytes())
    old.finalize(471, prior, P, now, known_extra=(KNOWN_BLOB,))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument('--preflight', action='store_true')
    choice.add_argument('--freeze', action='store_true', help='root only after review; requires TIME.json')
    options = parser.parse_args()
    freeze() if options.freeze else preflight()
