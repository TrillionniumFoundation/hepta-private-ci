"""Observe the one existing Mac research owner, verify rounds, then independently rehash its final ledger."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from contextlib import closing
import select
import subprocess
from datetime import datetime, timezone

from owner_verify import TARGET_MS, checksum, indexed_rows, verify, verify_row

OWNER_SHA = '924366d2a341f9577baec0fb97d62a1ad4143e0cf130c000d111488262d3da17'

def emit(event, **values):
    print(json.dumps(dict(event=event, observed_utc=datetime.now(timezone.utc).isoformat(), **values),
                     sort_keys=True), flush=True)

def identity(pid, script):
    result = subprocess.run(['/bin/ps', '-p', str(pid), '-o', 'lstart=,command='],
                            capture_output=True, text=True)
    cmd = result.stdout.strip()
    if result.returncode or not cmd.endswith(' -u ' + str(script)):
        return None
    return hashlib.sha256(cmd.encode()).hexdigest()

def compact(receipt):
    result = {name: value for name, value in receipt.items() if name != 'reports'}
    reports = json.dumps(receipt['reports'], separators=(',', ':'), sort_keys=True).encode()
    result['verified_report_list_sha256'] = hashlib.sha256(reports).hexdigest()
    return result

def watch(root, pid):
    owner_script = root / 'supervise.py'
    owned = identity(pid, owner_script)
    if not owned or checksum(owner_script) != OWNER_SHA:
        raise RuntimeError('original owner or supervisor script identity mismatch')
    journal = root / 'session-index.jsonl'
    with journal.open('rb') as stream, closing(select.kqueue()) as queue:
        changes = [
            select.kevent(stream.fileno(), filter=select.KQ_FILTER_VNODE,
                          flags=select.KQ_EV_ADD | select.KQ_EV_CLEAR,
                          fflags=select.KQ_NOTE_WRITE | select.KQ_NOTE_RENAME | select.KQ_NOTE_DELETE),
            select.kevent(pid, filter=select.KQ_FILTER_PROC,
                          flags=select.KQ_EV_ADD | select.KQ_EV_CLEAR, fflags=select.KQ_NOTE_EXIT),
        ]
        queue.control(changes, 0, 0)
        emit('attached', owner_pid=pid, owner_identity_sha256=owned, supervisor_sha256=OWNER_SHA,
             required_seconds=TARGET_MS // 1000, notifications='vnode-write and original process exit')
        prior = b''
        used_rows = 0
        while True:
            descriptor = os.fstat(stream.fileno())
            current = journal.stat()
            if (descriptor.st_dev, descriptor.st_ino) != (current.st_dev, current.st_ino):
                raise RuntimeError('original journal replaced')
            stream.seek(0)
            raw = stream.read()
            observed = identity(pid, owner_script)
            if observed is None:
                try:
                    os.kill(pid, 0)
                except ProcessLookupError:
                    live = False
                else:
                    observed = identity(pid, owner_script)
                    if observed is None:
                        raise RuntimeError('cannot verify owner identity while the pid still exists')
                    live = observed == owned
            else:
                live = observed == owned
            if not raw.startswith(prior):
                raise RuntimeError('indexed history changed or truncated')
            # A write notification may arrive before the final newline of an append.
            end = raw.rfind(b'\n') + 1
            if not live and end != len(raw):
                raise RuntimeError('owner exited with an incomplete journal record')
            committed = raw[:end]
            rows = indexed_rows(committed)
            if not used_rows and rows:
                first = verify(root, committed)
                if first['index_sha256'] != hashlib.sha256(committed).hexdigest():
                    continue
                emit('initial_rehash', receipt=compact(first))
            else:
                for row in rows[used_rows:]:
                    if row['accepted']:
                        summary = verify_row(root, row)
                        emit('round_rehashed', round=row['round'], evidence_files=summary['n_evidence'],
                             evidence_bytes=summary['evidence_bytes'],
                             conclusion_sha256=summary['conclusion_sha256'])
                    else:
                        emit('nonaccepted_round_recorded', round=row['round'])
            used_rows = len(rows)
            prior = committed
            millis = sum(round(1000 * r['elapsed_seconds']) for r in rows if r['accepted'])
            if millis >= TARGET_MS or not live:
                final = verify(root, committed)
                if journal.read_bytes() != committed:
                    continue
                if final['supervisor_sha256'] != OWNER_SHA:
                    raise RuntimeError('original supervisor identity changed')
                outcome = 'target_verified' if final['target_met'] else 'owner_stopped_before_target'
                emit(outcome, receipt=compact(final))
                return int(outcome != 'target_verified')
            # Kernel events supply all wakeups. Attestation and verification do not start a research process.
            queue.control(None, 2, None)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('root', type=Path)
    parser.add_argument('pid', type=int)
    args = parser.parse_args()
    raise SystemExit(watch(args.root, args.pid))

if __name__ == '__main__':
    main()
