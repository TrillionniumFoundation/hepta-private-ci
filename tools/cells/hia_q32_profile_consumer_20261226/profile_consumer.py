"""Fixed private transport for a frozen research profile batch, without product authority."""
import argparse
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import sqlite3
import stat
import subprocess
import sys
import time

REVISION = 'fb4f2d505a8c58edb96bdec8c684ca86bce675c2'
CONSUMER = '0d482f405465bc42b7091f5b0f3b7ece8819dd43d86c3ddc4518162817d8c10b'
BASE = {'canonical.py': 'b5ef91ce1cb2d8eb57e96a7ca739b99c46726f23626f99b64ef139cbabef08db',
        'host_generator.py': '18047bb681888d8f2405b91048ddad196514d98c888400e2f1ed2bbf69a9f6b7'}


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def pinned_file(path, expected, maximum=64 * 1024 * 1024):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path, 'pin must be an absolute real path')
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        require(stat.S_ISREG(info.st_mode) and info.st_uid in (0, os.geteuid()) and info.st_mode & 0o022 == 0
                and info.st_size <= maximum, 'pinned input ownership, mode or size differs')
        raw = b''
        while len(raw) <= maximum:
            block = os.read(fd, min(65536, maximum + 1 - len(raw)))
            if not block:
                break
            raw += block
    finally:
        os.close(fd)
    require(sha(raw) == expected, 'pinned input bytes differ: ' + str(path))
    return raw


