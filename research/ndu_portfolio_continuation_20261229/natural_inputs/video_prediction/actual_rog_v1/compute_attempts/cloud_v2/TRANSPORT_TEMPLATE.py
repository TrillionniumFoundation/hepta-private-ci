"""Frozen real-video pilot using the provider's declared private input directory."""
from pathlib import Path
import base64
import hashlib
import json
import os
import platform
import resource
import signal
import subprocess
import sys
import tempfile
import time
import zipfile
import zlib

PACKET_B64 = None


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    os.umask(0o077)
    started = time.monotonic()
    allowed_cpus = sorted(os.sched_getaffinity(0))
    assert len(allowed_cpus) >= 1
    os.sched_setaffinity(0, set(allowed_cpus[:min(2, len(allowed_cpus))]))
    assert 1 <= len(os.sched_getaffinity(0)) <= 2
    resource.setrlimit(resource.RLIMIT_AS, (2147483648, 2147483648))
    assert resource.getrlimit(resource.RLIMIT_AS) == (2147483648, 2147483648)
    destination = Path.cwd()
    work = Path(tempfile.mkdtemp(prefix='hepta-video-state-pilot-'))
    packet = json.loads(zlib.decompress(base64.b64decode(PACKET_B64, validate=True)))
    assert packet['schema'] == 'hepta.video-state-pilot-inputs.v1'
    public, identities = {}, {}
    for name, record in packet['files'].items():
        path = Path(name)
        assert not path.is_absolute() and '..' not in path.parts
        data = base64.b64decode(record['base64'], validate=True)
        assert len(data) == record['bytes'] and sha(data) == record['sha256']
        target = work / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        public['source/' + name] = data
        identities[name] = {key: value for key, value in record.items() if key != 'base64'}
    private_root = Path(os.environ['HEPTA_PRIVATE_INPUT_ROOT'])
    assert private_root.is_absolute() and private_root.is_dir()
    input_record = packet['private_subset']
    assert Path(input_record['basename']).name == input_record['basename']
    subset = private_root / input_record['basename']
    assert not subset.is_symlink() and subset.is_file()
    assert subset.stat().st_size == input_record['bytes']
    assert sha(subset.read_bytes()) == input_record['sha256']
    repo = work / 'science_repo'
    source = repo / 'research/ndu_portfolio_continuation_20261229/natural_inputs/video_prediction'
    output = work / 'private_video_results'
    env = dict(os.environ)
    env.update(OMP_NUM_THREADS='2', MKL_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2',
               NUMEXPR_NUM_THREADS='2', PYTHONDONTWRITEBYTECODE='1')
    phases = {}
    scientific_started = time.monotonic()
    deadline = scientific_started + 240

    def run_phase(name, script, arguments):
        stdout, stderr = work / (name + '.stdout.log'), work / (name + '.stderr.log')
        remaining = deadline - time.monotonic()
        phase_started = time.monotonic()
        timed_out = False
        if remaining <= 0:
            stdout.write_bytes(b'')
            stderr.write_text('Combined scientific 240-second budget exhausted before this phase.\n')
            code, timed_out = 124, True
        else:
            with stdout.open('wb') as out, stderr.open('wb') as err:
                process = subprocess.Popen([sys.executable, str(source / script), *arguments],
                    cwd=repo, env=env, stdout=out, stderr=err, start_new_session=True)
                try:
                    code = process.wait(timeout=remaining)
                except subprocess.TimeoutExpired:
                    timed_out = True
                    os.killpg(process.pid, signal.SIGTERM)
                    try:
                        process.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        os.killpg(process.pid, signal.SIGKILL)
                        process.wait(timeout=3)
                    code = 124
        public['logs/' + stdout.name] = stdout.read_bytes()
        public['logs/' + stderr.name] = stderr.read_bytes()
        row = {'exit_code': code, 'timed_out': timed_out,
               'elapsed_seconds': time.monotonic() - phase_started,
               'remaining_budget_at_start_seconds': max(0.0, remaining),
               'stdout_sha256': sha(stdout.read_bytes()), 'stderr_sha256': sha(stderr.read_bytes())}
        phases[name] = row
        print(json.dumps({'phase': name, **row}), flush=True)
        return code

    common = ['--repo', str(repo), '--subset', str(subset), '--subset-sha256', input_record['sha256']]
    train_exit = run_phase('train', 'train_video.py', common + ['--output', str(output),
        '--steps', '100', '--eval-every', '50', '--seed', '2973', '--batch', '8', '--lr', '0.001', '--threads', '2'])
    aggregate = {}
    if (output / 'AGGREGATE.json').is_file():
        aggregate = json.loads((output / 'AGGREGATE.json').read_bytes())
    qualifications = {}
    if train_exit == 0 and aggregate.get('completed') is True:
        runs = aggregate['runs']
        assert [run['kind'] for run in runs] == ['hcsn_state', 'mlp']
        assert aggregate['configuration'] == {'steps': 100, 'eval_every': 50, 'seed': 2973,
                                              'batch': 8, 'lr': 0.001, 'threads': 2}
        for row in runs:
            kind = row['kind']
            for key in ('checkpoint', 'config', 'reload_reference'):
                record = row[key]
                assert Path(record['file']).name == record['file']
                path = output / record['file']
                assert not path.is_symlink() and path.stat().st_size == record['bytes'] and sha(path.read_bytes()) == record['sha256']
            qualification = output / (kind + '.qualification.json')
            code = run_phase('qualify_' + kind, 'qualify_video.py', common + [
                '--config', str(output / row['config']['file']), '--config-sha256', row['config']['sha256'],
                '--checkpoint', str(output / row['checkpoint']['file']), '--checkpoint-sha256', row['checkpoint']['sha256'],
                '--reference', str(output / row['reload_reference']['file']),
                '--reference-sha256', row['reload_reference']['sha256'], '--output', str(qualification)])
            report = json.loads(qualification.read_bytes()) if qualification.is_file() else {}
            if report:
                assert report['kind'] == kind and report['checkpoint_sha256'] == row['checkpoint']['sha256']
                assert report['configuration_sha256'] == row['config']['sha256']
                assert report['reference_sha256'] == row['reload_reference']['sha256']
                assert report['subset_sha256'] == input_record['sha256']
            qualifications[kind] = {'exit_code': code, 'passed': report.get('passed') is True,
                'checkpoint_sha256': row['checkpoint']['sha256'], 'config_sha256': row['config']['sha256']}
    else:
        phases['qualifications'] = {'skipped': True, 'reason': 'training did not complete successfully'}
    scientific_seconds = time.monotonic() - scientific_started
    private = {'data/' + subset.name: subset.read_bytes()}
    allowed_public = {'AGGREGATE.json', 'AGGREGATE.partial.json',
        'hcsn_state.config.json', 'mlp.config.json', 'hcsn_state.qualification.json', 'mlp.qualification.json'}
    if output.exists():
        for path in sorted(output.rglob('*')):
            assert not path.is_symlink()
            if path.is_file():
                assert path.stat().st_size <= 32 * 1024 * 1024
                name = path.relative_to(output).as_posix()
                target = public if name in allowed_public else private
                target['results/' + name] = path.read_bytes()
    for name, record in identities.items():
        assert sha((work / name).read_bytes()) == record['sha256']
    assert sha(subset.read_bytes()) == input_record['sha256']
    passed = (train_exit == 0 and aggregate.get('completed') is True
              and set(qualifications) == {'hcsn_state', 'mlp'}
              and all(item['exit_code'] == 0 and item['passed'] for item in qualifications.values()))
    receipt = {'schema': 'hepta.real-video-state-pilot-transport.v1', 'execution_passed': passed,
        'phase_results': phases, 'qualifications': qualifications,
        'scientific_elapsed_seconds': scientific_seconds, 'elapsed_seconds': time.monotonic() - started,
        'source_identities': identities, 'private_subset_identity': input_record,
        'bundle_sha256': sha(Path(__file__).read_bytes()), 'python': platform.python_version(),
        'resource_observation': {'cpu_affinity_count': len(os.sched_getaffinity(0)),
            'requested_torch_threads': 2, 'combined_scientific_timeout_seconds': 240,
            'address_space_soft_hard_bytes': list(resource.getrlimit(resource.RLIMIT_AS)),
            'child_peak_rss_kib': resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss},
        'working_directory': str(work),
        'scope': 'Fixed DAVIS four-context/four-future RGB free-running prediction and actual-state qualification; '
                 'retain last-frame and train-mean baselines, all costs and negative temporal/quality results.'}
    public['RUN_RECEIPT.json'] = (json.dumps(receipt, indent=2, allow_nan=False) + '\n').encode()
    artifact_records = {}
    groups = {
        'video_state_public_results.zip': public,
        'video_private_data.zip': {n:b for n,b in private.items() if n.startswith('data/')},
        'video_private_weights_refs.zip': {n:b for n,b in private.items() if n.endswith('.pt') and not n.endswith('.test_outputs.pt')},
        'video_private_predictions.zip': {n:b for n,b in private.items() if n.endswith('.test_outputs.pt')},
    }
    assert set(private) == set().union(*(set(v) for k,v in groups.items() if k != 'video_state_public_results.zip'))
    packaging = {}
    for filename, members in groups.items():
        assert sum(map(len, members.values())) < 32 * 1024 * 1024
        archive_path = destination / filename
        with zipfile.ZipFile(archive_path, 'w', zipfile.ZIP_DEFLATED) as archive:
            for name, data in members.items():
                archive.writestr(name, data)
        raw = archive_path.read_bytes()
        is_private = filename != 'video_state_public_results.zip'
        if len(raw) <= 4 * 1024 * 1024:
            artifact_records[filename] = {'bytes': len(raw), 'sha256': sha(raw), 'is_private': is_private}
        else:
            assert is_private
            parts = []
            for index, offset in enumerate(range(0, len(raw), 2 * 1024 * 1024), 1):
                part = raw[offset:offset + 2 * 1024 * 1024]
                name = filename + '.part' + str(index).zfill(3)
                (destination / name).write_bytes(part)
                artifact_records[name] = {'bytes': len(part), 'sha256': sha(part), 'is_private': True}
                parts.append(name)
            assert sha(b''.join((destination / name).read_bytes() for name in parts)) == sha(raw)
            packaging[filename] = {'original_bytes': len(raw), 'original_sha256': sha(raw),
                'ordered_private_parts': parts, 'original_retained_private': True}
    assert sum(v['bytes'] for v in artifact_records.values()) <= 96 * 1024 * 1024
    receipt['private_packaging'] = packaging
    receipt['artifacts'] = artifact_records
    (destination / 'bundle_receipt.json').write_text(json.dumps(receipt, indent=2, allow_nan=False) + '\n')
    print(json.dumps({key: value for key, value in receipt.items() if key != 'source_identities'}))
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())

