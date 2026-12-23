"""Synthetic-only qualification for saved-byte content pairing.
No original bank, model, checkpoint, natural tree, or actual diagnostic is opened.
"""
import argparse
import copy
from fractions import Fraction as F
import os
from pathlib import Path
import sys
import time
import traceback

sys.dont_write_bytecode = True
from pairing_inputs import (ROOT, FILES, CHECKPOINTS, CONTEXTS, MODES, canonical,
    enable_helpers, guard_output, identity, need, parse, read_original,
    select_training_targets, source_snapshot)
from pairing_scores import (ScoreCache, joint_content, matrix_statistics, pair,
    score_checkpoint, validate_leaves, weighted_contents, KNOWN_MODES)
from run_content_pairing import Store

EXPECTED_REJECTIONS = (
    'invalid_total', 'bool_mass', 'bool_payload_index', 'wrong_payload_modes',
    'train_slot_is_eval', 'eval_slot_is_train', 'output_inside_original',
    'output_inside_source', 'cached_identity_mutation', 'untracked_file_finalize',
    'fsync_failure_write', 'unconfirmed_finalize', 'quality_failure_prefix',
    'incomplete_cache_success_gate', 'checkpoint_failure_prefix',
)


def put(root, name, raw, cap=4 * 1024**2):
    need(type(raw) is bytes and len(raw) <= cap, 'Bounded full synthetic evidence')
    need(type(name) is str and not name.startswith('/') and '\\' not in name
         and all(part not in ('', '.', '..') for part in name.split('/')),
         'Canonical synthetic evidence path')
    path = root / name
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    need(path.parent.resolve() == path.parent, 'No evidence parent symlink')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        need(stream.write(raw) == len(raw), 'Complete original synthetic evidence')
        stream.flush()
        os.fsync(stream.fileno())
    return dict(name=name, **identity(raw))


