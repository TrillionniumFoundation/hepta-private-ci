"""Read only the completed CoreTab job's original retained receipt strings.
No adapter import, cloud request, source execution, data scoring or ledger write.
"""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sqlite3
import time

resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
resource.setrlimit(resource.RLIMIT_FSIZE, (64 << 10, 64 << 10))
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
signal.alarm(10)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def canonical(v):
    return json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(',', ':'),
                      allow_nan=False).encode()


account = json.loads(Path('/home/qian-qi/.config/hepta-colab/accounts.json').read_bytes())['accounts']['tomas']
assert sha(('colab:' + account['email'].strip().casefold()).encode()) == 'b79925d6457bbc4938c59afd736e8dd44b42955006f4dfa8a974f974f2f45cc0'
ledger = Path(account['state_dir']) / 'jobs/jobs.sqlite3'
assert ledger.is_absolute() and ledger.is_file() and not ledger.is_symlink()
db = sqlite3.connect(ledger.as_uri() + '?mode=ro', uri=True, timeout=2, isolation_level=None)
db.row_factory = sqlite3.Row
try:
    db.execute('PRAGMA query_only=ON')
    db.execute('PRAGMA trusted_schema=OFF')
    deadline = time.monotonic() + 3
    db.set_progress_handler(lambda: int(time.monotonic() > deadline), 1000)
    db.execute('BEGIN')
    rows = db.execute('SELECT * FROM jobs WHERE job_id=?', ('525ebf5e-9b77-4128-bd95-1e6c16c09911',)).fetchall()
    assert len(rows) == 1
    row = dict(rows[0])
finally:
    db.close()
assert row['state'] == 'succeeded' and row['submit_attempts'] == 1
assert row['idempotency_key'] == 'hc-b7eb68b544883c3cee2f697d54e76a160c45b7af'
assert row['wall_seconds'] == 30 and row['private_input_json'] is None
assert row['code_sha256'] == sha(row['code'].encode()) == '493e9d9098b207bac6eb13bb52db49d5453b7b3f44305f4814cc6ba6a5bdafa4'
profile = json.loads(row['profile_json'])
assert sha(canonical(profile)) == row['profile_hash'] == 'd740efc514d41f5fdc29630fd7b427ea474f635d66ac6eb5ff8dc690ad82dc81'
assert profile.get('resource_contract') is None
request = {'profile_hash': row['profile_hash'], 'code': row['code'],
           'artifacts': json.loads(row['artifacts_json']), 'wall_seconds': row['wall_seconds'],
           'runner_sha256': row['runner_sha256'], 'adapter_schema': 1}
assert sha(canonical(request)) == row['payload_sha256'] == '827c42088f98c471c4601422dbfa6ac286aa372464033773e02d079c62f4099d'
status_raw = row['receipt_json'].encode()
manifest_raw = row['manifest_json'].encode()
status, manifest = json.loads(status_raw), json.loads(manifest_raw)
assert status_raw == canonical(status) and manifest_raw == canonical(manifest)
for key in ('job_id', 'payload_sha256', 'endpoint', 'kernel_id', 'session_id'):
    assert status[key] == manifest[key] == row[key]
assert status['state'] == 'succeeded' and type(status['exit_code']) is int and status['exit_code'] == 0
assert status['cloud_execution_stopped'] is True and status['cloud_process_group_alive'] is False
assert sha(manifest_raw) == status['artifact_manifest_sha256'] and len(manifest_raw) == status['artifact_manifest_size']
assert manifest['entries']['CORETAB_REPLAY_OUTPUTS.zip']['sha256'] == '499032e0bf733af788663f6a0f4cd04a447fd87749e355e214ad5bafee356be4'
assert manifest['errors'] == []
assert 0 <= status['finished_at'] - status['started_at'] <= 30
out = Path('/home/qian-qi/.local/state/hepta-research/wsp0b80-coretab-fixture-preparation-v1/scientific_original_receipts')
out.mkdir(mode=0o700)
files = {}
for name, raw in [('ORIGINAL_REMOTE_STATUS.json', status_raw),
                  ('ORIGINAL_ARTIFACT_MANIFEST.json', manifest_raw),
                  ('ORIGINAL_PROFILE.json', row['profile_json'].encode())]:
    assert len(raw) <= 64 << 10
    with (out / name).open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    files[name] = {'path': str(out / name), 'bytes': len(raw), 'sha256': sha(raw)}
result = {'schema': 'hepta.coretab.original-receipt-recovery.v1', 'files': files,
          'source': 'one original read-only SQLite snapshot; canonical retained strings, not claimed original network wire formatting',
          'request_sha256_recomputed_and_matched': row['payload_sha256'],
          'runner_sha256': row['runner_sha256'], 'submit_attempts': 1,
          'exit_code': 0, 'stopped': True, 'wall_record_interval_seconds': status['finished_at'] - status['started_at'],
          'wall_record_scope': 'runner wall-clock started_at before child spawn to finished_at after artifact manifest; not a monotonic CPU measure',
          'new_scientific_calls': 0, 'new_cloud_calls': 0, 'ledger_writes': 0}
raw = canonical(result) + b'\n'
with (out / 'PROVENANCE.json').open('xb') as f:
    f.write(raw)
    f.flush()
    os.fsync(f.fileno())
print(raw.decode(), end='', flush=True)