def projection(value):
    return {key: {field: item for field, item in value[key].items() if field != 'signing_payload_hex'}
            for key in ('generation', 'coverage')}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--admin-config', required=True, type=Path)
    parser.add_argument('--expected-config-sha256', required=True)
    parser.add_argument('--profiles', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    config_raw = pinned_file(args.admin_config, args.expected_config_sha256, 32768)
    config = json.loads(config_raw)
    require(config['schema'] == 'hepta.q32.profile-host-config.v1' and config['enabled'] is True, 'host disabled')
    require(config['host_sha256'] == sha(Path(__file__).read_bytes()), 'host code differs')
    consumer = config['consumer']
    require(consumer['sha256'] == CONSUMER, 'consumer version is outside this qualification')
    pinned_file(consumer['script'], CONSUMER)
    pinned_file(consumer['interpreter'], consumer['interpreter_sha256'])
    spec = importlib.util.spec_from_file_location('fixed_q32_consumer', consumer['script'])
    c = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(c)
    config = c.decode(config_raw)
    operator = c.load_config(consumer['configuration'], consumer['configuration_sha256'])
    rust = config['rust']
    pinned_file(rust['executable'], rust['sha256'])
    manifest = c.decode(pinned_file(rust['manifest'], rust['manifest_sha256']))
    require(manifest['repository_revision'] == REVISION and manifest['production_source_modified'] is False,
            'production Rust source revision differs')
    for row in manifest['source_files']:
        pinned_file(str(Path(rust['source_root']) / row['workspace_path']), row['sha256'])
    base = Path(config['base_package'])
    for name, digest in BASE.items():
        pinned_file(str(base / name), digest)
    sys.path.insert(0, str(base))
    import canonical
    import host_generator
    raw = args.profiles.read_bytes()
    require(len(raw) <= 262144 and sha(raw) == config['profiles_sha256'], 'batch is not the administrator-frozen input')
    document = c.decode(raw)
    cases = document['cases']
    require(document['schema'] == 'hepta.generator-v3.profiles.v1' and 1 <= len(cases) <= 32, 'invalid frozen batch')
    require(len({case['name'] for case in cases}) == len(cases), 'duplicate case identity')
    cost_sources = []
    for source in config['cost_sources']:
        content = pinned_file(source['path'], source['sha256'])
        cost_sources.append({**source, 'raw_utf8': content.decode()})
    out = args.out.absolute()
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    (out / 'INPUT.json').write_bytes(raw)
    (out / 'COST_SOURCES.json').write_bytes(encoded(cost_sources) + b'\n')
    guard = os.open(Path(operator['journal_root']) / 'profile-host.lock',
                    os.O_RDWR | os.O_CREAT | os.O_CLOEXEC | os.O_NOFOLLOW, 0o600)
    guard_info = os.fstat(guard)
    require(guard_info.st_uid == os.geteuid() and guard_info.st_nlink == 1
            and guard_info.st_mode & 0o077 == 0, 'private host guard differs')
    fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
    report = {'schema': 'hepta.q32.profile-host-result.v1', 'passed': False,
              'production_revision': REVISION, 'input_sha256': sha(raw), 'config_sha256': sha(config_raw),
              'production_admission_verified': False, 'signatures_created': False,
              'scope': 'frozen whole-profile numerical qualification; no model mutation or adoption'}
    wall, cpu = time.monotonic_ns(), time.process_time_ns()
    costs, observed, native_calls, replayed_calls = [], [], 0, 0

    def event(value):
        with (out / 'TRANSPORT_EVENTS.jsonl').open('ab') as stream:
            stream.write(encoded(value) + b'\n')
            stream.flush()
            os.fsync(stream.fileno())

    def run(label, command, request=None):
        require(time.monotonic_ns() - wall < 60_000_000_000, 'whole-host cooperative budget exhausted')
        start = time.monotonic_ns()
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        event({'phase': 'intent', 'label': label, 'command': command,
               'stdin_utf8': None if request is None else request.decode()})
        try:
            done = subprocess.run(command, input=request, capture_output=True, timeout=45, cwd=out)
        except BaseException as error:
            event({'phase': 'unknown', 'label': label, 'error': type(error).__name__ + ': ' + str(error),
                   'wall_ns': str(time.monotonic_ns() - start), 'automatic_retry': False})
            raise
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        row = {'phase': 'response', 'label': label, 'exit_code': done.returncode,
               'stdout_utf8': done.stdout.decode(), 'stderr_utf8': done.stderr.decode(),
               'wall_ns': str(time.monotonic_ns() - start),
               'child_user_cpu_seconds': after.ru_utime - before.ru_utime,
               'child_system_cpu_seconds': after.ru_stime - before.ru_stime,
               'cumulative_children_maxrss_kib': after.ru_maxrss}
        costs.append({k: v for k, v in row.items() if k not in ('stdout_utf8', 'stderr_utf8', 'phase')})
        event(row)
        require(done.returncode == 0, 'fixed process failed; no retry: ' + label)
        return done.stdout

    def journal_row(request):
        db = sqlite3.connect('file:' + str(Path(operator['journal_root']) / 'operations.sqlite') + '?mode=ro', uri=True)
        try:
            return db.execute('SELECT request,phase,detail FROM operations WHERE id=?', (request['request_id'],)).fetchone()
        finally:
            db.close()

    def assemble(case, rows):
        cursor = 0

        def next_observed(arguments):
            nonlocal cursor
            require(cursor < len(rows), 'missing native observation')
            row = rows[cursor]
            cursor += 1
            require(row['arguments'] == [str(value) for value in arguments], 'native order or arguments differ')
            if row['status'] == 'trapped':
                canonical.reject('Arithmetic')
            require(row['status'] == 'returned', 'native observation is unresolved')
            return c.integer(row['value'], -(1 << 63), (1 << 63) - 1)

        value = {'name': case['name'], 'coverage': {'status': 'not_run'}}
        try:
            generated = host_generator.generate(case['profile'], next_observed)
            value['generation'] = {'status': 'ok', 'value': generated}
        except canonical.Rejected as error:
            value['generation'] = {'status': 'error', 'error': str(error)}
        else:
            try:
                coverage = host_generator.coverage(case['profile'], generated, case['coverage'])
                value['coverage'] = {'status': 'ok', 'value': coverage}
            except canonical.Rejected as error:
                value['coverage'] = {'status': 'error', 'error': str(error)}
        require(cursor == len(rows), 'unconsumed native execution would hide cost or order drift')
        return value

    try:
        reference_path = out / 'RUST_BEFORE.json'
        run('rust-preflight', [rust['executable'], str(out / 'INPUT.json'), str(reference_path)])
        reference = c.decode(reference_path.read_bytes())
        require(reference['input_sha256'] == sha(raw) and reference['executable_sha256'] == rust['sha256']
                and reference['actual_rust_generator_invoked'] is True, 'reference identity differs')
        for case, result in zip(cases, reference['cases'], strict=True):
            expected_category = case['tags'][0]
            if expected_category in canonical.TERMINALS:
                require(result['coverage'].get('value', {}).get('terminal') == expected_category, 'terminal scenario differs')
            elif expected_category == 'MissingCoverageGap':
                require(result['coverage'].get('error', '').startswith('MissingCoverageGap('), 'coverage rejection scenario differs')
            elif expected_category == 'MutationPolicy(ProtectedSurface)':
                require(result['generation'].get('error', '').startswith('MutationPolicy(ProtectedSurface('), 'surface rejection scenario differs')
            else:
                require(result['generation'].get('error') == expected_category, 'rejection scenario differs')
        by_name = {result['name']: result for result in reference['cases']}
        require(projection(by_name['update_unsorted']) == projection(by_name['update_permuted']), 'permutation invariant failed')
        require(len(by_name['clamp_deduplicates']['generation']['value']['candidates']) == 2, 'clamp deduplication scenario differs')
        for case, expected in zip(cases, reference['cases'], strict=True):
            require(case['name'] == expected['name'], 'reference case order differs')
            # Actual fixed Rust rejects all policy/profile errors before native work.
            # Arithmetic failures alone are deliberately exercised by this frozen numeric protocol.
            generation = expected['generation']
            if generation['status'] == 'error' and generation['error'] != 'Arithmetic':
                observed.append({'name': case['name'], **projection(expected)})
                event({'phase': 'rust_preflight_rejected', 'case': case['name'], 'native_calls': 0, 'error': generation['error']})
                continue
            p = canonical.canonical_profile(case['profile'])
            baseline = 0
            for layer in p['norm_layers']:
                baseline = canonical.checked(baseline + int(layer['baseline_squared_l2_raw_q64']))
            planned = [[signal[key] for key in ('eligibility', 'modulator', 'learning_rate')]
                       + [scale, signal['lower_bound'], signal['upper_bound']]
                       for scale in p['update_scales'] for signal in p['signals']]
            rows = []
            if planned:
                require(native_calls + len(planned) <= 32, 'frozen native budget exhausted')
                request = {'schema': c.REQUEST, 'request_id': 'q32-profile-v1/' + sha(raw) + '/' + case['name'],
                           'profile_transport_sha256': sha(encoded(case['profile'])), 'calls': planned}
                c.validate_request(request, operator['max_calls'])
                require(journal_row(request) is None, 'existing operation cannot be presented as a fresh native run')
                command = [consumer['interpreter'], '-I', '-B', consumer['script'], '--admin-config',
                           consumer['configuration'], '--expected-config-sha256', consumer['configuration_sha256']]
                response_raw = run('native/' + case['name'], command, encoded(request))
                response = c.decode(response_raw)
                require(response['request_sha256'] == sha(encoded(request)) and response['config_sha256'] == consumer['configuration_sha256']
                        and response['profile_transport_sha256'] == request['profile_transport_sha256']
                        and response['scope'] == 'numeric_observation_only' and response['profile_binding_verified'] is False
                        and response['artifact'] == operator['artifact'] and response['generation'] == operator['generation']
                        and response['abi'] == c.ABI and response['planned_calls_complete'] is True
                        and response['outcome'] == 'observed' and response['release']['released'] is True,
                        'consumer binding, completion or release differs')
                retained = journal_row(request)
                require(retained == (encoded(request).decode(), 'complete', encoded(response).decode()), 'terminal journal differs')
                rows = response['calls']
                require(len(rows) == len(planned), 'native call count differs')
                native_calls += len(rows)
                if case['name'] == 'update_unsorted':
                    replay = run('replay/' + case['name'], command, encoded(request))
                    require(replay == response_raw and journal_row(request) == retained, 'completed replay changed history')
                    replayed_calls += len(rows)
            value = assemble(case, rows)
            require(projection(value) == projection(expected), 'whole generated/coverage result differs: ' + case['name'])
            observed.append(value)
        submitted_path = out / 'SUBMITTED.json'
        submitted_path.write_bytes(encoded({'cases': observed}) + b'\n')
        after_path = out / 'RUST_AFTER.json'
        run('rust-submitted-verification', [rust['executable'], str(out / 'INPUT.json'), str(after_path), str(submitted_path)])
        after = c.decode(after_path.read_bytes())
        verification = after['submitted_verification']
        require(after['input_sha256'] == sha(raw) and after['executable_sha256'] == rust['sha256']
                and after['cases'] == reference['cases'] and verification['input_sha256'] == sha(submitted_path.read_bytes())
                and len(verification['cases']) == len(cases) and all(row['passed'] is True for row in verification['cases']),
                'actual Rust submitted verification failed')
        terminals = sorted({row['coverage']['value']['terminal'] for row in observed if row['coverage']['status'] == 'ok'})
        require(terminals == sorted(canonical.TERMINALS), 'four terminal coverage was not achieved')
        require(time.monotonic_ns() - wall < 60_000_000_000, 'final whole-host budget exceeded')
        report.update(passed=True, whole_profile_results=len(observed), actual_native_calls=native_calls,
                      actual_rust_submitted_verified=len(verification['cases']), terminals=terminals,
                      replayed_historical_call_observations=replayed_calls, scenario_categories_checked=len(cases),
                      numeric_profile_to_call_binding_verified=True, rust_verification=verification,
                      native_result_sha256=sha(submitted_path.read_bytes()))
    except BaseException as error:
        report.update(error_type=type(error).__name__, error=str(error), automatic_retry=False)
        raise
    finally:
        report.update(wall_ns=str(time.monotonic_ns() - wall), host_cpu_ns=str(time.process_time_ns() - cpu),
                      process_costs=costs, external_model_and_discovery_costs_complete=False,
                      execution_wall_limit_ms=60000,
                      wall_scope='after fixed source/config validation through result preparation; excludes final serialization/output',
                      cost_source_accounting='setup/build/provision sources retain overlapping inclusive ledgers; never sum overlapping intervals',
                      known_provision_cost_sources=config['cost_sources'], performance_claim=False)
        (out / 'RESULT.json').write_bytes(encoded(report) + b'\n')
        os.close(guard)
        print(json.dumps({'passed': report['passed'], 'output': str(out), 'error': report.get('error')}))


if __name__ == '__main__':
    main()
