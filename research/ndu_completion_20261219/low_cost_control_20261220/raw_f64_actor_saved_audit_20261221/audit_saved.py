"""Audit retained raw96 R2 records only; no model/native/original oracle execution."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
import sys
import time
import traceback

from audit_custody import (ARCHIVE, ARMS, COMMIT, COUNTS, FREEZE, PUBLICATION, SOURCE,
                           STATUSES, TREE, Custody, identity, snapshot)
from audit_math import inspect_call, prepared_profile


def dump(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write('\n')


class Checks:
    def __init__(self):
        self.count, self.context = 0, 'initial'

    def __call__(self, condition, message):
        self.count += 1
        if not condition:
            raise AssertionError(self.context + ': ' + message)


def build_check(bundle, location, target, built, frozen, check):
    check(built['build_api_calls'] == 2 and built['generated_code_executed'] is False
          and built['fixture_generation_executed'] is False, 'Two build API calls, no build-time native execution')
    compiler = built['compiler_before']
    check(compiler == built['compiler_after'] and compiler['head'] == COMMIT and compiler['tree'] == TREE
          and not compiler['git_status'], 'Fixed clean compiler snapshot')
    check(built['runtime']['declared'] == frozen['plan']['execution_environment']
          and built['linker_before'] == built['linker_after'] == frozen['identity']['tool/linker'],
          'ROG C2 runtime and linker remain fixed')
    bundle.bound(location + '/SOURCE_FREEZE.json', bundle.before[SOURCE + 'SOURCE_FREEZE.json'])
    for kind, name in (('core', 'vector.core.json'), ('object', 'vector.o'), ('shared', 'vector.so')):
        bundle.bound(location + '/' + name, built['artifacts'][kind])
    for kind in ('object', 'shared'):
        receipt = bundle.read(location + '/' + kind + '.receipt.json')
        check(receipt['ok'] is True and receipt['claims']['direct_machine_code'] is True
              and receipt['claims']['self_hosted'] is False and set(receipt['exports']) == {target['export']}
              and receipt['object_sha256'] == built['artifacts']['object']['sha256']
              and receipt['artifact_sha256'] == built['artifacts'][kind]['sha256'], 'Object/shared build receipt binding')


def verify_worker(bundle, location, target, worker, prepared, check):
    statuses, groups, clocks, case_ids = Counter(), Counter(), Counter(), set()
    count, expected_groups = 0, dict(anchors=3 if target['arm'] == 'blind' else 30,
        lane_boundaries=864, nonfinite=384, midpoints=12, tiny_normals=4, dense_dyadics=8,
        structure=3 if target['arm'] == 'blind' else 6, remaining=10,
        priority=7 if target['arm'] == 'blind' else 11, buffers=24 if target['kind'] == 'diagnostic' else 26)
    with gzip.open(bundle.root / location / 'calls.jsonl.gz', 'rt', encoding='utf-8') as stream:
        while True:
            first = stream.readline()
            if first == '':
                break
            second = stream.readline()
            check(second != '', 'Every attempted call has exactly one returned row')
            attempt, returned = json.loads(first), json.loads(second)
            count += 1
            check.context = target['id'] + ':call:' + str(count)
            case = attempt['case']
            check(attempt['phase'] == 'attempted' and returned['phase'] == 'returned'
                  and attempt['target_id'] == returned['target_id'] == target['id']
                  and attempt['ordinal'] == returned['ordinal'] == case['ordinal'] == count,
                  'Complete ordered attempted/returned pair')
            check(case['group'] in expected_groups and case['id'].startswith(case['group'] + ':')
                  and case['id'] not in case_ids, 'Prescribed group and unique saved case id')
            case_ids.add(case['id'])
            status, nanoseconds = inspect_call(attempt, returned, target, prepared, check)
            statuses[str(status)] += 1
            groups[case['group']] += 1
            clocks[str(status)] += nanoseconds
    check.context = target['id'] + ':summary'
    check(count == sum(expected_groups.values()) == worker['calls_attempted']
          == worker['calls_returned'] == worker['calls_verified'] and worker['trace_rows'] == 2 * count,
          'All expected calls and pairs are present')
    check(dict(groups) == worker['group_counts'] == worker['expected_group_counts'] == expected_groups
          and dict(statuses) == worker['status_counts'] == worker['expected_status_counts']
          and dict(clocks) == worker['ffi_wall_ns_by_status'], 'Independent saved-call rollups')
    macs = 288 * statuses['0'] if target['kind'] == 'actor' else 0
    check(worker['verified_actor_linear_macs'] == macs and worker['build_unchanged'] is True
          and all(worker[k] is False for k in ('training', 'model_inference', 'development_data_read', 'targets_read',
                                              'raw_f64_parameter_hex_decoded_to_numbers')),
          'Component-only execution scope and successful integer-dot MACs')
    return dict(target=target['id'], calls=count, successes=statuses['0'], refusals=count - statuses['0'],
                status_counts=dict(statuses), group_counts=dict(groups), saved_ffi_wall_ns_by_status=dict(clocks),
                verified_actor_linear_macs=macs, trace_rows=2 * count)


def audit(bundle, report, check):
    frozen, outer, collector = bundle.sources_and_outer()
    driver = bundle.read('run/qualification/RESULT.json')
    bundle.successful(driver, 'hepta.raw-f64-actor-native.driver.v1', frozen['identity'])
    names = [f'diag_{arm}_s{scale}' for arm in ARMS for scale in (20, 24)]
    names += [f'actor_{family}_{seed}_{arm}' for family in ('raw', 'pre') for seed in (1103, 2207, 3301) for arm in ARMS]
    sequence = [[role, name] for name in names for role in ('build', 'worker')]
    check(driver['attempted'] == driver['completed'] == sequence and driver['not_started'] == []
          and set(driver['targets']) == set(names) and driver['plan'] == frozen['plan']
          and set(driver['caller_receipts']) == {role + '_' + name for role, name in sequence}, 'Exactly 48 completed stages')
    profile_manifest = bundle.read('profiles/MANIFEST.json')
    check(profile_manifest['passed'] is True and len(profile_manifest['profiles']) == 18, 'Retained profile preparation')
    total_status, total_groups, total_clocks = Counter(), Counter(), Counter()
    counts = dict(COUNTS, builds=0, build_api_calls=0, workers=0, calls_attempted=0, calls_returned=0,
                  calls_verified=0, diagnostic_calls=0, actor_calls=0, successes=0, declared_refusals=0,
                  trace_rows=0, actor_linear_macs=0)
    for name in names:
        check.context = name
        target = driver['targets'][name]
        check(target['id'] == name and target['arm'] in ARMS and target['scale'] in (20, 24), 'Target identity')
        diagnostic = name.startswith('diag_')
        check(target['kind'] == ('diagnostic' if diagnostic else 'actor')
              and target['output_bytes'] == (768 if diagnostic else 24)
              and target['export'] == ('ndu_raw_f64_quantize96' if diagnostic else 'ndu_raw_f64_actor96x3'),
              'Exact exported signature')
        if diagnostic:
            check(name == f"diag_{target['arm']}_s{target['scale']}", 'Diagnostic scale and arm')
        build_location, build_caller, built = bundle.stage('build', name, driver, frozen['identity'])
        build_check(bundle, build_location, target, built, frozen, check)
        prepared = None
        if not diagnostic:
            profile_name = name.removeprefix('actor_') + '.json'
            check(target['profile_name'] == profile_name and target['profile_identity'] == profile_manifest['profiles'][profile_name],
                  'Actor preparation and target name')
            bundle.bound('profiles/' + profile_name, target['profile_identity'])
            bundle.bound(build_location + '/profile.json', target['profile_identity'])
            prepared = prepared_profile(bundle.read('profiles/' + profile_name), target, check)
        location, _, worker = bundle.stage('worker', name, driver, frozen['identity'])
        binding = worker['build_binding']
        check(binding['build_manifest'] == build_caller['child_manifest']
              and binding['stage_manifest'] == build_caller['stage_manifest']
              and binding['actual_caller_receipt'] == driver['caller_receipts']['build_' + name]
              and binding['artifacts'] == built['artifacts'], 'Worker consumes this actually completed build')
        item = verify_worker(bundle, location, target, worker, prepared, check)
        report['targets'].append(item)
        counts['builds'] += 1
        counts['build_api_calls'] += 2
        counts['workers'] += 1
        for key in ('calls_attempted', 'calls_returned', 'calls_verified', target['kind'] + '_calls'):
            counts[key] += item['calls']
        counts['successes'] += item['successes']
        counts['declared_refusals'] += item['refusals']
        counts['trace_rows'] += item['trace_rows']
        counts['actor_linear_macs'] += item['verified_actor_linear_macs']
        total_status.update(item['status_counts'])
        total_groups.update(item['group_counts'])
        total_clocks.update(item['saved_ffi_wall_ns_by_status'])
    check.context = 'whole-run'
    check(counts == COUNTS == driver['counts'] == outer['scientific']['counts'] == collector['scientific_counts'],
          'Whole-run independent call and successful-dot accounting')
    for key, value in (('status_counts', dict(total_status)), ('group_counts', dict(total_groups)),
                       ('ffi_wall_ns_by_status', dict(total_clocks))):
        check(value == driver[key] == outer['scientific'][key], 'Whole-run saved rollup: ' + key)
    check(dict(total_status) == STATUSES == frozen['plan']['status_counts'], 'Prespecified status counts')
    report.update(counts=counts, status_counts=dict(total_status), group_counts=dict(total_groups),
                  saved_ffi_wall_ns_by_status=dict(total_clocks), closed_manifests=bundle.manifests,
                  owner_events_checked=bundle.owner_events, recorded_identity_count=1303,
                  separately_materialized_source_profile_compiler_identities=48)


def main():
    parser = argparse.ArgumentParser(__doc__)
    for name in ('bundle', 'inventory', 'archive', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    root, output = args.bundle.resolve(), args.output.resolve()
    if output.is_relative_to(root) or root.is_relative_to(output):
        raise ValueError('New audit output must be outside and not contain the retained bundle')
    output.mkdir(parents=True, exist_ok=False)
    check, bundle, start = Checks(), None, time.monotonic()
    source_dir = Path(__file__).resolve().parent
    source_names = ('audit_custody.py', 'audit_math.py', 'audit_saved.py', 'PROTOCOL_ZH.md')
    sources_before = {name: identity(source_dir / name) for name in source_names}
    report = dict(schema='hepta.raw96.r2.saved-result-audit.v1', passed=False, publication=PUBLICATION,
                  source_freeze_sha256=FREEZE, started_utc=datetime.now(timezone.utc).isoformat(),
                  targets=[], original_oracle_imported=False, fixture_generator_imported=False,
                  native_executed=False, compiler_executed=False, model_executed=False, raw_targets_read=False,
                  saved_calls_regenerated=False, audit_python=sys.version, sources_before=sources_before)
    dump(output / 'START.json', report)
    try:
        report['archive_before'] = identity(args.archive)
        report['inventory_before'] = identity(args.inventory)
        check(report['archive_before'] == dict(bytes=10634636, sha256=ARCHIVE), 'Fixed original compressed archive')
        bundle = Custody(root, args.inventory.resolve(), check)
        audit(bundle, report, check)
        report['passed'] = True
    except BaseException:
        report['first_failure'] = traceback.format_exc()
    try:
        report['sources_after'] = {name: identity(source_dir / name) for name in source_names}
        check(report['sources_after'] == sources_before, 'Audit sources unchanged')
        report['archive_after'], report['inventory_after'] = identity(args.archive), identity(args.inventory)
        check(report['archive_after'] == report['archive_before']
              and report['inventory_after'] == report['inventory_before'], 'Archive and member inventory unchanged')
        if bundle is not None:
            after = snapshot(root, check)
            check(after == bundle.before, 'Every original archive member remains unchanged')
            report['original_members_before_after_unchanged'] = True
            report['original_member_count'] = len(after)
    except BaseException:
        report['passed'] = False
        report['custody_final_failure'] = traceback.format_exc()
    report.update(exit_code=0 if report['passed'] else 1, assertions=check.count,
                  elapsed_seconds=time.monotonic() - start, ended_utc=datetime.now(timezone.utc).isoformat())
    dump(output / 'AUDIT.json', report)
    dump(output / 'MANIFEST.json', dict(files={p.name: identity(p) for p in sorted(output.iterdir()) if p.is_file()},
                                       native_executed=False, model_executed=False))
    print(json.dumps({k: report[k] for k in ('passed', 'exit_code', 'assertions', 'elapsed_seconds')}), flush=True)
    return report['exit_code']


if __name__ == '__main__':
    raise SystemExit(main())
