"""One proposed new suite: real metadata chain only, no numerical module imports."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback
from control_common import Controls, NUMERIC_MODULES, bounded, identity


def snapshot(directory, roster):
    result = {}
    for name, expected in roster.items():
        relative = Path(name)
        if relative.is_absolute() or '..' in relative.parts:
            raise ValueError('qualification_roster_path')
        result[name] = identity(bounded(directory / relative))
        if result[name] != expected:
            raise ValueError('qualification_source_identity')
    return result


def main(args):
    started, cpu = time.monotonic(), time.process_time()
    qualification, production = Path(__file__).resolve().parent, Path(args.production).resolve()
    out = Path(args.out).resolve()
    out.mkdir(exist_ok=False)
    work = out / 'fixtures'
    work.mkdir()
    freeze_raw = bounded(args.freeze, 65536)
    if hashlib.sha256(freeze_raw).hexdigest() != args.freeze_sha256:
        raise ValueError('qualification_freeze_identity')
    freeze = json.loads(freeze_raw)
    report = {'schema': 'hepta.pythia.lineage-real-prefix-qualification.v3', 'status': 'running',
        'freeze': identity(freeze_raw), 'groups': [], 'errors': [],
        'source_before': {}, 'source_after': {}, 'attempted_groups': 0, 'passed_groups': 0,
        'scope': {'real_model_or_tokenizer_instances': 0, 'model_forwards': 0,
            'checkpoint_downloads_or_opens': 0, 'tensor_operations': 0, 'old_suites': 0,
            'cloud_calls': 0, 'perform_is_not_stubbed': True,
            'real_production_perform_stops_before_first_numeric_import': True,
            'sentinel_is_not_model_loading_qualification': True,
            'guard_scope': 'Python audit with fixed reviewed sources; not OS native isolation'}}
    audit = {'network_attempts': 0, 'subprocess_attempts': 0,
             'numerical_module_import_attempts': 0, 'weight_or_npz_open_attempts': 0}
    controls = None
    def hook(event, values):
        if event in ('socket.connect', 'socket.connect_ex', 'socket.getaddrinfo', 'socket.bind'):
            audit['network_attempts'] += 1
            raise RuntimeError('qualification_network_forbidden')
        if event == 'subprocess.Popen':
            audit['subprocess_attempts'] += 1
            raise RuntimeError('qualification_nested_process_forbidden')
        if event == 'import' and values and str(values[0]).split('.')[0] in NUMERIC_MODULES:
            audit['numerical_module_import_attempts'] += 1
            raise RuntimeError('qualification_numerical_import_forbidden')
        if event == 'open' and values and isinstance(values[0], (str, bytes)):
            if Path(os.fsdecode(values[0])).suffix.lower() in ('.safetensors', '.bin', '.pt', '.pth', '.npz'):
                audit['weight_or_npz_open_attempts'] += 1
                raise RuntimeError('qualification_weight_or_array_open_forbidden')
    sys.addaudithook(hook)

    try:
        report['source_before']['qualification'] = snapshot(qualification, freeze['qualification_files'])
        report['source_before']['production'] = snapshot(production, freeze['production_files'])
        controls = Controls(production, work)
        limits = {name: list(resource.getrlimit(getattr(resource, name))) for name in (
            'RLIMIT_CPU', 'RLIMIT_AS', 'RLIMIT_FSIZE', 'RLIMIT_NOFILE', 'RLIMIT_CORE')}
        limits['affinity'] = sorted(os.sched_getaffinity(0))
        limits['nice'] = os.nice(0)
        report['process_limits_observed'] = limits
        controls.check(
            0 < limits['RLIMIT_CPU'][0] <= 30 and 0 < limits['RLIMIT_CPU'][1] <= 35
            and all(0 < x <= (512 << 20) for x in limits['RLIMIT_AS'])
            and all(0 < x <= (4 << 20) for x in limits['RLIMIT_FSIZE'])
            and all(0 < x <= 128 for x in limits['RLIMIT_NOFILE'])
            and limits['RLIMIT_CORE'] == [0, 0]
            and len(limits['affinity']) == 1 and limits['nice'] >= 15,
            'applied child resource bounds observed')
        from test_lineage import GROUPS
        if [name for name, _ in GROUPS] != freeze['groups']:
            raise ValueError('qualification_group_roster')
        for name, function in GROUPS:
            begin = time.monotonic()
            row = {'name': name, 'status': 'running',
                   'assertions_before': controls.assertions_attempted,
                   'cases_before': len(controls.cases)}
            report['groups'].append(row)
            report['attempted_groups'] += 1
            try:
                function(controls)
                row['status'] = 'passed'
                report['passed_groups'] += 1
            except BaseException as error:
                row.update(status='failed', error_type=type(error).__name__,
                           traceback=traceback.format_exc()[-12000:])
            finally:
                row['wall_seconds'] = time.monotonic() - begin
                row['assertions_after'] = controls.assertions_attempted
                row['cases_after'] = len(controls.cases)
        controls.check(controls.fixture_counts == freeze['expected_fixture_counts_if_all_pass'],
                       'all newly planned actions accounted for exactly')
        controls.check(len(controls.cases) == freeze['expected_case_count_if_all_pass'],
                       'all new case records retained')
        controls.check(not any(audit.values()), 'zero forbidden external or numeric actions')
        report['status'] = 'passed' if report['passed_groups'] == 8 else 'failed'
    except BaseException as error:
        report['status'] = 'failed'
        report['errors'].append({'type': type(error).__name__, 'traceback': traceback.format_exc()[-12000:]})
    finally:
        report['assertions_attempted'] = 0 if controls is None else controls.assertions_attempted
        report['assertions_completed'] = 0 if controls is None else controls.assertions_completed
        report['fixture_counts'] = {} if controls is None else controls.fixture_counts
        report['cases'] = [] if controls is None else controls.cases
        report['parent_audit_counts'] = audit
        try:
            report['source_after']['qualification'] = snapshot(qualification, freeze['qualification_files'])
            report['source_after']['production'] = snapshot(production, freeze['production_files'])
            report['source_unchanged'] = report['source_before'] == report['source_after']
        except BaseException as error:
            report['source_unchanged'] = False
            report['errors'].append({'type': type(error).__name__, 'stage': 'source_after'})
        if not report['source_unchanged'] or any(audit.values()) or report['errors']:
            report['status'] = 'failed'
        report['self_cost_before_receipt'] = {'wall_seconds': time.monotonic() - started,
            'cpu_seconds': time.process_time() - cpu,
            'peak_rss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            'scope': 'Only qualification process; no nested children; outer wait4 measures this whole child.'}
        raw = (json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
        try:
            with (out / 'CONTROLS.private.json').open('xb') as stream:
                stream.write(raw)
        except BaseException as error:
            report['status'] = 'failed'
            report['receipt_write_error'] = type(error).__name__
            raw = (json.dumps(report, sort_keys=True, allow_nan=False) + '\n').encode()
        print(raw.decode(), end='', flush=True)
    return 0 if report['status'] == 'passed' else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for name in ('production', 'out', 'freeze', 'freeze-sha256'):
        parser.add_argument('--' + name, required=True)
    raise SystemExit(main(parser.parse_args()))


