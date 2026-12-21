"""New read-only saved-result audit owner; candidate until separately authorized."""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import sys
import tarfile
import time
import traceback

sys.dont_write_bytecode = True
SOURCES = {
    'audit_math.py': '2ff9ac7c9260ee3e79f1ae91a9d0c4dc601950fca86a31029d3c875ed6d95722',
    'audit_custody.py': 'eb63774e2073ef2c913c68d1c86a95bb2f570cbf9bbedb530c5cf9105919027a',
    'audit_saved.py': '307c906727efbccf7fe8a2ee944a000635f40c60c401ff77a27d96a8c37d24c3',
    'PROTOCOL_ZH.md': '681664bc00e6b9fd2aa7cacfacabe201a51966661aec1f94d1658fbb6334c180',
    'CANDIDATE_MANIFEST.json': 'a6be04d7048b66c21fa68ab2ce7e1678e140ce9b7d85e4cf1d6ce54e53882b54',
}
ARCHIVE = dict(bytes=10634636, sha256='f5b39e4988b643937cf2320418c2a565e4c24a7d2ae2674f2bb6137b605f6dd0')
INVENTORY = dict(bytes=210390, sha256='750b3bf5ac695e417edd53afb83897b2983263585a281bd0a028d3fed251706a')
OWNER = 'source/repo/research/ndu_completion_20261219/low_cost_control_20261220/hia_wrapper_v2_20261221/ownership.py'
OWNER_SHA = 'a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(path):
    h, length = hashlib.sha256(), 0
    with path.open('rb') as stream:
        for data in iter(lambda: stream.read(1 << 20), b''):
            h.update(data)
            length += len(data)
    return dict(bytes=length, sha256=h.hexdigest())


