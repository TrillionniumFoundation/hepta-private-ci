"""Publish exact original objects through a payload-only transport tree.

Only HTTP 408 permits up to three same-commit retries after exact ref readback.
The staging branch contains only transport payloads, so missing unrelated
promisor blobs from the original source tree are never requested by write-tree.
Original history is published unchanged after its objects are server-reachable.
"""

import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time
import traceback


ROOT = Path('/home/qian-qi/.local/state/hepta-cell-research/git-checkpoint-ca1a-v1')
REPO = ROOT/'repo.git'
STATE = ROOT/'object-transport-v2'
PLAN_SHA = 'abd8bce5cf328b75bdcc4c77caae403111710348e3deb562591321cefcb6ea7e'


def save(path, value):
    body = (json.dumps(value, sort_keys=True, indent=2)+'\n').encode()
    with path.open('xb') as stream:
        stream.write(body)
        stream.flush()
        os.fsync(stream.fileno())
    return dict(path=str(path), bytes=len(body), sha256=hashlib.sha256(body).hexdigest())


def main():
    os.umask(0o077)
    STATE.mkdir(mode=0o700, exist_ok=True)
    lock = (STATE/'run.lock').open('a')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    raw = (ROOT/'ORIGINAL_OBJECT_TRANSPORT_PLAN.json').read_bytes()
    if hashlib.sha256(raw).hexdigest() != PLAN_SHA:
        raise ValueError('fixed original object transport plan differs')
    plan = json.loads(raw)
    env = dict(os.environ)
    for key in ('GIT_CURL_VERBOSE', 'GIT_TRACE', 'GIT_TRACE_CURL', 'GIT_TRACE_PACKET'):
        env.pop(key, None)
    env.update(GIT_TERMINAL_PROMPT='0', GIT_INDEX_FILE=str(STATE/'transport.index'),
        GIT_AUTHOR_NAME='Hepta Research Transport', GIT_COMMITTER_NAME='Hepta Research Transport',
        GIT_AUTHOR_EMAIL='codex@openai.com', GIT_COMMITTER_EMAIL='codex@openai.com')
    original_head, seed_ref = plan['head'], plan['transport_ref']
    status = dict(schema='hepta.original-object-transport-result.v1', status='STARTED',
        plan_sha256=PLAN_SHA, original_commit=original_head, original_target_ref=plan['target_ref'],
        transport_ref=seed_ref, scientific_staging_claimed=False,
        source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        force_used=False, main_modified=False, authentication_modified=False, steps=[])

    def git(*args, data=None, permit_error=False):
        began = time.monotonic()
        run = subprocess.run(['/usr/bin/git', '--git-dir', str(REPO), '-c', 'credential.interactive=false',
            '-c', 'gc.auto=0', *args], input=data, capture_output=True, env=env,
            timeout=300 if args[0] == 'push' else 120)
        record = dict(operation=args[0], returncode=run.returncode, wall_seconds=time.monotonic()-began,
            stdout_sha256=hashlib.sha256(run.stdout).hexdigest(), stderr_sha256=hashlib.sha256(run.stderr).hexdigest())
        if args[0] in ('push', 'ls-remote'):
            combined = run.stdout.decode(errors='replace')+'\n'+run.stderr.decode(errors='replace')
            record['diagnostic_categories'] = sorted(set(re.findall(
                r'HTTP[/0-9. ]*\b[45]\d\d\b|GH\d{3}|RPC failed|curl \d+|unexpected disconnect|remote end hung up|non-fast-forward|Repository rule violations|large files detected', combined, re.I)))
            print(json.dumps(record), flush=True)
        if run.returncode and not permit_error:
            raise RuntimeError('git '+args[0]+' failed; diagnostics retained')
        return run, record

    def exact_remote(ref):
        run, _ = git('ls-remote', '--heads', 'origin', ref)
        value = run.stdout.decode().strip().split()
        if not value:
            return None
        if len(value) != 2 or value[1] != ref or not re.fullmatch('[0-9a-f]{40}', value[0]):
            raise ValueError('unexpected exact remote ref observation')
        return value[0]

    final_receipt = STATE/('RUN-'+str(time.time_ns())+'.json')
    try:
        already = exact_remote(plan['target_ref'])
        if already is not None and already != original_head:
            raise ValueError('original target ref unexpectedly differs')
        if already == original_head:
            status.update(status='PUBLISHED_EXACT_ORIGINAL_HISTORY', remote_readback_commit=already)
        else:
            actions, steps, pending, new_bytes = [], [], [], 0
            for item in plan['objects']:
                previous_size = 0
                for prefix in item['prefixes']:
                    delta = prefix['bytes']-previous_size
                    if pending and new_bytes+delta > plan['maximum_new_raw_bytes_per_push']:
                        steps.append(pending)
                        pending, new_bytes = [], 0
                    pending.append(dict(original=item, prefix=prefix))
                    new_bytes += delta
                    previous_size = prefix['bytes']
            if pending:
                steps.append(pending)
            parent = exact_remote(seed_ref)
            completed = sorted(STATE.glob('step-*.json'))
            if completed:
                previous = json.loads(completed[-1].read_text())
                if previous['status'] != 'REMOTE_STEP_CONFIRMED':
                    raise ValueError('previous staging step is not confirmed')
                first = previous['step']+1
                if parent != previous['commit']:
                    pending_path = STATE/f'intent-{first:03d}.json'
                    pending_intent = json.loads(pending_path.read_text()) if pending_path.exists() else {}
                    if parent != pending_intent.get('commit') or pending_intent.get('parent') != previous['commit']:
                        raise ValueError('staging branch differs from original confirmed/pending intent')
                    save(STATE/f'step-{first:03d}.json', dict(**pending_intent, status='REMOTE_STEP_CONFIRMED',
                        reconciliation='EXACT_REMOTE_READBACK_OF_ORIGINAL_PENDING_COMMIT'))
                    first += 1
            else:
                pending_path = STATE/'intent-000.json'
                if parent is not None:
                    pending_intent = json.loads(pending_path.read_text()) if pending_path.exists() else {}
                    if parent != pending_intent.get('commit') or pending_intent.get('parent') != plan['known_source_only']:
                        raise ValueError('transport branch exists without its original pending intent')
                    save(STATE/'step-000.json', dict(**pending_intent, status='REMOTE_STEP_CONFIRMED',
                        reconciliation='EXACT_REMOTE_READBACK_OF_ORIGINAL_PENDING_COMMIT'))
                    first = 1
                else:
                    parent, first = plan['known_source_only'], 0
            if first == 0:
                git('read-tree', '--empty')
            else:
                git('read-tree', parent)
            for index in range(first, len(steps)):
                begun = time.monotonic()
                part_records = []
                for action in steps[index]:
                    item, prefix = action['original'], action['prefix']
                    run, _ = git('cat-file', 'blob', item['oid'])
                    body = run.stdout
                    if len(body) != item['bytes'] or hashlib.sha256(body).hexdigest() != item['sha256']:
                        raise ValueError('original Git blob differs from the fixed bundle payload')
                    portion = body[:prefix['bytes']]
                    if hashlib.sha256(portion).hexdigest() != prefix['sha256']:
                        raise ValueError('bound original prefix differs')
                    blob, _ = git('hash-object', '-w', '--stdin', data=portion)
                    if blob.stdout.decode().strip() != prefix['git_blob_sha1']:
                        raise ValueError('Git original-prefix identity differs')
                    entry = f"100644 {prefix['git_blob_sha1']}\ttransport_payloads/{item['oid']}.bin\0".encode()
                    git('update-index', '-z', '--index-info', data=entry)
                    part_records.append(dict(original_git_blob=item['oid'], original_path=item['original_path'],
                        original_bytes=item['bytes'], original_sha256=item['sha256'], prefix=prefix,
                        complete_original_blob=prefix['bytes'] == item['bytes']))
                marker = dict(scope='TRANSPORT_ONLY_NOT_SCIENTIFIC_SNAPSHOT', plan_sha256=PLAN_SHA,
                    original_commit=original_head, step=index, total_steps=len(steps), current_payloads=part_records,
                    partial_payloads_must_not_be_used_as_scientific_results=True)
                marker_blob, _ = git('hash-object', '-w', '--stdin', data=(json.dumps(marker, sort_keys=True)+'\n').encode())
                git('update-index', '-z', '--index-info', data=(f"100644 {marker_blob.stdout.decode().strip()}\tTRANSPORT_ONLY.json\0").encode())
                tree, _ = git('write-tree')
                commit, _ = git('commit-tree', tree.stdout.decode().strip(), '-p', parent,
                    data=f'Transport original immutable research objects, step {index+1}/{len(steps)}\n'.encode())
                oid = commit.stdout.decode().strip()
                intent = dict(step=index, commit=oid, parent=parent, payloads=part_records, plan_sha256=PLAN_SHA)
                intent_path = STATE/f'intent-{index:03d}.json'
                if intent_path.exists():
                    old_intent = json.loads(intent_path.read_text())
                    if any(old_intent[key] != intent[key] for key in ('step', 'parent', 'payloads', 'plan_sha256')):
                        raise ValueError('existing pending transport intent differs')
                    intent = old_intent
                    oid = intent['commit']
                else:
                    save(intent_path, intent)
                print(json.dumps(dict(stage='push_original_object_step', step=index, total_steps=len(steps), commit=oid)), flush=True)
                for attempt in range(3):
                    push, diagnostic = git('push', '--porcelain', 'origin', oid+':'+seed_ref, permit_error=True)
                    diagnostic['same_original_commit_attempt'] = attempt+1
                    if push.returncode == 0:
                        break
                    observed = exact_remote(seed_ref)
                    save(STATE/f'failure-{index:03d}-{time.time_ns()}.json', dict(**intent, diagnostic=diagnostic, observed_ref=observed))
                    if observed == oid:
                        break
                    if observed != (parent if index else None):
                        raise RuntimeError('staging ref changed outside the exact original intent')
                    recoverable = any('408' in item for item in diagnostic['diagnostic_categories'])
                    if not recoverable or attempt == 2:
                        raise RuntimeError('bounded original-commit transport retries exhausted; no source or credential changed')
                receipt = dict(**intent, status='REMOTE_STEP_CONFIRMED', push=diagnostic,
                    wall_seconds=time.monotonic()-begun)
                save(STATE/f'step-{index:03d}.json', receipt)
                status['steps'].append(dict(index=index, commit=oid, prefix_count=len(part_records)))
                parent = oid
            if exact_remote(seed_ref) != parent:
                raise ValueError('full staging branch readback differs')
            push, diagnostic = git('push', '--porcelain', 'origin', original_head+':'+plan['target_ref'], permit_error=True)
            status['original_history_push'] = diagnostic
            if exact_remote(plan['target_ref']) != original_head:
                raise ValueError('original full history final exact readback differs')
            status.update(status='PUBLISHED_EXACT_ORIGINAL_HISTORY', remote_readback_commit=original_head,
                transport_final_commit=parent, complete_original_blob_count=len(plan['objects']))
    except BaseException as error:
        status.update(status='FAILED_OR_UNCONFIRMED', error=dict(type=type(error).__name__,
            message=str(error), traceback=traceback.format_exc()))
    finally:
        result = save(final_receipt, status)
        print(json.dumps(dict(status=status['status'], **result)), flush=True)
    if status['status'] != 'PUBLISHED_EXACT_ORIGINAL_HISTORY':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
