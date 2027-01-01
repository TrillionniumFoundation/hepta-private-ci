"""Read-only export of one completed formal job; never submit or alter a ledger.

The adapter constructs its dispatch dictionary in memory and retains its source
fields in SQLite. That dictionary is explicitly reconstructed here, never
represented as an original payload file. receipt_json and manifest_json are
exported as the original retained canonical strings, with their identity checked.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import stat
import time

ADAPTER = "ec12ada34cd268bc501ff94ebe28d8f49cc50bd624cdb7c723b14ce77447507d"
RUNNER = "e4d0b7b95735c95ee621e5ff6f69918199dd24bb688cc7f939734fe5efb1d34f"
OLD_JOB = "952a45d1-418c-466a-a8ae-fbf79072039e"
IDENTITY = ("job_id", "payload_sha256", "endpoint", "kernel_id", "session_id")


def canonical(v):
    return json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode()


def pin(b):
    return dict(bytes=len(b), sha256=hashlib.sha256(b).hexdigest())


def need(ok, text):
    if not ok:
        raise ValueError(text)


def read(p, cap=4 << 20):
    p = Path(p)
    need(p.is_absolute(), "absolute source")
    for q in (p, *p.parents):
        need(not q.is_symlink(), "no source symlink")
    with p.open("rb") as f:
        a = os.fstat(f.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and a.st_size <= cap,
             "bounded regular source")
        b = f.read(cap + 1)
        z = os.fstat(f.fileno())
    need((a.st_size, a.st_mtime_ns, a.st_ino) == (z.st_size, z.st_mtime_ns, z.st_ino)
         and len(b) == a.st_size, "stable source")
    return b


def create(p, b):
    fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(b)
        f.flush()
        os.fsync(f.fileno())
    return dict(path=str(p), **pin(b))


def main(a):
    start, cpu = time.monotonic(), time.process_time()
    root = Path(a.task_root)
    need(root.is_absolute() and a.phase in ("construct", "audit") and 0 <= a.index < 20,
         "fixed phase/index")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(root / 'source'))
    from resource_continuation import task_id
    request_id = task_id(a.phase, a.index)
    record_raw = read(Path(a.router_receipt))
    record = json.loads(record_raw)
    need(record["request_id"] == request_id and record["state"] == "COLLECTED"
         and record["account"] == "sunfo" and record["provider"] == "colab"
         and record["receipts"]["release"]["phase"] == "released",
         "unique completed original router task")
    job_id = record["adapter_job_id"]
    need(job_id != OLD_JOB and job_id, "different original job")
    account_config = Path('/home/qian-qi/.config/hepta-colab/accounts.json')
    account = json.loads(read(account_config))["accounts"]["sunfo"]
    account_id = hashlib.sha256(('colab:' + account['email'].strip().casefold()).encode()).hexdigest()
    need(account_id == record['account_identity_sha256'], "configured account identity")
    ledger_path = Path(account['state_dir']) / 'jobs' / 'jobs.sqlite3'
    need(ledger_path.is_absolute() and not ledger_path.is_symlink(), "configured regular ledger")
    db = sqlite3.connect(ledger_path.as_uri() + '?mode=ro', uri=True, timeout=2,
                         isolation_level=None)
    db.row_factory = sqlite3.Row
    try:
        db.execute('PRAGMA query_only=ON')
        db.execute('PRAGMA trusted_schema=OFF')
        deadline = time.monotonic() + 5
        db.set_progress_handler(lambda: int(time.monotonic() > deadline), 1000)
        db.execute('BEGIN')
        rows = db.execute('SELECT * FROM jobs WHERE job_id=?', (job_id,)).fetchall()
        need(len(rows) == 1, 'one original job')
        row = dict(rows[0])
    finally:
        db.close()
    need(row['state'] == 'succeeded' and row['submit_attempts'] == 1
         and row['idempotency_key'] == record['provider_request_id'], 'original successful dispatch')
    profile = json.loads(row['profile_json'])
    need(pin(canonical(profile))['sha256'] == row['profile_hash']
         and profile.get('resource_contract') is None, 'original private profile')
    private = json.loads(row['private_input_json'])
    artifacts = json.loads(row['artifacts_json'])
    registry = json.loads(read(Path('/home/qian-qi/.config/hepta-colab/release-map.json')))
    registry = registry.get('job_registry', registry)
    matches = [v for v in registry['releases'].values()
               if v['runner_sha256'] == row['runner_sha256']]
    need(len(matches) == 1 and row['runner_sha256'] == RUNNER, 'unique original runner release')
    release = Path(matches[0]['directory'])
    source_pins = {}
    for name, expected in [('hepta_colab.py', ADAPTER), ('remote_runner.py', RUNNER)]:
        p = release / name
        source_pins[name] = dict(path=str(p), **pin(read(p, 65536)))
        need(source_pins[name]['sha256'] == expected, 'pinned actual adapter/runner')
    # Exact Ledger.submit request formula from the pinned adapter; this binds
    # code, phase capture, original private declaration and profile before run.
    submission = dict(profile_hash=row['profile_hash'], code=row['code'],
                      artifacts=artifacts, wall_seconds=row['wall_seconds'],
                      runner_sha256=row['runner_sha256'], adapter_schema=2,
                      private_inputs=private['contract'], phase_capture=private['phase_capture'])
    need(pin(canonical(submission))['sha256'] == row['payload_sha256'],
         'original submitted request digest')
    need(pin(row['code'].encode())['sha256'] == row['code_sha256'], 'original code identity')
    # Exact Engine.run dictionary formula. resources.payload_fields() is empty
    # for the just-verified private profile with no public resource contract.
    payload = {k: row[k] for k in IDENTITY}
    payload.update(code=row['code'], code_sha256=row['code_sha256'],
                   remote_dir=row['remote_dir'], wall_seconds=row['wall_seconds'],
                   artifacts=artifacts, max_artifact_bytes=profile['max_artifact_bytes'],
                   max_output_bytes=profile['max_output_bytes'],
                   private_inputs=private['contract'], phase_capture=private.get('phase_capture'))
    status_raw = row['receipt_json'].encode()
    manifest_raw = row['manifest_json'].encode()
    status, manifest = json.loads(status_raw), json.loads(manifest_raw)
    need(status_raw == canonical(status) and manifest_raw == canonical(manifest),
         'retained original canonical strings')
    need(all(status[k] == manifest[k] == payload[k] for k in IDENTITY), 'original identity chain')
    need(pin(manifest_raw) == dict(bytes=status['artifact_manifest_size'],
                                  sha256=status['artifact_manifest_sha256']),
         'original manifest bytes match remote status')
    out = root / 'control' / f'{a.phase}_{a.index:02d}' / 'formal_receipts'
    out.mkdir(mode=0o700)
    files = {}
    for role, body in [('router_record', record_raw), ('dispatch_payload', canonical(payload)),
                       ('remote_status', status_raw), ('artifact_manifest', manifest_raw)]:
        files[role] = create(out / (role + '.json'), body)
    mapping = {'input_attestation': ('hepta-input-attestation.json', 'artifacts'),
               'resources': ('hepta-process-resources.json', 'artifacts'),
               'result': ('FIXED_C_RESULT.zip', 'artifacts'),
               'stdout': ('stdout.log', 'logs'), 'stderr': ('stderr.log', 'logs')}
    outputs = Path(a.router_receipt).parent
    for role, (name, sub) in mapping.items():
        body = read(outputs / sub / name)
        entry = manifest['entries'][{'stdout': 'stdout', 'stderr': 'stderr'}.get(role, name)]
        need(pin(body) == dict(bytes=entry['size'], sha256=entry['sha256']),
             'original collected artifact identity')
        files[role] = create(out / name, body)
    item = dict(batch_index=a.index, request_id=request_id, files=files)
    item_pin = create(out / 'ITEM.json', canonical(item) + b'\n')
    phases = ledger_path.parent / (job_id + '.stage-receipts-v1.jsonl')
    phases_raw = read(phases)
    phase_copy = create(out / 'ORIGINAL_STAGE_RECEIPTS.jsonl', phases_raw)
    terminal = [json.loads(x) for x in phases_raw.splitlines()
                if json.loads(x).get('phase') == 'terminal_receipt_verified']
    observed = [x for x in terminal if x.get('details', {}).get('status_sha256')
                == pin(status_raw)['sha256']]
    need(observed, 'original phase record binds canonical retained status bytes')
    provenance = dict(schema='fixed-c-formal-receipt-export-v1', request_id=request_id,
                      job_id=job_id, ledger_path=str(ledger_path), ledger_mode='read-only transaction',
                      original_status_string=True, original_manifest_string=True,
                      dispatch_payload_reconstructed=True, original_dispatch_payload_file_exists=False,
                      reconstruction='pinned Engine.run dictionary from original single ledger row',
                      submission_request_sha256=pin(canonical(submission))['sha256'],
                      original_ledger_payload_sha256=row['payload_sha256'],
                      source_pins=source_pins, phase_receipts=phase_copy, item=item_pin,
                      no_adapter_or_scientific_execution=True, no_ledger_or_profile_mutation=True,
                      cpu_seconds_before_final_record=time.process_time()-cpu,
                      wall_seconds_before_final_record=time.monotonic()-start)
    receipt = create(out / 'PROVENANCE.json', canonical(provenance) + b'\n')
    print(json.dumps(dict(item=item_pin, provenance=receipt, job_id=job_id,
                          roles=sorted(files), science_calls=0), sort_keys=True))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--task-root', required=True)
    p.add_argument('--router-receipt', required=True)
    p.add_argument('--phase', choices=['construct', 'audit'], required=True)
    p.add_argument('--index', type=int, required=True)
    main(p.parse_args())
