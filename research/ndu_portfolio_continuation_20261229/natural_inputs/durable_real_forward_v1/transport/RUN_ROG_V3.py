"""One frozen real-model qualification; retain every outcome and private artifact."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import time
import traceback


FREEZE_SHA = '4cf30d8bdc46b5c00b7950043d19ffcf1cd5e015d4b69e21da106c27bd1dfcb8'
MANIFEST_SHA = 'b6d2861c39b179be92944c1842d0c64b5b23891ef7f0e81fa43b5845c487b998'
BASE = Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust')
CONTINUATION = BASE/'continuation-20261229'
REPO = CONTINUATION/'durable_real_forward_candidate_v1/repo'
PACKAGE = REPO/'research/ndu_portfolio_continuation_20261229/natural_inputs/durable_real_forward_v1'
INPUTS = BASE/'private-inputs/forward-process-20261229-v1'
PYTHON = '/home/qian-qi/ndu-hcsn-graph-env-282018-r330-v1/.venv/bin/python'
FREEZE = PACKAGE/'SOURCE_FREEZE.json'
MEMORY = 2147483648
DEADLINE = 120


def identity(path):
    digest = hashlib.sha256()
    size = 0
    with Path(path).open('rb') as handle:
        for chunk in iter(lambda: handle.read(1024*1024), b''):
            digest.update(chunk)
            size += len(chunk)
    return dict(bytes=size, sha256=digest.hexdigest())


def write_json(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'wb') as handle:
        handle.write(raw)
    return identity(path)


def cgroup_snapshot():
    rows = Path('/proc/self/cgroup').read_text().splitlines()
    relative = next(row.split(':', 2)[2] for row in rows if row.startswith('0::'))
    target = Path('/sys/fs/cgroup')/relative.lstrip('/')
    if not target.is_dir():
        raise RuntimeError('unified process-tree cgroup unavailable')
    names = ('memory.max', 'memory.peak', 'memory.current', 'memory.events',
             'cpu.max', 'cgroup.procs')
    return dict(path=str(target), fields={name:(target/name).read_text().strip() for name in names})


def inventory(output):
    rows = []
    for path in sorted(output.rglob('*')):
        if path.is_symlink():
            raise RuntimeError('unexpected artifact symlink')
        if path.is_file():
            relative = path.relative_to(output).as_posix()
            private = 'private_state_fixtures' in path.relative_to(output).parts
            private = private or path.suffix in ('.pt', '.sqlite', '.db')
            rows.append(dict(path=relative, visibility='private' if private else 'public_metadata',
                             **identity(path)))
    return rows


def live_group(cgroup_path, pgid):
    """Inspect only this owned cgroup; frozen children inherit one session/group."""
    result = []
    for token in (Path(cgroup_path)/'cgroup.procs').read_text().split():
        pid = int(token)
        try:
            raw = (Path('/proc')/str(pid)/'stat').read_text()
        except (FileNotFoundError, ProcessLookupError):
            continue
        fields = raw[raw.rfind(')')+2:].split()
        if int(fields[2]) == pgid:
            if int(fields[3]) != pgid:
                raise RuntimeError('owned process group changed session')
            if fields[0] != 'Z':
                result.append(pid)
    return sorted(result)


def stop_owned_group(process, cgroup_path):
    before = live_group(cgroup_path, process.pid)
    if before:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    code = process.wait(timeout=5)
    deadline = time.monotonic()+5
    remaining = live_group(cgroup_path, process.pid)
    while remaining and time.monotonic() < deadline:
        time.sleep(0.02)
        remaining = live_group(cgroup_path, process.pid)
    if remaining:
        raise RuntimeError('owned scientific process group still has live descendants')
    return dict(group_id=process.pid,live_before=before,live_after=remaining,
        leader_exit_code=code,scope='owned cgroup and inherited scientific session',
        zombie_entries_are_nonexecuting=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    parser.add_argument('--routing-evidence', required=True)
    parser.add_argument('--routing-sha256', required=True)
    args = parser.parse_args()
    os.umask(0o077)
    output = Path(args.output).absolute()
    output.mkdir(parents=True, mode=0o700, exist_ok=False)
    began = time.monotonic()
    receipt = dict(schema='hepta.durable-real-rog-execution.v1',
        source_freeze_sha256=FREEZE_SHA, input_manifest_sha256=MANIFEST_SHA,
        limits=dict(scientific_process_tree_seconds=DEADLINE,
            cpu_affinity=2, cpu_quota_percent=200, process_tree_memory_max_bytes=MEMORY,
            child_per_process_as_bytes=MEMORY, child_wait_seconds=45,
            torch_threads=2, interop_threads=1),
        training_updates=0, launch_count=0, scientific_exit_code=None,
        timed_out=False, error=None, passed=False)
    process = None
    try:
        affinity = sorted(os.sched_getaffinity(0))
        if len(affinity) < 2:
            raise RuntimeError('two CPU frozen profile unavailable')
        os.sched_setaffinity(0, set(affinity[:2]))
        before = cgroup_snapshot()
        maximum = before['fields']['memory.max']
        quota, period = before['fields']['cpu.max'].split()
        if maximum != str(MEMORY) or quota == 'max' or int(quota) != 2*int(period):
            raise RuntimeError('process-tree cgroup differs from frozen resource contract')
        receipt['cgroup_before'] = before
        receipt['supervisor_cpu_affinity'] = sorted(os.sched_getaffinity(0))
        receipt['source_freeze_identity'] = identity(FREEZE)
        receipt['input_manifest_identity'] = identity(INPUTS/'INPUT_MANIFEST.json')
        receipt['routing_evidence'] = dict(path=str(Path(args.routing_evidence).absolute()),
                                           **identity(args.routing_evidence))
        if (receipt['source_freeze_identity']['sha256'] != FREEZE_SHA
                or receipt['input_manifest_identity']['sha256'] != MANIFEST_SHA
                or receipt['routing_evidence']['sha256'] != args.routing_sha256):
            raise RuntimeError('frozen source, input or routing identity mismatch')
        routing = json.loads(Path(args.routing_evidence).read_bytes())
        if routing.get('selected_execution_host') != 'rog':
            raise RuntimeError('routing evidence does not select this host')
        command = [PYTHON, '-B', str(PACKAGE/'qualify_real_durable.py'),
            '--repo', str(REPO), '--private-inputs', str(INPUTS),
            '--manifest-sha256', MANIFEST_SHA, '--output', str(output/'results'),
            '--source-freeze', str(FREEZE), '--freeze-sha256', FREEZE_SHA]
        environment = os.environ.copy()
        environment.update(OMP_NUM_THREADS='2', MKL_NUM_THREADS='2',
            OPENBLAS_NUM_THREADS='2', NUMEXPR_NUM_THREADS='2',
            PYTHONDONTWRITEBYTECODE='1', PYTHONHASHSEED='0')
        receipt['command'] = command
        launch = time.monotonic()
        with (output/'science.stdout.log').open('xb') as stdout, (output/'science.stderr.log').open('xb') as stderr:
            process = subprocess.Popen(command, cwd=str(REPO), env=environment,
                stdout=stdout, stderr=stderr, start_new_session=True)
            receipt['launch_count'] = 1
            receipt['scientific_pid'] = process.pid
            try:
                code = process.wait(timeout=DEADLINE)
            except subprocess.TimeoutExpired:
                receipt['timed_out'] = True
                code = None
        receipt['scientific_exit_code'] = code
        receipt['scientific_wall_seconds'] = time.monotonic()-launch
    except BaseException as exc:
        receipt['error'] = dict(type=type(exc).__name__, message=str(exc),
                                traceback=traceback.format_exc())
    finally:
        if process is not None:
            try:
                receipt['group_cleanup'] = stop_owned_group(process,receipt['cgroup_before']['path'])
                receipt['scientific_exit_code'] = receipt['group_cleanup']['leader_exit_code']
            except BaseException as exc:
                receipt['passed'] = False
                receipt['cleanup_error'] = dict(type=type(exc).__name__,message=str(exc))
        if process is not None and 'cleanup_error' not in receipt:
            receipt['process_tree_stopped_wall_seconds'] = time.monotonic()-launch
            try:
                receipt['stdout'] = identity(output/'science.stdout.log')
                receipt['stderr'] = identity(output/'science.stderr.log')
                qualified = output/'results/QUALIFICATION.json'
                if qualified.exists():
                    receipt['qualification_identity'] = identity(qualified)
                    report = json.loads(qualified.read_bytes())
                    receipt['qualification_passed'] = report.get('passed') is True
                receipt['artifact_reads_after_process_group_stopped'] = True
            except BaseException as exc:
                receipt['artifact_read_error'] = dict(type=type(exc).__name__,message=str(exc))
        receipt['passed'] = (receipt['scientific_exit_code'] == 0
            and not receipt['timed_out'] and receipt['error'] is None
            and receipt.get('qualification_passed') is True
            and 'cleanup_error' not in receipt and 'artifact_read_error' not in receipt)
        try:
            receipt['cgroup_after'] = cgroup_snapshot()
        except BaseException as exc:
            receipt['passed'] = False
            receipt['resource_observation_error'] = dict(type=type(exc).__name__,message=str(exc))
        receipt['supervisor_identity'] = identity(__file__)
        try:
            if 'cleanup_error' in receipt:
                raise RuntimeError('artifact inventory skipped: live process termination unconfirmed')
            artifacts = inventory(output)
            receipt['artifact_inventory'] = write_json(output/'ARTIFACT_INVENTORY.json',
                dict(schema='hepta.durable-real-artifact-inventory.v1',files=artifacts,
                     private_artifacts_retained=True, raw_tensor_bytes_in_public=False))
            receipt['artifact_file_count'] = len(artifacts)
        except BaseException as exc:
            receipt['passed'] = False
            receipt['inventory_error'] = dict(type=type(exc).__name__,message=str(exc))
        receipt['complete_supervisor_wall_seconds'] = time.monotonic()-began
        receipt_id = write_json(output/'ROG_RUN_RECEIPT.json',receipt)
        print(json.dumps(dict(passed=receipt['passed'], launch_count=receipt['launch_count'],
            scientific_exit_code=receipt['scientific_exit_code'],timed_out=receipt['timed_out'],
            receipt=receipt_id,output=str(output))),flush=True)
    return 0 if receipt['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
