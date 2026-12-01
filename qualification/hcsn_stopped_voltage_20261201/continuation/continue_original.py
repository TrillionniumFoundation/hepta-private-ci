"""Extend the existing serial HCSN investigation using its evidence-backed clock."""
import argparse
import fcntl
import hashlib
import importlib.util
import json
import os
from datetime import datetime, timezone
from pathlib import Path

DURATION_MS = 72_900_000
START = datetime.fromisoformat('2026-12-01T01:21:00+00:00')
PREDECESSOR = 'after-81306b1f'
LOCAL = 'telemetry-dec01-research'
ROOT = Path('/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92')

def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def main(action):
    root = ROOT.resolve(strict=True)
    area = root / 'continuation-state'
    outer = module(area/'extend-verified-science-81306b1f-v2.py', 'prior_investigation')
    previous, records = outer.load_helpers(area)
    state = area/LOCAL
    state.mkdir(mode=0o700, exist_ok=True)
    with (state/(action+'.lock')).open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        def find_anchor():
            lines, rows = records.read_journal(root)
            for ix, row in enumerate(rows, 1):
                if row['accepted'] and datetime.fromisoformat(row['when']) >= START:
                    files = list(records.evidence(root, row))
                    return dict(round=ix, utc=row['when'], prefix_sha256=records.sha(b''.join(lines[:ix])),
                                accepted_ms=sum(map(records.milliseconds, rows[:ix])), files=len(files))
        anchor = outer.wait_for_event(root/'session-index.jsonl',find_anchor,'attached_to_original_scientific_journal')
        previous.write_once(state/('anchor-'+action+'.json'),anchor)
        print(json.dumps(dict(event='accepted_anchor', anchor=anchor)),flush=True)
        target=anchor['accepted_ms']+DURATION_MS
        def receipt(root, lines, rows):
            if records.sha(b''.join(lines[:anchor['round']]))!=anchor['prefix_sha256']:
                raise RuntimeError('Accepted prefix changed')
            gate=records.verified_gate(root,lines,rows,target)
            return None if gate is None else dict(anchor=anchor,verification=gate,
                net_accepted_ms=gate['accepted_ms']-anchor['accepted_ms'])
        path=area/PREDECESSOR/'verified.json'
        def predecessor():
            return json.loads(path.read_text()) if path.is_file() else None
        prior=outer.wait_for_event(path.parent,predecessor,'listening_for_previous_owner')
        lines,rows=records.read_journal(root)
        if prior['anchor']['target_ms']!=prior['anchor']['accepted_ms']+DURATION_MS or prior['net_accepted_ms']<DURATION_MS:
            raise RuntimeError('Previous milestone incomplete')
        n=prior['verification']['rows'] if 'rows' in prior['verification'] else None
        if n is not None and records.verified_gate(root,lines[:n],rows[:n],prior['anchor']['target_ms'])!=prior['verification']:
            raise RuntimeError('Previous evidence verification failed')
        if action=='archive':
            previous.archive(root, extra_gate=(LOCAL,target,receipt),blocking_lock=True)
            return
        with (root/'session-index.jsonl').open('rb') as stream:
            fcntl.flock(stream,fcntl.LOCK_EX)
            lines,rows=records.read_journal(root)
            result=receipt(root,lines,rows)
            if result is None:
                if (root/'rounds'/f'{len(rows)+1:04d}').exists():
                    raise RuntimeError('Unindexed round requires original-owner recovery')
                original=root/'supervise.py'
                if hashlib.sha256(original.read_bytes()).hexdigest()!=records.SUPERVISOR_SHA:
                    raise RuntimeError('Scientific program changed')
                os.environ['TMPDIR']=str(root/'runtime-storage'/'tmp')
                os.environ['PATH']='/opt/homebrew/bin:'+os.environ.get('PATH','/usr/bin:/bin')
                owner=module(original,'original_hcsn_investigator')
                if owner.ROOT.resolve()!=root or owner.SECONDS*1000!=records.ORIGINAL_MS:
                    raise RuntimeError('Unexpected original investigation')
                owner.SECONDS=target/1000
                print(json.dumps(dict(event='original_scientist_running',next_round=len(rows)+1,target_ms=target)),flush=True)
                if owner.run():
                    raise RuntimeError('Original investigator returned before target')
                lines,rows=records.read_journal(root)
                result=receipt(root,lines,rows)
            if result is None:
                raise RuntimeError('Incomplete evidence')
            previous.write_once(state/'verified.json',result)
            print(json.dumps(dict(event='new_work_verified',net_accepted_ms=result['net_accepted_ms'])),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['science','archive'])
    main(parser.parse_args().action)
