#!/usr/bin/env python3
"""Replay the frozen V2 kernel qualification without editing its ten inputs.

The protocol contains an absolute source path. This launcher preserves that
path, creates it exclusively or explicitly reuses verified identical bytes,
and stages the four qualification files in a fresh temporary directory.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

LEGACY = Path('/tmp/hcsn-ee51/local_qualification_v2/frozen_src')
EXPECTED = {
    'count_potential.py': '42c5a7ad242649a1b4cc212bdef1f7585820af180d078e17cdb73e4631165546',
    'entropy_control.py': '241a63496ae962724be3568aacfdb91ad10b4e9782b610c2f9ea3157e13b7abb',
    'fixed_budget_feedback.py': 'e75cd4c0891d7c54b4720b02388dc25b0941f1e89bab33e17bc96311d9a6bbbe',
    'independent_reference.py': 'efaa57354c39ea68e7645b136fc41948a65b4838818afc93a95db3e23583d40e',
    'qualify_feedback.py': 'f813ae5b225d43677a88448574a6e692d862d0dffc7a1dba16e02f683bece75c',
    'transient_reference.py': '8cb1147c18e9562ee0926792226d8d9431e9d97091b32af4bdda6809f5544888',
    'PROTOCOL.json': '4298274f9d352fd499a1f15d33b017f36d8fa19031cde1f21ac71788ac067a20',
    'THEORY.md': 'b63e83c4995a24620a39b86d6b05220c48b6676a6c9503492328df01d427a287',
    'kernel_reference.py': '8ffe12888044623ee98c8e51d24db0f679113607927b67d802a993f93bb950c8',
    'qualify_kernel.py': 'ae246397e2caaecec125924c35da78aa106f7eb6a051a389fbba608eb2185c71',
}
CANDIDATES = tuple(list(EXPECTED)[:6])
QUALIFICATION = tuple(list(EXPECTED)[6:])


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    with path.open('x', encoding='utf-8') as f:
        json.dump(value, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write('\n')


def validate_file(path, name):
    if path.is_symlink() or not path.is_file() or digest(path) != EXPECTED[name]:
        raise ValueError('frozen file identity mismatch: ' + str(path))


def validate_candidates(directory):
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError('candidate source must be a real directory: ' + str(directory))
    if {p.name for p in directory.glob('*.py')} != set(CANDIDATES):
        raise ValueError('candidate directory must contain exactly the six frozen Python sources')
    for name in CANDIDATES:
        validate_file(directory / name, name)


def validate_inputs(directory):
    validate_candidates(directory / 'candidate_source')
    for name in QUALIFICATION:
        validate_file(directory / name, name)
    manifest = json.loads((directory / 'SOURCE_FREEZE.json').read_text())
    if len(manifest) != 10:
        raise ValueError('expected exactly ten source-freeze entries')
    observed = {}
    for row in manifest:
        name = row['name']
        group = 'unchanged_candidate' if name in CANDIDATES else 'new_qualification'
        if name in observed or row['group'] != group:
            raise ValueError('duplicate source or incorrect source group')
        observed[name] = row['sha256']
    if observed != EXPECTED:
        raise ValueError('source-freeze manifest does not match frozen V2 identities')
    protocol = json.loads((directory / 'PROTOCOL.json').read_text())
    if protocol['version'] != 2 or protocol['frozen_candidate_source'] != str(LEGACY):
        raise ValueError('unexpected protocol or source path')


def copy_exact(source, destination, name):
    validate_file(source, name)
    with destination.open('xb') as f:
        f.write(source.read_bytes())
    validate_file(destination, name)


def prepare_legacy(source, allow_reuse):
    # Check every existing prefix; never replace a directory or follow a symlink.
    for prefix in reversed(LEGACY.parents):
        if os.path.lexists(prefix) and (prefix.is_symlink() or not prefix.is_dir()):
            raise ValueError('non-directory or symlink source prefix: ' + str(prefix))
    if os.path.lexists(LEGACY):
        if not allow_reuse:
            raise FileExistsError('legacy path exists; use --reuse-existing-exact-source only for identical read-only reuse')
        validate_candidates(LEGACY)
        return False, None, []
    made = []
    for prefix in reversed(LEGACY.parents):
        if not prefix.exists():
            prefix.mkdir(mode=0o700)
            made.append(prefix)
    LEGACY.mkdir(mode=0o700)  # Exclusive; a concurrent creator makes this fail.
    identity = (LEGACY.stat().st_dev, LEGACY.stat().st_ino)
    for name in CANDIDATES:
        copy_exact(source / name, LEGACY / name, name)
    return True, identity, made


def cleanup_owned(created, identity, parents):
    if not created:
        return 'existing source preserved; no cleanup attempted'
    if LEGACY.is_symlink() or not LEGACY.is_dir():
        return 'owned path changed; retained for inspection'
    current = (LEGACY.stat().st_dev, LEGACY.stat().st_ino)
    if current != identity or {p.name for p in LEGACY.iterdir()} != set(CANDIDATES):
        return 'owned path contents or identity changed; retained for inspection'
    try:
        validate_candidates(LEGACY)
    except ValueError:
        return 'owned source bytes changed; retained for inspection'
    for name in CANDIDATES:
        (LEGACY / name).unlink()
    LEGACY.rmdir()
    for prefix in reversed(parents):
        try:
            prefix.rmdir()  # Only directories this launch created, and only if empty.
        except OSError:
            pass
    return 'only this launch-owned exact source copies removed'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs', required=True, type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--work-parent', type=Path)
    parser.add_argument('--reuse-existing-exact-source', action='store_true')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--verify-only', action='store_true')
    mode.add_argument('--run', action='store_true')
    args = parser.parse_args()
    inputs = args.inputs.expanduser().resolve()
    validate_inputs(inputs)
    if args.verify_only:
        print(json.dumps({'status': 'verified_inputs', 'frozen_inputs': 10,
                          'protocol_sha256': EXPECTED['PROTOCOL.json'],
                          'legacy_path_exists': os.path.lexists(LEGACY),
                          'scientific_executions': 0}, indent=2))
        return 0
    if os.name != 'posix' or args.output is None:
        parser.error('--run requires a POSIX host and --output')
    output = args.output.expanduser().absolute()
    if os.path.lexists(output):
        raise FileExistsError('output must not exist: ' + str(output))
    output = output.resolve()
    if not output.parent.is_dir() or output.is_relative_to(inputs) or output.is_relative_to(LEGACY):
        raise ValueError('use an existing output parent outside frozen input directories')
    stage = Path(tempfile.mkdtemp(prefix='hcsn-frozen-kernel-v2-', dir=args.work_parent))
    for name in QUALIFICATION:
        copy_exact(inputs / name, stage / name, name)
    shutil.copyfile(inputs / 'SOURCE_FREEZE.json', stage / 'EXPECTED_SOURCE_FREEZE.json')
    created, identity, parents = prepare_legacy(inputs / 'candidate_source', args.reuse_existing_exact_source)
    env = os.environ.copy()
    env.pop('PYTHONPATH', None)
    settings = {name: '1' for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
                                     'NUMEXPR_NUM_THREADS', 'PYTHONDONTWRITEBYTECODE', 'PYTHONNOUSERSITE')}
    env.update(settings)
    command = [sys.executable, str(stage / 'qualify_kernel.py'), '--output', str(output)]
    receipt = {'schema': 'hcsn-frozen-kernel-v2-replay-launch.v1', 'inputs': str(inputs),
               'stage': str(stage), 'output': str(output), 'command': command,
               'legacy_source_path': str(LEGACY), 'legacy_source_created': created,
               'existing_source_reused_read_only': not created, 'environment_overrides': settings,
               'launcher_sha256': digest(Path(__file__)), 'frozen_inputs': EXPECTED,
               'historical_results_replaced': False, 'new_scientific_execution_requested': True}
    write_json(stage / 'LAUNCH_RECEIPT.json', receipt)
    started = time.monotonic()
    try:
        with (stage / 'launcher.stdout.log').open('xb') as out, (stage / 'launcher.stderr.log').open('xb') as err:
            result = subprocess.run(command, env=env, cwd=stage, stdout=out, stderr=err, check=False)
        receipt['returncode'] = result.returncode
    finally:
        receipt['wall_seconds'] = time.monotonic() - started
        receipt['legacy_cleanup'] = cleanup_owned(created, identity, parents)
        try:
            validate_inputs(inputs)
            for name in QUALIFICATION:
                validate_file(stage / name, name)
            if (output / 'SOURCE_FREEZE.json').is_file():
                validate_inputs(output)
                receipt['output_frozen_input_identities_verified'] = True
            else:
                receipt['output_frozen_input_identities_verified'] = False
        except (OSError, ValueError, KeyError) as error:
            receipt['identity_error'] = str(error)
            receipt['returncode'] = receipt.get('returncode', 1) or 1
        write_json(stage / 'LAUNCH_RESULT.json', receipt)
        if output.is_dir():
            for name in ('LAUNCH_RECEIPT.json', 'LAUNCH_RESULT.json', 'launcher.stdout.log', 'launcher.stderr.log'):
                if (stage / name).is_file():
                    with (output / name).open('xb') as f:
                        f.write((stage / name).read_bytes())
    print(json.dumps(receipt, indent=2))
    return receipt['returncode']


if __name__ == '__main__':
    raise SystemExit(main())
