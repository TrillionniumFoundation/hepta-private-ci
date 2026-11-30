"""Create one small completion report after the original Mac verifier attests its final state."""
import argparse
import base64
from contextlib import closing
import hashlib
import json
from pathlib import Path
import select
import subprocess
import sys
import time

from owner_verify import TARGET_MS, verify
from final_watch import OWNER_SHA, compact

REPOSITORY = 'TrillionniumFoundation/hepta-private-ci'
BRANCH = 'research/hcsn-boundary-edit-precision-37b767'
REPORT_PATH = 'qualification/hcsn_boundary_precision_20261130/auditdelta/final-research.json'
EXPECTED_OWNER = '32b0fbf1f5e3f582d77eda049cf990a5f1083f1ec583e1cf8120f57e89a2c191'
OWNER_SCRIPT = '924366d2a341f9577baec0fb97d62a1ad4143e0cf130c000d111488262d3da17'

def terminal_event(raw, expected_owner=EXPECTED_OWNER):
    # Read only newline-committed events. Unexpected diagnostics cannot authorize publication.
    complete = raw[:raw.rfind(b'\n') + 1]
    entries = [json.loads(line) for line in complete.splitlines() if line.strip()]
    if not entries:
        return None
    head = entries[0]
    if head['event'] != 'attached' or head['owner_identity_sha256'] != expected_owner or head['supervisor_sha256'] != OWNER_SCRIPT:
        raise ValueError('observer does not identify the original owner')
    terminal = [r for r in entries if r['event'] in ('target_verified', 'owner_stopped_before_target')]
    if not terminal:
        return None
    if len(terminal) != 1 or terminal[0] != entries[-1]:
        raise ValueError('ambiguous final record')
    return terminal[0]

def final_bytes(event, observed):
    stated = event['receipt']
    fresh = compact(observed)
    fields = ('index_sha256','supervisor_sha256','rows','accepted_rounds','accepted_seconds',
              'required_seconds','target_met','indexed_evidence_files_verified',
              'indexed_evidence_bytes_verified','verified_report_list_sha256')
    if any(stated[k] != fresh[k] for k in fields):
        raise ValueError('fresh full read does not match original terminal receipt')
    if fresh['required_seconds'] * 1000 != TARGET_MS or fresh['supervisor_sha256'] != OWNER_SCRIPT:
        raise ValueError('scientific requirement or supervisor differs')
    met = fresh['accepted_seconds'] * 1000 >= TARGET_MS
    if met != fresh['target_met'] or met != (event['event'] == 'target_verified'):
        raise ValueError('terminal classification disagrees with the accepted clock')
    public = {k: fresh[k] for k in fields}
    public.update(format_version=1, terminal_status=event['event'], verified_at_utc=event['observed_utc'],
                  scope='Original research owner, journaled conclusions and evidence files')
    return (json.dumps(public, sort_keys=True, indent=2) + '\n').encode()

def github(executable, argv, data=None):
    return subprocess.run([executable, 'api', *argv], input=data, capture_output=True, timeout=40)

def create_once(content, gh):
    path = 'repos/' + REPOSITORY + '/contents/' + REPORT_PATH
    probe = path + '?ref=' + BRANCH
    blob = hashlib.sha1(b'blob ' + str(len(content)).encode() + b'\0' + content).hexdigest()
    data = json.dumps(dict(branch=BRANCH, message='Record verified final state of original HCSN research',
                           content=base64.b64encode(content).decode())).encode()
    request_was_sent = False
    for retry in range(7):
        if retry:
            time.sleep(min(60, 2 ** retry))
        try:
            read = github(gh, [probe, '--jq', '.sha'])
            if read.returncode == 0:
                if read.stdout.decode().strip() != blob:
                    raise ValueError('different content already occupies destination')
                return dict(blob_sha=blob, status='created_and_read_back' if request_was_sent else 'identical_existing')
            if b'HTTP 404' not in read.stderr:
                continue
            branch = github(gh, ['repos/'+REPOSITORY+'/git/ref/heads/'+BRANCH,'--jq','.object.sha'])
            if branch.returncode or len(branch.stdout.strip()) != 40:
                continue
            request_was_sent = True
            # Supplying no prior sha is create-only. A conflict is reconciled with the exact path on the next read.
            github(gh, ['--method','PUT',path,'--input','-'], data)
        except (subprocess.TimeoutExpired, OSError):
            continue
    read = github(gh, [probe,'--jq','.sha'])
    if read.returncode == 0 and read.stdout.decode().strip() == blob:
        return dict(blob_sha=blob, status='created_and_read_back')
    raise RuntimeError('create-only publication did not obtain an exact remote blob receipt')

def observe(path, verifier_pid, expected_owner=EXPECTED_OWNER):
    with path.open('rb') as stream, closing(select.kqueue()) as queue:
        queue.control([
            select.kevent(stream.fileno(), filter=select.KQ_FILTER_VNODE,
                          flags=select.KQ_EV_ADD|select.KQ_EV_CLEAR,
                          fflags=select.KQ_NOTE_WRITE|select.KQ_NOTE_RENAME|select.KQ_NOTE_DELETE),
            select.kevent(verifier_pid, filter=select.KQ_FILTER_PROC,
                          flags=select.KQ_EV_ADD|select.KQ_EV_CLEAR, fflags=select.KQ_NOTE_EXIT)
        ], 0, 0)
        done = False
        old = b''
        print(json.dumps(dict(event='publisher_attached', method='one create-only final report')), flush=True)
        while True:
            stream.seek(0)
            data = stream.read(2_000_001)
            if len(data)>2_000_000 or not data.startswith(old):
                raise ValueError('observer archive changed or exceeds limit')
            old = data
            event=terminal_event(data, expected_owner)
            if event:
                return event
            if done:
                raise RuntimeError('observer exited without a verified original terminal state')
            events=queue.control(None,2,None)
            # PTY log capture may still be flushing after kernel notification for the child exit.
            if any(e.filter==select.KQ_FILTER_PROC for e in events):
                time.sleep(1)
                done=True

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path);parser.add_argument('archive',type=Path)
    parser.add_argument('verifier_pid',type=int);parser.add_argument('gh')
    args=parser.parse_args()
    event=observe(args.archive,args.verifier_pid)
    blob=final_bytes(event,verify(args.root))
    print(json.dumps(dict(event='final_report',**create_once(blob,args.gh)),sort_keys=True),flush=True)

if __name__=='__main__':
    main()