def dump(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write('\n')


def source_identity(root):
    result = {name: identity(root / name) for name in SOURCES}
    require(all(result[name]['sha256'] == digest for name, digest in SOURCES.items()), 'Fixed reviewed audit sources')
    return result


def unpack(archive, inventory, output):
    require(identity(archive) == ARCHIVE and identity(inventory) == INVENTORY, 'Original fixed archive and inventory')
    declared = json.loads(inventory.read_bytes())
    expected = declared['files']
    require(len(expected) == 1138 and declared['bytes'] == sum(v['bytes'] for v in expected.values()) == 91149536,
            'Exact fixed member inventory')
    require(shutil.disk_usage(output.parent).free >= 2 * declared['bytes'] + (64 << 20), 'Fresh unpack disk reserve')
    output.mkdir(mode=0o700, exist_ok=False)
    seen = set()
    with tarfile.open(archive, 'r|xz') as packed:
        for member in packed:
            name, relative = member.name, PurePosixPath(member.name)
            require(member.isfile() and not member.islnk() and not member.issym()
                    and not relative.is_absolute() and '..' not in relative.parts and '\\' not in name
                    and relative.as_posix() == name and name not in seen and name in expected,
                    'Only unique, declared regular members without path traversal')
            require(member.size == expected[name]['bytes'], 'Declared member byte extent')
            target = output / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            require(all(not p.is_symlink() for p in (target, *target.parents)), 'No symlink extraction components')
            digest, count = hashlib.sha256(), 0
            with packed.extractfile(member) as source, target.open('xb') as destination:
                for data in iter(lambda: source.read(1 << 20), b''):
                    count += len(data)
                    require(count <= member.size, 'Bounded member copy')
                    digest.update(data)
                    destination.write(data)
            require(dict(bytes=count, sha256=digest.hexdigest()) == expected[name]
                    and identity(target) == expected[name], 'Streamed member and independent readback')
            seen.add(name)
    require(seen == set(expected) and identity(archive) == ARCHIVE and identity(inventory) == INVENTORY,
            'Whole fixed archive, exact complete members and unchanged inputs')
    return dict(members=len(seen), bytes=declared['bytes'], archive=ARCHIVE, inventory=INVENTORY)


def main():
    parser = argparse.ArgumentParser(__doc__)
    for name in ('source', 'archive', 'inventory', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--outer-manifest-sha256', required=True)
    parser.add_argument('--reviewed-publication', required=True)
    args = parser.parse_args()
    source, output, archive, inventory = (getattr(args, name).resolve() for name in ('source', 'output', 'archive', 'inventory'))
    require(len(args.reviewed_publication) == 40 and all(c in '0123456789abcdef' for c in args.reviewed_publication),
            'Parent-provided reviewed publication identifier')
    require(not output.is_relative_to(source) and not source.is_relative_to(output)
            and not archive.is_relative_to(output) and not inventory.is_relative_to(output), 'Independent new output')
    output.mkdir(parents=True, mode=0o700, exist_ok=False)
    started, owner, failed = time.monotonic(), None, True
    record = dict(schema='hepta.raw96.r2.saved-audit-outer.v2', command=sys.argv,
        reviewed_publication=args.reviewed_publication, science_publication='569457c6228035d18fb0c4bfd80e0d13538eab03',
        publication_scope='Parent verified publication bytes; this process enforces fixed source hashes',
        started_utc=datetime.now(timezone.utc).isoformat(), automatic_retry=False, output_complete=False,
        audit_wait_limit_seconds=300, wait_scope='Audit leader only; unpack/hashing and owned cleanup are separate',
        scientific_compilation=False, scientific_native_execution=False, model_execution=False,
        external_runtime_terminal_required=True)
    dump(output / 'START.json', record)
    journal_errors, event_memory, journal = [], [], None
    try:
        journal = (output / 'events.jsonl').open('x', encoding='utf-8')
    except BaseException:
        journal_errors.append(traceback.format_exc())

    def emit(value):
        entry = dict(elapsed_seconds=time.monotonic() - started, **value)
        event_memory.append(entry)
        if journal_errors:
            return
        try:
            journal.write(json.dumps(entry, sort_keys=True) + '\n')
            journal.flush()
            os.fsync(journal.fileno())
        except BaseException:
            journal_errors.append(traceback.format_exc())
    try:
        require(not journal_errors, 'Journal could not be opened')
        require(sys.version_info[:3] == (3, 12, 3) and sys.platform == 'linux', 'Declared ROG Python 3.12.3/Linux')
        outer_manifest = source / 'OUTER_V2_CANDIDATE_MANIFEST.json'
        require(identity(outer_manifest)['sha256'] == args.outer_manifest_sha256, 'Reviewed outer manifest')
        manifest = json.loads(outer_manifest.read_bytes())
        require(set(manifest['files']) == {'audit_outer_v2.py', 'OUTER_V2_PROTOCOL_ZH.md'}
                and Path(__file__).resolve() == source / 'audit_outer_v2.py', 'Actual outer and exact reviewed files')
        for name, value in manifest['files'].items():
            require(identity(source / name) == value, 'Reviewed outer source/protocol identity')
        record['outer_manifest'] = identity(outer_manifest)
        record['outer_files_before'] = manifest['files']
        record['source_before'] = source_identity(source)
        record['unpack'] = unpack(archive, inventory, output / 'bundle')
        helper = output / 'bundle' / OWNER
        require(identity(helper)['sha256'] == OWNER_SHA, 'Qualified ownership helper bytes')
        spec = importlib.util.spec_from_file_location('raw96_saved_audit_owner', helper)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        owner = module.Owner(emit)
        owner.prepare()
        require(not journal_errors, 'Journal failed after prepare')
        command = [sys.executable, '-B', str(source / 'audit_saved.py'), '--bundle', str(output / 'bundle'),
                   '--archive', str(archive), '--inventory', str(inventory), '--output', str(output / 'audit')]
        record['child_command'] = command
        with (output / 'audit.stdout').open('xb') as stdout, (output / 'audit.stderr').open('xb') as stderr:
            owner.launch(command, stdout, stderr)
            require(not journal_errors, 'Journal failed after launch')
            record['timed_out'] = owner.wait_leader(300)
        failed = record['timed_out']
    except BaseException:
        failed = True
        record['first_failure'] = traceback.format_exc()
        emit(dict(event='audit_outer_failure', failure=record['first_failure']))
    if owner is not None and owner.process is not None:
        try:
            record['group_cleanup'] = owner.terminate_group_once()
        except BaseException:
            failed = True
            record['group_cleanup_failure'] = traceback.format_exc()
        terminal = None
        try:
            terminal = owner.observe_leader()
            deadline = time.monotonic() + 5
            while terminal is None and time.monotonic() < deadline:
                time.sleep(0.01)
                terminal = owner.observe_leader()
        except BaseException:
            failed = True
            record['terminal_observation_failure'] = traceback.format_exc()
        finally:
            try:
                record['actual_popen_wait_return'] = owner.reap_leader()
                require(terminal is not None and terminal.si_pid == owner.process.pid, 'Kernel terminal observed before actual wait')
                record['kernel_terminal'] = {k: getattr(terminal, k) for k in ('si_pid', 'si_uid', 'si_signo', 'si_status', 'si_code')}
                require(terminal.si_code in (os.CLD_EXITED, os.CLD_KILLED, os.CLD_DUMPED), 'Known terminal kind')
                expected = terminal.si_status if terminal.si_code == os.CLD_EXITED else -terminal.si_status
                record['kernel_expected_returncode'] = expected
                require(record['actual_popen_wait_return'] == expected, 'Actual Popen.wait agrees with kernel terminal')
            except BaseException:
                failed = True
                record['wait_failure'] = traceback.format_exc()
        try:
            record['descendant_cleanup'] = owner.drain_adopted()
        except BaseException:
            failed = True
            record['descendant_failure'] = traceback.format_exc()
        cleanup = record.get('descendant_cleanup', {})
        record['output_complete'] = (owner.reaped and cleanup.get('complete') is True
            and cleanup.get('final_waitid') == 'ECHILD' and cleanup.get('observed') == [])
        failed |= record.get('actual_popen_wait_return') != 0 or not record['output_complete']
    else:
        record['no_audit_child_created'] = True
    try:
        record['source_after'] = source_identity(source)
        require(record['source_after'] == record['source_before'] and identity(archive) == ARCHIVE
                and identity(inventory) == INVENTORY, 'Audit and retained archive remain unchanged')
        record['outer_files_after'] = {name: identity(source / name) for name in manifest['files']}
        require(record['outer_files_after'] == record['outer_files_before']
                and identity(outer_manifest) == record['outer_manifest'], 'Outer source and manifest unchanged')
        if not failed:
            child = json.loads((output / 'audit/AUDIT.json').read_bytes())
            require(child['passed'] is True and child['exit_code'] == 0, 'Successful independently checked audit result')
            child_manifest = json.loads((output / 'audit/MANIFEST.json').read_bytes())['files']
            actual = {p.name: identity(p) for p in (output / 'audit').iterdir() if p.name != 'MANIFEST.json'}
            require(actual == child_manifest, 'Complete audit artifact manifest')
            record['audit'] = dict(result=identity(output / 'audit/AUDIT.json'),
                                  manifest=identity(output / 'audit/MANIFEST.json'), counts=child['counts'], assertions=child['assertions'])
    except BaseException:
        failed = True
        record['final_identity_or_result_failure'] = traceback.format_exc()
    process_outputs_closed = record['output_complete']
    emit(dict(event='audit_outer_finalization', process_outputs_closed=process_outputs_closed,
              gates_passed_before_journal_close=not failed))
    journal_close_confirmed = False
    try:
        if journal is not None:
            journal.close()
            require(journal.closed, 'Journal close was not confirmed')
            journal_close_confirmed = True
    except BaseException:
        journal_errors.append(traceback.format_exc())
    failed |= bool(journal_errors) or not journal_close_confirmed
    complete = process_outputs_closed and journal_close_confirmed and not journal_errors
    record.update(passed=not failed, exit_code=int(failed), output_complete=bool(complete),
                  process_outputs_closed=process_outputs_closed, snapshot_only=not complete,
                  journal_events=event_memory, journal_errors=journal_errors,
                  journal_close_confirmed=journal_close_confirmed,
                  elapsed_seconds=time.monotonic() - started, ended_utc=datetime.now(timezone.utc).isoformat())
    dump(output / 'RESULT.json', record)
    files = {p.relative_to(output).as_posix(): identity(p) for p in sorted(output.rglob('*')) if p.is_file()}
    dump(output / 'MANIFEST.json', dict(output_complete=record['output_complete'], files=files))
    print(json.dumps({k: record[k] for k in ('passed', 'exit_code', 'output_complete', 'elapsed_seconds')}), flush=True)
    return record['exit_code']


if __name__ == '__main__':
    raise SystemExit(main())
