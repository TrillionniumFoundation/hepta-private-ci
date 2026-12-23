"""Fixed stdlib-only synthetic gate qualification; no natural input or ML execution."""
import argparse
from dataclasses import replace
from fractions import Fraction as F
import json
import os
from pathlib import Path
import sys
import time
import traceback

from proposal_adam_reference import reference_steps
from proposal_constraint_fixture import fixture
from proposal_constraints import (FixedSiteInvariantError, evaluate_batch, gate_joint,
                                  gate_supervised, select_first)
from proposal_sites import collect_text_sites, make_training_labels
from proposal_types import CONTEXTS, MARGIN, canonical, digest, require, strict_json

ROOT = Path(__file__).resolve().parent


def write(root, name, raw):
    path = root/name
    path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        require(stream.write(raw) == len(raw), 'Complete synthetic original write required')
        stream.flush()
        os.fsync(stream.fileno())


def rejected(function, error=ValueError):
    try:
        function()
    except error:
        return
    raise AssertionError('Invalid synthetic interface was accepted')


def checks(root, rows):
    def done(name):
        rows.append(dict(case=name, passed=True))
    def prepared(name, **kwargs):
        trees, interval, files = fixture(**kwargs)
        for number, raw in enumerate(trees):
            write(root, 'fixtures/'+name+'/tree_%02d.json' % number, raw)
        write(root, 'fixtures/'+name+'/interval.mock.json', canonical(interval))
        for key, raw in files.items():
            write(root, 'fixtures/'+name+'/'+key, raw)
        value = evaluate_batch(trees, interval, files.__getitem__, digest(name.encode()), prefix='actual/'+name)
        write(root, 'evaluations/'+name+'.json', canonical(value.as_dict()))
        return value, trees, interval, files
    baseline, trees, interval, files = prepared('initial')
    require(baseline.failure_mass == 1 and baseline.modal_means == (F(0), F(1), F(1), F(1))
            and baseline.joint_mean == F(3, 8) and baseline.fee_mean == F(1069, 4096)
            and baseline.reward_mean == F(467, 4096)
            and baseline.depth_masses == (F(3, 16), F(39, 256), F(169, 256)),
            'Hand-counted 584-leaf mixture differs')
    done('hand_584_leaf_8192_mass_modal_joint_fee_reward_and_depth_arithmetic')
    sites = collect_text_sites(trees, baseline.checkpoint_sha256)
    labels = make_training_labels(tuple(b'A' for _ in CONTEXTS))
    require(len(sites.sites) == 152 and sites.sites[0].payload_index == 0
            and [s.payload_index for s in sites.sites[1:3]] == [4, 13]
            and [s.payload_index for s in sites.sites[17:19]] == [68, 69], 'Independent 19-site order')
    require(len(canonical(sites.as_dict()))+len(canonical(labels.as_dict())) <= 65536
            and sites.as_dict()['targets_present'] is False, 'Separated bounded site/label namespace')
    write(root, 'sites/frozen_sites.json', canonical(sites.as_dict()))
    write(root, 'sites/labels.json', canonical(labels.as_dict()))
    done('all_152_target_free_sites_order_and_separate_labels_with_combined_reserve')
    complete, _, _, _ = prepared('complete', text=b'A', text_quality=F(1))
    require(complete.failure_mass == 0 and complete.joint_mean == 1, 'Complete synthetic law')
    first = replace(complete, prefix='actual/supervised_08', ce_lower=F(1, 10), ce_upper=F(1, 10))
    later = replace(complete, prefix='actual/supervised_32', checkpoint_sha256=digest(b'later'),
                    ce_lower=F(1, 5), ce_upper=F(1, 5))
    selection = select_first(baseline, ((8, first), (32, later)), 'supervised')
    require(selection.selected_step == 8 and selection.selected_checkpoint_sha256 == first.checkpoint_sha256,
            'Fixed first-pass must not choose the higher-value later candidate')
    write(root, 'decisions/first_pass.json', canonical(selection.as_dict()))
    done('supervised_first_pass_not_maximum_after_both_endpoints_exist')
    no = select_first(baseline, ((8, baseline), (32, baseline)), 'supervised')
    require(no.selected_step is None and no.status == 'capability_not_restored', 'No automatic extra proposal')
    done('none_pass_retains_initial_and_reports_capability_not_restored')
    edge = replace(first, ce_lower=MARGIN, ce_upper=MARGIN)
    above = replace(first, ce_lower=MARGIN+F(1, 1 << 64), ce_upper=MARGIN+F(1, 1 << 64))
    require(not gate_supervised(baseline, edge).accepted and gate_supervised(baseline, above).accepted,
            'Exact strict CE margin boundary')
    done('strict_ce_margin_equality_rejects_and_exact_positive_increment_accepts')
    failed = replace(first, failure_mass=F(1, 8192))
    require(not gate_supervised(baseline, failed).accepted, 'Any positive completion failure mass rejects')
    done('chance_budget_exact_zero_has_no_float_tolerance')
    weaker, _, _, _ = prepared('weaker', text=b'A', text_quality=F(1), nontext_quality=F(1, 2))
    weaker = replace(weaker, ce_lower=F(1, 2), ce_upper=F(1, 2))
    require(not gate_joint(first, weaker).accepted and 'modal_mean_regression' in gate_joint(first, weaker).reasons,
            'CE gain cannot override modal-mean constraint')
    joint = select_first(first, ((1, weaker), (2, later)), 'joint')
    require(joint.selected_step == 2, 'Joint selects first feasible fixed endpoint')
    done('joint_modal_regression_rejects_despite_ce_and_uses_second_fixed_endpoint')
    changed, _, _, _ = prepared('nontext_changed', text=b'A', text_quality=F(1), nontext_suffix=b'!')
    rejected(lambda: gate_supervised(baseline, changed), FixedSiteInvariantError)
    changed, _, _, _ = prepared('node_changed', text=b'A', text_quality=F(1), node_shift=1)
    rejected(lambda: gate_supervised(baseline, changed), FixedSiteInvariantError)
    done('nontext_and_public_state_byte_invariant_failures_abort_not_reject')
    for raw in (b'', b'x'*64, b'\xff'):
        rejected(lambda raw=raw: make_training_labels(tuple(raw for _ in CONTEXTS)))
    done('empty_overlength_and_nonutf8_training_labels_reject')
    rejected(lambda: collect_text_sites(tuple(reversed(trees)), baseline.checkpoint_sha256))
    different = replace(first, target_sha256=((digest(b'wrong-target'),)+first.target_sha256[0][1:],)+first.target_sha256[1:])
    rejected(lambda: gate_supervised(baseline, different))
    done('context_order_and_cross_candidate_target_identity_mismatch_reject')
    def mutated(name, mutate):
        record = strict_json(trees[0])
        mutate(record)
        raw = canonical(record)
        write(root, 'malformed/'+name+'.json', raw)
        rejected(lambda: evaluate_batch((raw,)+trees[1:], interval, files.__getitem__,
                                        baseline.checkpoint_sha256, prefix='actual/malformed'))
    mutated('policy_counts', lambda r: r['policy_nodes'][0].update(integer_counts=[3, 4, 3, 3, 3]))
    mutated('policy_probability', lambda r: r['policy_nodes'][0]['normalized_represented_probabilities'].__setitem__(0, ['1', '4']))
    done('represented_f32_largest_remainder_policy_is_recomputed')
    mutated('missing_leaf', lambda r: r['leaves'].pop())
    mutated('unknown_action', lambda r: r['leaves'][1]['path'].__setitem__(0, 5))
    mutated('wrong_budget', lambda r: r['leaves'][2].update(depth=3))
    done('complete_topology_unknown_action_and_budget_mismatch_reject')
    mutated('fee_twice', lambda r: r['leaves'][0].update(fee=['5', '16']))
    mutated('wrong_q32', lambda r: r['leaves'][0].update(reward_q32_raw=r['leaves'][0]['reward_q32_raw']+1))
    done('terminal_fee_once_and_nearest_even_q32_are_checked')
    invalid, _, _, _ = prepared('invalid_utf8', text=b'\xff')
    overlong, _, _, _ = prepared('missing_eos', text=b'A'*64)
    require(invalid.failure_mass == overlong.failure_mass == 1, 'Invalid actual text cannot count as complete')
    done('serialized_invalid_utf8_and_missing_eos_fail_completion')
    partial, _, _, _ = prepared('initial_empty_only', text=b'A', text_quality=F(1), initial_text=b'')
    require(partial.failure_mass == F(39, 64) and partial.failure_mass >= F(3, 16),
            'Hand no-text-action probability including STOP is 39/64')
    done('positive_root_stop_mass_and_all_nontext_paths_obstruct_hard_completion')
    rejected(lambda: replace(first, nontext_words=list(first.nontext_words)))
    rejected(lambda: replace(sites, sites=list(sites.sites)))
    rejected(lambda: replace(first, failure_mass=0.0))
    done('immutable_nested_tuples_and_exact_fraction_types_required')
    rejected(lambda: select_first(baseline, ((8, first),), 'supervised'))
    rejected(lambda: select_first(baseline, ((32, later), (8, first)), 'supervised'))
    rejected(lambda: select_first(first, ((True, later), (2, later)), 'joint'))
    done('missing_reordered_and_boolean_step_endpoints_reject')
    bad_files = dict(files)
    name = next(key for key in files if key.startswith('objects/1/'))
    bad_files[name] += b'changed'
    rejected(lambda: evaluate_batch(trees, interval, bad_files.__getitem__, baseline.checkpoint_sha256,
                                    prefix='actual/changed_bytes'))
    done('actual_payload_hash_length_authentication_rejects_mutated_bytes')
    for raw in (b'{"a":1,"a":2}', b'{"x":NaN}', b'{"x":1e999}'):
        rejected(lambda raw=raw: strict_json(raw))
    done('duplicate_and_nonfinite_json_reject')
    adam = reference_steps()
    require(len(adam) == 6 and adam[0]['parameters'] == (4.0, -4.0)
            and adam[0]['projected'] == (1, 1)
            and adam[2]['first'] != (0.0, 0.0), 'Independent scalar Adam projection and retained moments')
    write(root, 'scalar_adam_reference.json', canonical(adam))
    done('stdlib_adam_reference_projects_first_step_and_retains_moments_on_zero_gradient')
    require(len(rows) == 20, 'All twenty prospective standard-library checks must complete')
    require(not any(name.split('.')[0] in {'torch', 'numpy', 'scipy', 'mpmath'} for name in sys.modules),
            'No ML or scientific numeric package may be imported')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--source-manifest-sha256', required=True)
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    output = args.output.absolute()
    require(output.resolve() == output and not output.exists() and not output.is_relative_to(ROOT),
            'New canonical external private qualification directory required')
    raw = (ROOT/'IMPLEMENTATION_SOURCE_MANIFEST.json').read_bytes()
    require(digest(raw) == args.source_manifest_sha256, 'Exact external candidate source identity required')
    source = strict_json(raw, 65536)
    words = {}
    for name, item in source['files'].items():
        body = (ROOT/name).read_bytes()
        require(item == dict(bytes=len(body), sha256=digest(body)), 'Complete stopped candidate source identity')
        words[name] = body
    output.mkdir(parents=True, mode=0o700)
    write(output, 'source/IMPLEMENTATION_SOURCE_MANIFEST.json', raw)
    for name, body in words.items():
        write(output, 'source/'+name, body)
    started, rows = time.monotonic(), []
    result = dict(schema='natural-proposal-stdlib-constraint-qualification-v1', passed=False,
        source_manifest_sha256=digest(raw), checks=rows, real_bank_or_outcomes_read=False,
        ML_imported=False, media_quality_interval_and_head_provenance_mocked=True,
        full_exact_rational_arithmetic_and_gate_and_site_interfaces_executed=True)
    try:
        checks(output, rows)
        for name, body in words.items():
            require((ROOT/name).read_bytes() == body, 'Candidate source changed during qualification')
        result['passed'] = True
    except BaseException as error:
        full = ''.join(traceback.TracebackException.from_exception(error, capture_locals=False,
            max_group_width=sys.maxsize, max_group_depth=sys.maxsize).format())
        write(output, 'FAILURE_TRACEBACK.txt', full.encode())
        sys.stderr.write(full)
        result['error_type'] = type(error).__name__
    listing = {}
    for path in sorted(output.rglob('*')):
        require(not path.is_symlink(), 'No synthetic output symlink')
        if path.is_file():
            body = path.read_bytes()
            listing[path.relative_to(output).as_posix()] = dict(bytes=len(body), sha256=digest(body))
    require(len(listing) <= 512 and sum(x['bytes'] for x in listing.values()) <= 16*1024**2,
            'Bounded complete synthetic-original inventory')
    manifest = canonical(dict(files=listing))
    write(output, 'FILE_MANIFEST.json', manifest)
    result.update(completed_checks=len(rows), wall_seconds=time.monotonic()-started,
                  original_files=len(listing), original_bytes=sum(x['bytes'] for x in listing.values()),
                  file_manifest_sha256=digest(manifest))
    write(output, 'QUALIFICATION.json', canonical(result))
    print(json.dumps({key: result[key] for key in ('passed', 'completed_checks', 'wall_seconds')}, sort_keys=True))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