def execute(args):
    os.umask(0o077)
    started = time.monotonic_ns()
    words, before, protocol = source_snapshot(args.source_manifest_sha256)
    output = guard_output(args.output, [ROOT])
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    cases, rejected, unexpected = [], [], []
    for name, raw in words.items():
        put(output, 'source/' + name, raw, 262144)
    put(output, 'SOURCE_IDENTITIES_BEFORE.json', canonical(before))
    need(tuple(protocol['synthetic_expected_rejections']) == EXPECTED_REJECTIONS,
         'Prospectively fixed complete rejection list')

    def case(name, inputs, observed):
        need(name in protocol['synthetic_cases'] and name not in [v['id'] for v in cases],
             'Fixed unique synthetic case')
        put(output, 'cases/' + name + '.json',
            canonical({'id': name, 'inputs': inputs, 'observed': observed, 'passed': True}))
        cases.append({'id': name, 'passed': True})

    def reject(name, inputs, function, exception=ValueError):
        need(name in EXPECTED_REJECTIONS and name not in rejected, 'Fixed unique expected rejection')
        put(output, 'rejections/' + name + '.input.json', canonical(inputs))
        try:
            function()
        except exception:
            put(output, 'rejections/' + name + '.stderr.original.txt',
                traceback.format_exc().encode(), 1048576)
            rejected.append(name)
        else:
            raise AssertionError('Required rejection did not happen: ' + name)

    try:
        for name, matrix, expected in (
            ('hand_positive_pairing_gap', [[F(1), F(0)], [F(0), F(1)]], F(1)),
            ('identical_rows_zero_gap_with_nonconstant_targets',
             [[F(1), F(0)], [F(1), F(0)]], F(0)),
            ('different_rows_zero_gap_counterexample',
             [[F(0), F(1, 2)], [F(1, 2), F(1)]], F(0)),
            ('negative_pairing_gap_retained', [[F(0), F(1)], [F(1), F(0)]], F(-1)),
        ):
            got = matrix_statistics(matrix)
            need(got['Delta'] == pair(expected), 'Independent hand pairing gap')
            if name == 'identical_rows_zero_gap_with_nonconstant_targets':
                need(got['all_rows_identical_across_inputs']
                     and got['each_row_constant_across_targets'] == [False, False],
                     'Two row predicates remain distinct')
            if name == 'different_rows_zero_gap_counterexample':
                need(not got['all_rows_identical_across_inputs'], 'Zero gap does not imply equal rows')
            case(name, [[pair(v) for v in row] for row in matrix], got)

        vectors = [(F(1), F(0), F(1), F(1)), (F(0), F(1), F(1), F(1))]
        got = weighted_contents([1, 1], vectors, 2)
        wrong = joint_content(tuple((vectors[0][m] + vectors[1][m]) / 2 for m in range(4)))
        need(got[-1] == F(3, 8) and wrong == F(5, 8), 'Min before expectation hand calculation')
        case('leaf_min_before_expectation', {'counts': [1, 1],
             'modal_scores': [[pair(v) for v in row] for row in vectors]},
             {'correct': pair(got[-1]), 'wrong_min_after_mean': pair(wrong)})
        got = weighted_contents([1023, 1], [(F(1),) * 4, (F(0),) * 4])
        need(got == (F(1023, 1024),) * 5, 'Original integer mass is not uniform source averaging')
        case('nonuniform_integer_mass_preserved', {'counts': [1023, 1]},
             {'exact_metrics': [pair(v) for v in got]})

        leaves = [{'count': 2, 'payload_ids': [0, 1, 2, 3]},
                  {'count': 2, 'payload_ids': [0, 1, 2, 3]}]
        validate_leaves(leaves, [0, 1, 2, 3], expected_count=2, total=4)
        for name, field, value in (
            ('invalid_total', 'count', 3), ('bool_mass', 'count', True),
            ('bool_payload_index', 'payload_ids', [True, 1, 2, 3]),
            ('wrong_payload_modes', 'payload_ids', [1, 0, 2, 3]),
        ):
            bad = copy.deepcopy(leaves)
            bad[0][field] = value
            reject(name, bad, lambda bad=bad: validate_leaves(bad, [0, 1, 2, 3], 2, 4))
        case('invalid_mass_bool_and_payload_indices_rejected', leaves,
             {'expected_rejections': list(EXPECTED_REJECTIONS[:4])})

        packets, expected = [], {}
        for index in range(16):
            targets = []
            for mode in range(4):
                name = 'synthetic/%02d/target%d.bin' % (index, mode)
                descriptor = {'name': name, 'bytes': 1, 'sha256': '0' * 64}
                expected[name] = descriptor
                targets.append(descriptor)
            packets.append({'split': 'eval' if index < 8 else 'train', 'targets': targets})
        manifest = {'schema': 'epic16-neural-media-bank-v1', 'packets': packets}
        selected = select_training_targets(manifest, expected)
        need([v['context_index'] for v in selected] == list(CONTEXTS)
             and len({d['name'] for row in selected for d in row['targets']}) == 32,
             'Fixed train-only metadata selection without file access')
        for name, index, split in (('train_slot_is_eval', 8, 'eval'), ('eval_slot_is_train', 0, 'train')):
            bad = copy.deepcopy(manifest)
            bad['packets'][index]['split'] = split
            reject(name, bad, lambda bad=bad: select_training_targets(bad, expected))
        case('train_only_target_selection_rejects_eval', manifest,
             {'selected': selected, 'original_bank_opened': False})

        put(output, 'protected/original.bin', b'immutable synthetic original')
        original = output / 'protected' / 'original.bin'
        original_raw, original_id = read_original(original, 65536)
        reject('output_inside_original', {'relative': 'protected/forbidden'},
               lambda: guard_output(output / 'protected' / 'forbidden', [original]))
        reject('output_inside_source', {'relative_to_source': 'forbidden_synthetic_output'},
               lambda: guard_output(ROOT / 'forbidden_synthetic_output', [ROOT]))
        need(not (output / 'protected' / 'forbidden').exists()
             and not (ROOT / 'forbidden_synthetic_output').exists()
             and read_original(original, 65536) == (original_raw, original_id),
             'Overlap rejected before any mkdir and original unchanged')
        case('output_overlap_rejected_before_mkdir', {'source_and_original_scopes': True},
             {'new_forbidden_paths': 0, 'original_unchanged': True})

        _bank_api, _bundle_api, codec = enable_helpers()
        target_raw = [b'a', b'b'] * 4
        targets = [tuple(codec.decode(0, raw) for _ in range(4)) for raw in target_raw]
        target_ids = [[identity(raw)['sha256']] * 4 for raw in target_raw]
        raw_objects = {}

        def payload(raw):
            digest = identity(raw)['sha256']
            name = 'objects/0/' + digest + '.txt'
            raw_objects[name] = raw
            decoded = codec.decode(0, raw)
            return {'mode': 'text', 'original_file': {'name': name, **identity(raw)},
                    'bytes': len(raw), 'sha256': digest,
                    'decoded_valid': decoded[0], 'decode_status': decoded[2]}

        def original_read(name, cap):
            raw = raw_objects[name]
            need(len(raw) <= cap, 'Synthetic original file bound')
            return raw

        first = payload(b'a')
        cache = ScoreCache(original_read, codec, targets, target_ids)
        key, values = cache.get(0, first)
        key2, values2 = cache.get(0, first)
        need(key == key2 and values == values2 == tuple(F(1 if j % 2 == 0 else 0) for j in range(8)),
             'Pinned codec exact text score and identical object reuse')
        complete_cache = cache.record()
        need(complete_cache['decode_attempts'] == 1
             and complete_cache['quality_attempts'] == 8
             and complete_cache['accounted_occurrences'] == 2, 'Cached decoding preserves both occurrences')
        bad = copy.deepcopy(first)
        bad['original_file']['bytes'] += 1
        reject('cached_identity_mutation', bad, lambda: cache.get(0, bad))
        case('cache_exact_identity_and_text_quality', first,
             {'complete_cache_before_rejected_mutation': complete_cache,
              'rejected_mutation_snapshot': cache.record(require_complete=False)})

        untracked = Store(output / 'io_untracked', [ROOT])
        untracked.write('tracked.bin', b'tracked')
        put(untracked.root, 'unexpected.bin', b'not registered with Store')
        reject('untracked_file_finalize', {'extra_file': True}, lambda: untracked.finish(True))
        unconfirmed = Store(output / 'io_unconfirmed', [ROOT])

        def fail_fsync_once():
            original_fsync = os.fsync
            def injected(_descriptor):
                raise OSError('synthetic fsync failure after complete byte write')
            os.fsync = injected
            try:
                unconfirmed.write('complete_bytes_unconfirmed.bin', b'full original failure prefix')
            finally:
                os.fsync = original_fsync

        reject('fsync_failure_write', {'controlled_injection': 'os.fsync'},
               fail_fsync_once, OSError)
        reject('unconfirmed_finalize', {'durability_confirmed': False},
               lambda: unconfirmed.finish(True))
        case('complete_output_namespace_and_late_failure_cannot_pass',
             {'files_are_synthetic': True},
             {'untracked': untracked.inventory(), 'unconfirmed': unconfirmed.inventory()})

        class InjectedQuality:
            def __init__(self):
                self.calls = 0
            def decode(self, mode, raw):
                return codec.decode(mode, raw)
            def quality(self, mode, decoded, target):
                if decoded[1] == tuple(b'c'):
                    self.calls += 1
                    if self.calls == 4:
                        raise ValueError('synthetic fourth-target quality failure')
                return codec.quality(mode, decoded, target)

        incomplete = ScoreCache(original_read, InjectedQuality(), targets, target_ids)
        incomplete.get(0, first)
        second = payload(b'c')
        reject('quality_failure_prefix', second, lambda: incomplete.get(0, second))
        snapshot = incomplete.record(require_complete=False)
        need(snapshot['complete_accounting'] is False and snapshot['accounted_occurrences'] == 1
             and snapshot['payload_occurrences'] == 2 and len(snapshot['rows']) == 1
             and len(snapshot['partial_rows']) == 1 and len(snapshot['incomplete_attempts']) == 1
             and next(iter(snapshot['partial_rows'].values()))['completed_targets'] == 3,
             'Completed first object and three second-object exact scores survive exception')
        reject('incomplete_cache_success_gate', snapshot, lambda: incomplete.record())

        slot = CHECKPOINTS[0]
        synthetic_tree = {
            'schema': 'natural-phase-complete-actual-tree-v1',
            'original_schema': 'neural-media-actual-tree-v1', 'payloads_fully_saved': True,
            'context_index': 8, 'target_sha256': ['0' * 64] * 4, 'integer_total': 1024,
            'actual_head_outputs': 76, 'actual_byte_decodes': 76, 'policy_calls': 9,
            'leaf_scores': 73, 'rng_calls': 0,
            'payloads': [{'mode': MODES[m], 'quality': ['1', '1']} for m in KNOWN_MODES],
            'policy_nodes': [{} for _ in range(9)],
            'leaves': [{'count': 952 if i == 0 else 1, 'payload_ids': [0, 1, 2, 3],
                        'quality': ['1', '1'], 'depth': 0, 'path': []} for i in range(73)],
        }
        tree_raw = canonical(synthetic_tree)
        evaluation = {'checkpoint_sha256': '0' * 64, 'prefix': slot[1],
                      'context_indices': list(CONTEXTS),
                      'tree_sha256': [identity(tree_raw)['sha256']] * 8}

        class FixtureBundle:
            files = {'checkpoints/initial.f32le': {'name': 'checkpoints/initial.f32le',
                                                 'bytes': 0, 'sha256': '0' * 64}}
            def read(self, name, cap):
                raw = canonical(evaluation) if name.startswith('evaluations/') else tree_raw
                need(len(raw) <= cap, 'Fixture read bound')
                return raw

        class FixtureInputs:
            bundle = FixtureBundle()
            target_ids = [['0' * 64] * 4 for _ in range(8)]

        fixture_inputs = FixtureInputs()
        fixture_inputs.codec = codec

        class FailingFixtureCache:
            def __init__(self):
                self.calls = 0
            def get(self, mode, record):
                self.calls += 1
                if self.calls == 3:
                    raise ValueError('synthetic failure after two complete payload scores')
                return 'fixture:%d' % self.calls, (F(1),) * 8

        partial_store = Store(output / 'checkpoint_prefix_fixture', [ROOT])
        reject('checkpoint_failure_prefix', synthetic_tree,
               lambda: score_checkpoint(fixture_inputs, slot, FailingFixtureCache(), partial_store))
        prefix_raw, _ = read_original(partial_store.root / 'failure_prefix/initial.private.json', 4 * 1024**2)
        prefix = parse(prefix_raw)
        need(prefix['complete'] is False and len(prefix['current_tree']['payload_diagonal_checks']) == 2
             and prefix['current_tree']['active_payload_index'] == 2
             and prefix['completed_tree_ledgers'] == [],
             'Complete original fixture tree and computed two-payload prefix preserved')
        case('partial_cache_and_checkpoint_failure_prefix_preserved',
             {'no_original_tree_or_target_used': True},
             {'partial_score_cache': snapshot, 'checkpoint_prefix': prefix})
        need([row['id'] for row in cases] == protocol['synthetic_cases']
             and tuple(rejected) == EXPECTED_REJECTIONS, 'Complete prospective synthetic case/rejection order')
    except BaseException:
        trace = traceback.format_exc().encode()
        sys.stderr.buffer.write(trace)
        unexpected.append(put(output, 'UNEXPECTED_FAILURE.original.txt', trace, 8 * 1024**2))
    after, unchanged = {}, True
    for name in sorted(FILES | {'SOURCE_MANIFEST.json'}):
        try:
            raw, after[name] = read_original(ROOT / name, 262144)
            put(output, 'source_after/' + name, raw, 262144)
            unchanged = unchanged and raw == words[name] and after[name] == before[name]
        except BaseException:
            unchanged = False
            unexpected.append(put(output, 'SOURCE_FAILURE_%02d.original.txt' % len(unexpected),
                                  traceback.format_exc().encode(), 1048576))
    put(output, 'SOURCE_IDENTITIES_AFTER.json', canonical(after))
    summary = {'schema': 'saved-content-pairing-synthetic-qualification-v1',
               'passed': not unexpected and unchanged and len(cases) == len(protocol['synthetic_cases'])
                         and tuple(rejected) == EXPECTED_REJECTIONS,
               'source_manifest_sha256': args.source_manifest_sha256, 'cases': cases,
               'expected_rejections': rejected, 'all_source_bytes_and_stats_unchanged': unchanged,
               'unexpected_failure_files': unexpected, 'actual_diagnostic_CLI_integration_qualified': False,
               'actual_bank_tree_model_or_target_opened': False,
               'wall_nanoseconds_before_final_manifest': time.monotonic_ns() - started,
               'actual_outer_exit0_required': True}
    listing = {}
    for parent, children, files in os.walk(output, followlinks=False):
        need(all((Path(parent) / d).is_dir() and not (Path(parent) / d).is_symlink() for d in children),
             'Full bounded original qualification namespace')
        for name in files:
            path = Path(parent) / name
            raw, _ = read_original(path, 8 * 1024**2)
            listing[path.relative_to(output).as_posix()] = identity(raw)
            need(len(listing) <= 512 and sum(row['bytes'] for row in listing.values()) <= 32 * 1024**2,
                 'Complete synthetic original output budget')
    manifest_id = put(output, 'FILE_MANIFEST.json',
                      canonical({'schema': 'synthetic-original-files-v1', 'files': listing}))
    summary['file_manifest'] = manifest_id
    put(output, 'QUALIFICATION.json', canonical(summary))
    print(canonical(summary).decode(), end='')
    return 0 if summary['passed'] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--source-manifest-sha256', required=True)
    return execute(parser.parse_args())


if __name__ == '__main__':
    raise SystemExit(main())
