#!/usr/bin/env python3
"""Read-only final directory gate; no HIA, oracle, numeric or model imports.

A reviewer pins the original H start request and authoritative completed status.
This program checks those exact bytes; it does not authenticate a copied status
independently of the reviewer/connector that supplied its pin.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time

LIMIT = 32 * 1024 * 1024
FILE_LIMIT = 8 * 1024 * 1024
MAX_ENTRIES = 4096
SCHEMA = "hepta.bias3-owned.final-artifact-gate-request.v1"


def need(condition, message):
    if not condition:
        raise ValueError(message)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def identity(st):
    return [st.st_dev, st.st_ino, st.st_mode, st.st_uid, st.st_gid,
            st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns]


def absolute(path):
    p = Path(path)
    need(p.is_absolute() and str(p) == path and p.resolve(strict=True) == p,
         "ordinary absolute path with no symlink components")
    return p


def pinned(path, expected):
    p = absolute(path)
    before = p.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
         before.st_size <= FILE_LIMIT, "bounded single-link regular input")
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        need(identity(os.fstat(fd)) == identity(before), "input changed before open")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(FILE_LIMIT + 1)
        need(len(raw) <= FILE_LIMIT and identity(os.fstat(fd)) == identity(before),
             "input changed while read")
    finally:
        os.close(fd)
    need(identity(p.lstat()) == identity(before) and pin(raw) == expected,
         "input identity differs")
    return raw


def safe_relative(name):
    p = Path(name)
    need(type(name) is str and len(name.encode()) <= 1024 and not p.is_absolute()
         and p.parts and all(part not in ("", ".", "..") for part in p.parts)
         and str(p) == name, "ordinary relative member")
    return p


def snapshot(root, limit=LIMIT):
    """Complete stable read of a small ordinary directory; no mutation.

    The parameter exists for tiny boundary fixtures. The production entry calls
    this helper with the constant LIMIT and accepts no request limit override.
    """
    root = absolute(str(root))
    need(stat.S_ISDIR(root.lstat().st_mode), "output must be an ordinary directory")
    records, total = {}, 0
    def walk(fd, relative, depth):
        nonlocal total
        need(depth <= 32, "bounded directory depth")
        opened = os.fstat(fd)
        need(stat.S_ISDIR(opened.st_mode), "ordinary directory descriptor")
        key = str(relative) if relative.parts else "."
        records[key] = {"kind": "directory", "stat": identity(opened)}
        with os.scandir(fd) as entries:
            names = sorted(entry.name for entry in entries)
        for name in names:
            child_rel = relative / name
            safe_relative(str(child_rel))
            need(len(records) < MAX_ENTRIES, "bounded entry count")
            before = os.stat(name, dir_fd=fd, follow_symlinks=False)
            if stat.S_ISDIR(before.st_mode):
                child = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW |
                                os.O_CLOEXEC, dir_fd=fd)
                try:
                    need(identity(os.fstat(child)) == identity(before),
                         "directory changed before open")
                    walk(child, child_rel, depth + 1)
                finally:
                    os.close(child)
            else:
                need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
                     "symlink, hardlink or special output refused")
                total += before.st_size
                need(before.st_size <= FILE_LIMIT, "single output exceeds 8 MiB")
                need(total <= limit, "complete output including RESULT exceeds limit")
                child = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC,
                                dir_fd=fd)
                try:
                    need(identity(os.fstat(child)) == identity(before),
                         "file changed before open")
                    digest, seen = hashlib.sha256(), 0
                    while True:
                        chunk = os.read(child, 65536)
                        if not chunk:
                            break
                        seen += len(chunk)
                        need(seen <= before.st_size, "output grew during read")
                        digest.update(chunk)
                    need(seen == before.st_size and identity(os.fstat(child)) ==
                         identity(before), "output changed while read")
                    records[str(child_rel)] = {"kind": "file", "stat": identity(before),
                                              "bytes": seen, "sha256": digest.hexdigest()}
                finally:
                    os.close(child)
            need(identity(os.stat(name, dir_fd=fd, follow_symlinks=False)) ==
                 identity(before), "output entry changed after read")
        with os.scandir(fd) as entries:
            need(sorted(entry.name for entry in entries) == names,
                 "directory members changed during read")
        need(identity(os.fstat(fd)) == identity(opened), "directory changed during read")
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        before = root.lstat()
        need(identity(os.fstat(fd)) == identity(before), "root changed before scan")
        walk(fd, Path(), 0)
        need(identity(root.lstat()) == identity(before), "root changed after scan")
    finally:
        os.close(fd)
    return {"records": records, "total_regular_file_bytes": total,
            "regular_files": sum(row["kind"] == "file" for row in records.values()),
            "snapshot_sha256": hashlib.sha256(canonical(records)).hexdigest()}


def same_snapshots(first, second):
    need(first == second, "file set, size, metadata or payload changed between scans")


def terminal_gate(terminal, producer):
    need(terminal.get("job_id") == producer["job_id"] and
         terminal.get("launch_nonce") == producer["launch_nonce"], "producer identity")
    need(terminal.get("state") == "succeeded" and type(terminal.get("exit_code")) is int
         and terminal["exit_code"] == 0, "producer did not succeed")
    for key in ("output_complete", "output_durable", "terminal_publication_confirmed"):
        need(terminal.get(key) is True, "trusted terminal incomplete: " + key)
    need(terminal.get("cancelled") is False and terminal.get("timed_out") is False,
         "cancelled or timed out producer")


# Source fragment for GENERATE_GATE.py; not an executable module.
OPERATION = 'wsp25-3b67-native-bias3-owned-context-recovery-v3-q1'


def result_gate(result, protocol_pin):
    need(result.get('schema') == 'hepta.bias3-owned-roundtrip.result.v1' and
         result.get('passed') is True and result.get('phase') == 'complete' and
         result.get('protocol') == protocol_pin and result.get('operation_key') == OPERATION,
         'same completed owned producer')
    need(result.get('all_source_environment_and_inputs_after_match') is True and
         result.get('actual_candidate_provenance_passed') is True and
         result.get('actual_native_entrypoint_count') == 2 and
         result.get('active_leases_after') == 0 and
         result.get('database_closed_without_owner_cleanup') is True,
         'two actual calls and safe closed evidence')
    for name in ('failure', 'after_error', 'store_close_error'):
        need(not result.get(name), 'producer failure: ' + name)
    need(result.get('decision') is None and result.get('adoption_authority') is None and
         result.get('quality_evaluated') is False and result.get('production_adoption') is False,
         'mechanical roundtrip grants no quality/adoption authority')
    need(result.get('fresh_context_saved_inputs_passed') is True and
         result.get('fresh_admission_passed') is True and result.get('new_Core') == 2 and
         result.get('new_compile') == 2 and result.get('new_borrowed_native') == 2,
         'same bounded fresh-context admission before owned calls')
    need(result.get('fresh_context_api_attempts') == {'artifact_requests': 1,
         'context_requests': 1, 'core_admission_requests': 1, 'emit_requests': 1,
         'encoding_check_requests': 1, 'evaluation_requests': 1}, 'one official admission chain')
    for name in ('checkpoint_writes', 'new_model', 'new_oracle', 'new_PMF', 'TEST_reads'):
        need(type(result.get(name)) is int and result[name] == 0, 'no new work: ' + name)


def assess(request, gate_path):
    need(request.get('schema') == SCHEMA and request.get('reviewed_authorized') is True
         and request.get('stage') == 'owned', 'reviewed single owned final gate')
    inputs = {}
    def read(spec):
        raw = pinned(spec['path'], {k: spec[k] for k in ('bytes', 'sha256')})
        inputs[spec['path']] = {k: spec[k] for k in ('bytes', 'sha256')}
        return raw
    need(request['gate_source']['path'] == str(gate_path.resolve()), 'actual frozen gate source')
    read(request['gate_source'])
    source = absolute(request['source_root'])
    root = absolute(request['output_root'])
    need(root == source / 'run_q1', 'fixed output path')
    receipt = Path(request['receipt_path'])
    need(receipt.is_absolute() and receipt.parent.resolve(strict=True) == receipt.parent
         and receipt != root and root not in receipt.parents and not receipt.exists(),
         'create-only receipt outside measured directory')
    start = json.loads(read(request['producer_start_request']))
    need(start.get('host') == 'rog' and start.get('idempotency_key') == OPERATION
         and start.get('cwd') == str(source) and start.get('executable') == '/usr/bin/python3',
         'original reviewed producer request')
    args = start['args']
    need(args[:4] == ['-I', '-S', '-B', str(source / 'RUN.py')] and len(args) == 14,
         'original producer argv')
    pairs = dict(zip(args[4::2], args[5::2]))
    need(len(pairs) == 5 and set(pairs) == {'--protocol', '--protocol-sha256', '--approval',
         '--approval-sha256', '--approval-bytes'}, 'original producer options')
    protocol_raw = read(request['protocol'])
    protocol = json.loads(protocol_raw)
    need(protocol['schema'] == 'hepta.bias3-owned-roundtrip.entry-protocol.v1'
         and protocol['status'] == 'frozen_actual_candidate_bound_not_run'
         and protocol['operation_key'] == OPERATION and
         pairs['--protocol'] == request['protocol']['path'] and
         pairs['--protocol-sha256'] == pin(protocol_raw)['sha256'], 'same source/actual contract')
    need(pairs['--approval'] == str(source / 'ROOT_SCIENTIFIC_ENTRY_APPROVAL.json'), 'approval path')
    approval = json.loads(read({'path': pairs['--approval'], 'bytes': int(pairs['--approval-bytes']),
                               'sha256': pairs['--approval-sha256']}))
    need(approval.get('approved') is True and approval.get('allowed_runs') == 1
         and approval.get('operation_key') == OPERATION and approval.get('protocol') == pin(protocol_raw)
         and approval.get('runner') == protocol['new_sources']['RUN.py']
         and approval.get('candidate_contract') == protocol['inputs']['CONTRACT.json']
         and approval.get('independently_verified_actual_candidate_and_original_producers') is True
         and approval.get('candidate_provenance') == protocol['candidate_provenance']
         and approval.get('owned_native_attempts_maximum') == 2
         and approval.get('fresh_context_admission_reviewed') is True
         and approval.get('execution_counts') == protocol['execution_counts']
         and approval.get('first_failure') == protocol['first_failure']
         and approval.get('production_adoption') is False, 'one approved actual mechanical roundtrip')
    terminal_gate(json.loads(read(request['producer_terminal'])), request['producer_identity'])
    manifest = json.loads(read(request['source_manifest']))
    need(request['source_manifest']['path'] == str(source / 'SOURCE_BUNDLE_MANIFEST.json')
         and manifest.get('schema') == 'hepta.bias3-owned.source-bundle-manifest.v1'
         and type(manifest.get('file_count')) is int
         and len(manifest['files']) == manifest['file_count']
         and 1 <= manifest['file_count'] <= 256, 'reviewed source-bundle manifest')
    for group in (manifest['files'], protocol['new_sources'], protocol['inputs']):
        for name, expected in group.items():
            read({'path': str(source / safe_relative(name)), **expected})
    read({'path': protocol['qualified_archive']['path'], **protocol['qualified_archive']['pin']})
    need(request['result']['path'] == str(root / 'RESULT.json'), 'final result in measured root')
    result_raw = read(request['result'])
    result = json.loads(result_raw)
    result_gate(result, pin(protocol_raw))
    provenance = json.loads(read({'path': str(root / 'CANDIDATE_PROVENANCE.json'),
                                  **result['candidate_provenance']}))
    need(provenance.get('passed') is True and
         provenance.get('source_chain') == protocol['candidate_provenance']
         and provenance.get('root_authentication_is_explicit_external_boundary') is True
         and provenance.get('quality_evaluated') is False and
         provenance.get('decision') is None and provenance.get('adoption_authority') is None,
         'actual saved candidate source chain, not caller-invented target words')
    component = json.loads(read({'path': str(root / 'component/COMPONENT_RESULT.json'),
                                 **result['component_result']}))
    need(component.get('passed') is True and component.get('cleanup_confirmed') is True
         and component.get('complete32_restore_passed') is True
         and component.get('actual_native_entrypoint_count') == 2
         and component.get('owned_invoke_attempts') == 2
         and component.get('pending_invocations_after') == [], 'completed returned-byte roundtrip')
    need(component.get('fresh_admission_passed') is True and
         component.get('new_Core') == component.get('new_compile') ==
         component.get('new_borrowed_native') == 2, 'component fresh admission counts')
    admission = json.loads(read({'path': str(root / 'component/context_refresh/ADMISSION_RESULT.json'),
                                 **component['fresh_admission_receipt']}))
    need(admission.get('passed') is True and admission.get('same_Core_object_ELF') is True
         and admission.get('native_metadata_only_context_changed') is True
         and admission.get('original_budget_unchanged') is True
         and admission.get('saved_non_candidate_refusal') is True
         and admission.get('fresh_context') == component.get('fresh_context')
         and admission.get('new_compile') == admission.get('new_Core') ==
             admission.get('new_borrowed_native') == 2, 'retained complete official admission')
    first, second = snapshot(root), snapshot(root)
    same_snapshots(first, second)
    need({k: second['records']['RESULT.json'][k] for k in ('bytes', 'sha256')} == pin(result_raw),
         'measured directory includes exact final RESULT')
    for path, expected in inputs.items():
        pinned(path, expected)
    return {'passed': True, 'complete_output_including_result_limit_bytes': LIMIT,
            'complete_output': second, 'producer_identity': request['producer_identity'],
            'inputs': inputs, 'input_pins_after': True,
            'scope': 'confirmed isolated owned mechanical roundtrip; no quality/adoption authority',
            'new_HIA_oracle_Core_native_model_calls': 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", required=True)
    parser.add_argument("--request-sha256", required=True)
    args = parser.parse_args()
    need(sys.flags.isolated and sys.flags.no_site, "use -I -S -B")
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU, (15, 20))
    resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 << 20, 8 << 20))
    def expire(*_):
        raise TimeoutError("metadata gate deadline")
    signal.signal(signal.SIGALRM, expire)
    signal.alarm(30)
    started = time.monotonic()
    request_path = absolute(args.request)
    request_raw = request_path.read_bytes()
    need(len(request_raw) <= 65536 and hashlib.sha256(request_raw).hexdigest() ==
         args.request_sha256, "exact request bytes")
    request = json.loads(request_raw)
    receipt = Path(request["receipt_path"])
    measured = Path(request["output_root"])
    need(receipt.is_absolute() and receipt.parent.resolve(strict=True) == receipt.parent and
         receipt != measured and measured not in receipt.parents, "external receipt location")
    result = {"schema": "hepta.bias3-owned.final-artifact-gate-result.v1", "passed": False,
              "request": pin(request_raw), "new_HIA_oracle_Core_native_model_calls": 0,
              "failure_artifacts_deleted": False, "automatic_rerun": False}
    try:
        result.update(assess(request, Path(__file__)))
        pinned(str(request_path), pin(request_raw))
    except BaseException as error:
        result.update(passed=False, error={"type": type(error).__name__, "message": str(error)})
    finally:
        signal.alarm(0)
        result["wall_seconds"] = time.monotonic() - started
        raw = canonical(result) + b"\n"
        need(len(raw) <= FILE_LIMIT, "bounded gate receipt")
        with receipt.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    print(json.dumps({"passed": result["passed"], "receipt": pin(raw)}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
