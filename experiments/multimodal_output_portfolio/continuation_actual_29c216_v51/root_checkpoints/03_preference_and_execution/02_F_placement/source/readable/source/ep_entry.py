"""Bounded once CPU unit for fresh-forward or explicit projection-replay stages.

This entry does not itself admit any cloud provider profile. Root must bind
the actual source/environment/asset and normal contract before launching it.
No downloads, target reads, model updates, retries or new NDU computation.
"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import traceback
import zipfile

from ep_bootstrap import checked_file, parse, source_after
from ep_boundary import canonical, identity, need
from desktop_performance import Checkpoints, snapshot as performance_snapshot

ENTRY = float(os.environ["HEPTA_PROJECTION_SCIENCE_START"])
if not 0 <= time.monotonic() - ENTRY < 1200:
    raise ValueError("Original new scientific-child work deadline")
WORK, CLOSE, TOTAL = 1200, 180, 1380
ARCHIVE_CAP = 96 << 20
EXECUTION_CONTRACT = 'ndu.encoder-projection.desktop-placement-cpu1380-as16g-art96m.v2'


class WorkExpired(BaseException):
    pass


class Budget:
    def __init__(self):
        self.closing = False
        self.observer = None
        self.close_deadline = None
        self.deadline = ENTRY + WORK
        signal.signal(signal.SIGALRM, self.alarm)
        self.arm()

    def arm(self):
        left = self.deadline - time.monotonic()
        if left <= 0:
            self.alarm(None, None)
        signal.setitimer(signal.ITIMER_REAL, max(0.000001, left))

    def close(self):
        if not self.closing:
            if self.close_deadline is None:
                self.close_deadline = min(ENTRY + TOTAL, time.monotonic() + CLOSE)
            self.deadline = self.close_deadline
            self.closing = True
            self.arm()
        self.check()

    def alarm(self, _signal, _frame):
        if self.closing:
            if time.monotonic() >= self.deadline:
                os._exit(124)
            self.arm()
            return
        self.close()
        raise WorkExpired('Fixed encoder-unit work deadline reached; no retry')

    def time_check(self):
        if time.monotonic() >= self.deadline:
            self.alarm(None, None)

    def check(self):
        self.time_check()
        if not self.closing and self.observer is not None:
            self.observer()
        self.time_check()


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def put(path, raw, cap):
    need(type(raw) is bytes and len(raw) <= cap, 'Bounded complete original output')
    path = Path(path)
    absent, parent = [], path.parent
    while not parent.exists():
        absent.append(parent)
        parent = parent.parent
    need(parent.is_dir() and not parent.is_symlink(), 'Owned nonsymlink output namespace')
    for directory in reversed(absent):
        directory.mkdir(exist_ok=False)
        sync_directory(directory.parent)
        sync_directory(directory)
    with path.open('xb') as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    need(checked_file(path, cap=cap) == raw, 'Full original write/readback')
    sync_directory(path.parent)
    return identity(raw)


def file_pin(path, check):
    check()
    need(not path.is_symlink(), 'No output symlink')
    digest, length = sha256(), 0
    with path.open('rb') as handle:
        first = os.fstat(handle.fileno())
        need(stat.S_ISREG(first.st_mode) and first.st_nlink == 1
             and first.st_size <= ARCHIVE_CAP, 'Bounded regular original output')
        while True:
            check()
            piece = handle.read(1 << 20)
            if not piece:
                break
            digest.update(piece)
            length += len(piece)
        last = os.fstat(handle.fileno())
    token = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(token(first) == token(last) and length == first.st_size, 'Full stable output EOF')
    return {'bytes': length, 'sha256': digest.hexdigest()}


def archive(output, budget):
    paths = sorted(p for p in output.rglob('*') if p.is_file())
    need(len(paths) <= 256, 'Fixed complete member count cap')
    rows = {p.relative_to(output).as_posix(): file_pin(p, budget.check) for p in paths}
    need(sum(v['bytes'] for v in rows.values()) <= ARCHIVE_CAP - (1 << 20),
         'Raw members leave explicit ZIP structure space')
    put(output / 'FILE_MANIFEST.json', canonical({'schema': 'ndu.encoder-unit.files.v1', 'files': rows}), 1 << 20)
    rows['FILE_MANIFEST.json'] = file_pin(output / 'FILE_MANIFEST.json', budget.check)
    target = output.with_name(output.name + '.original.zip')
    with zipfile.ZipFile(target, 'x', compression=zipfile.ZIP_STORED, allowZip64=False) as handle:
        for name, pin in rows.items():
            budget.check()
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.external_attr = (stat.S_IFREG | 0o444) << 16
            with (output / name).open('rb') as src, handle.open(info, 'w') as dst:
                digest, count = sha256(), 0
                while True:
                    budget.check()
                    piece = src.read(1 << 20)
                    if not piece:
                        break
                    dst.write(piece)
                    digest.update(piece)
                    count += len(piece)
                    need(target.stat().st_size <= ARCHIVE_CAP, 'Hard complete ZIP byte cap')
                need({'bytes': count, 'sha256': digest.hexdigest()} == pin,
                     'Original member unchanged during archive')
    with target.open('rb') as file:
        os.fsync(file.fileno())
    sync_directory(target.parent)
    pin = file_pin(target, budget.check)
    need(pin['bytes'] <= ARCHIVE_CAP, 'Final hard ZIP byte cap')
    with zipfile.ZipFile(target, 'r') as handle:
        need(handle.namelist() == list(rows), 'All and only original archive members')
        for name, wanted in rows.items():
            with handle.open(name, 'r') as src:
                digest, count = sha256(), 0
                while True:
                    budget.check()
                    chunk = src.read(1 << 20)
                    if not chunk:
                        break
                    count += len(chunk)
                    digest.update(chunk)
                need({'bytes': count, 'sha256': digest.hexdigest()} == wanted,
                     'Full ZIP SHA/CRC/EOF readback')
    return {'path': str(target), **pin, 'members': len(rows), 'complete_readback': True}


def main():
    budget = Budget()
    resource.setrlimit(resource.RLIMIT_AS, (16 << 30, 16 << 30))
    resource.setrlimit(resource.RLIMIT_CPU, (1260, 1320))
    resource.setrlimit(resource.RLIMIT_FSIZE, (ARCHIVE_CAP, ARCHIVE_CAP))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    output = session = observations = None
    outcome, code = {'schema': 'ndu.encoder-unit.result.v1', 'passed': False}, 1
    try:
        args_in = sys.argv[1:]
        if len(args_in) == 1 and Path(args_in[0]).is_absolute() and Path(args_in[0]).resolve() == Path(__file__).resolve():
            args_in = []
        parser = argparse.ArgumentParser()
        parser.add_argument('--binding', required=True)
        parser.add_argument('--binding-sha256', required=True)
        args = parser.parse_args(args_in)
        root = Path(__file__).resolve().parents[1]
        original = checked_file(Path(args.binding), cap=1 << 20)
        need(sha256(original).hexdigest() == args.binding_sha256, 'Complete external actual input binding')
        binding = parse(original)
        need(set(binding) == {'schema', 'source_manifest_sha256', 'execution_authorized',
             'stage', 'output_name', 'cpu_execution_contract', 'input'}
             and binding['schema'] == 'ndu.encoder-unit.binding.v1'
             and binding['execution_authorized'] is True
             and binding['cpu_execution_contract'] == EXECUTION_CONTRACT
             and binding['stage'] in ('forward', 'replay')
             and binding['output_name'] == binding['stage'] + '_once_v1',
             'Explicit once CPU unit, not cloud admission by name')
        source_sha = binding['source_manifest_sha256']
        before = source_after(root, source_sha)
        output = Path.cwd().resolve() / binding['output_name']
        output.mkdir(exist_ok=False)
        sync_directory(output.parent)
        observations = Checkpoints(output, ENTRY, lambda: session, budget.time_check)
        budget.observer = observations.checkpoint
        observations.mark('scientific_entry_source_copy_begin')
        put(output / 'BINDING.original.json', original, 1 << 20)
        put(output / 'SOURCE_MANIFEST.original.json', checked_file(root / 'SOURCE_MANIFEST.json'), 2 << 20)
        put(output / 'SOURCE_BEFORE.json', canonical(before), 1 << 20)
        for name, pin in before.items():
            budget.check()
            put(output / 'source' / name, checked_file(root / name, pin), 4 << 20)
        observations.mark('scientific_entry_source_copy_complete')
        inputs = binding['input']
        if binding['stage'] == 'forward':
            need(set(inputs) == {'model_root', 'packet_identity', 'observed'}
                 and type(inputs['observed']) is list and len(inputs['observed']) == 4,
                 'Original one-packet four observed inputs only')
            payloads = []
            for mode, item in enumerate(inputs['observed']):
                need(set(item) == {'mode', 'file'} and type(item['mode']) is int
                     and item['mode'] == mode, 'Frozen four-mode order')
                row = item['file']
                need(set(row) == {'path', 'bytes', 'sha256'}, 'Full observed file identity')
                raw = checked_file(Path(row['path']), {k: row[k] for k in ('bytes', 'sha256')}, cap=32768)
                put(output / ('observed_%d.original.bin' % mode), raw, 32768)
                payloads.append(raw)
            observations.mark('observed_payloads_complete_model_environment_open_begin')
            from ep_projection import LiveProjection
            session = LiveProjection(root, source_sha, inputs['model_root'], output / 'returns', deadline_check=budget.check)
            observations.mark('model_environment_open_complete_four_mode_forward_begin')
            ticket = session.forward(inputs['packet_identity'], tuple(payloads))
            observations.mark('four_mode_forward_complete')
            put(output / 'VALUE_TICKET.json', canonical(ticket), 1 << 20)
            observations.mark('forward_seal_full_identity_and_typed_readback_begin')
            finish = session.seal_forward()
            observations.mark('forward_seal_full_identity_and_typed_readback_complete')
            put(output / 'FORWARD_REPORT.json', canonical(finish['report']), 1 << 20)
            put(output / 'FULL_TYPED_READBACK.json', canonical(finish['complete_typed_readback']), 2 << 20)
            outcome.update(stage='forward', value_ticket_sha256=ticket['ticket_sha256'],
                foundation_forwards=4, projection_replays=0, shared_vjps=0,
                named_boundary_calls=12, typed_captures=42, typed_frames=44)
        else:
            need(set(inputs) == {'forward_store', 'forward_report', 'forward_journal', 'cotangent_ticket'},
                 'Explicit original fresh-forward evidence and new NDU cotangent')
            saved = {}
            for field in ('forward_report', 'cotangent_ticket'):
                row = inputs[field]
                need(set(row) == {'path', 'bytes', 'sha256'}, 'Complete original upstream metadata pin')
                raw = checked_file(Path(row['path']), {k: row[k] for k in ('bytes', 'sha256')}, cap=1 << 20)
                put(output / (field + '.original.json'), raw, 1 << 20)
                saved[field] = parse(raw)
            from ep_replay import run_saved_projection_vjp
            returned = run_saved_projection_vjp(root, source_sha, inputs['forward_store'],
                saved['forward_report'], inputs['forward_journal'], saved['cotangent_ticket'],
                output / 'returns', deadline_check=budget.check)
            summary = {k: v for k, v in returned['result'].items() if k != 'gradient_f32le'}
            summary['full_gradient_location'] = 'returns journal: replay_gradient_complete'
            put(output / 'GRADIENT_RETURN_REFERENCE.json', canonical(summary), 1 << 20)
            put(output / 'FULL_TYPED_READBACK.json', canonical(returned['complete_typed_readback']), 2 << 20)
            outcome.update(stage='replay', value_ticket_sha256=summary['value_ticket_sha256'],
                foundation_forwards=0, projection_replays=4, shared_vjps=1,
                named_boundary_calls=9, typed_captures=29, typed_frames=29,
                gradient_words=summary['gradient_words'])
        observations.mark('source_after_begin')
        after = source_after(root, source_sha)
        need(after == before, 'All own source bytes unchanged')
        put(output / 'SOURCE_AFTER.json', canonical(after), 1 << 20)
        outcome.update(passed=True, source_manifest_sha256=source_sha,
            target_reads=0, model_updates=0, whole_IEEE_gradient_claimed=False,
            actual_cloud_profile_independently_admitted_here=False,
            resource_limits={'work_seconds': WORK, 'closing_seconds': CLOSE, 'total_seconds': TOTAL,
                'cpu_soft_seconds': 1260, 'cpu_hard_seconds': 1320, 'as_bytes': 16 << 30,
                'cpu_affinity_count': 1, 'artifact_bytes': ARCHIVE_CAP})
        observations.mark('all_original_success_gates_complete')
        code = 0
    except BaseException as error:
        code = 1
        budget.close()
        outcome.update(passed=False, error={'type': type(error).__name__, 'message': str(error),
                                          'traceback': traceback.format_exc()})
        if observations is not None:
            try:
                observations.mark('failure_before_prefix_close')
            except BaseException as secondary:
                outcome['observation_failure'] = repr(secondary)
        if session is not None and not session.closed:
            try:
                session.close_failed()
            except BaseException as secondary:
                outcome['prefix_close_error'] = repr(secondary)
    budget.close()
    artifact = None
    try:
        if output is not None:
            if observations is not None:
                try:
                    observations.mark('closing_before_full_archive')
                    outcome['execution_observation'] = observations.finish()
                except BaseException as error:
                    code = 1
                    outcome['passed'] = False
                    outcome['observation_close_error'] = {'type': type(error).__name__, 'message': str(error)}
            budget.observer = None
            put(output / 'RESULT.json', canonical(outcome), 1 << 20)
            artifact = archive(output, budget)
        budget.check()
    except BaseException as error:
        code = 1
        outcome['passed'] = False
        outcome['archive_error'] = {'type': type(error).__name__, 'message': str(error)}
    budget.check()
    receipt = {'schema': 'ndu.encoder-unit.receipt.v1', 'exit_code': code,
               'passed': code == 0 and outcome['passed'] and artifact is not None,
               'artifact': artifact, 'wall_seconds': time.monotonic() - ENTRY,
               'execution_observation_after_archive': performance_snapshot('after_archive_before_receipt_write', ENTRY),
               'measurement_excludes_final_receipt_write': True}
    if output is not None:
        put(output.with_name(output.name + '.RECEIPT.json'), canonical(receipt), 1 << 20)
    print(canonical(receipt).decode(), flush=True)
    budget.check()
    os._exit(code)


if __name__ == '__main__':
    main()
