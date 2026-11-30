"""Retain a separate conservative new-turn evidence clock on the original scientist."""
from contextlib import closing
import argparse
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import select
from study_records import FINAL_MS, ORIGINAL_MS, SUPERVISOR_SHA, milliseconds, read_journal, sha, verified_gate
from continue_study import emit, write_once
from publish_rounds import archive

ANCHOR_ROW=39
ANCHOR_MS=31_415_983
ANCHOR_HASH='5baf06b18ba91d2dd12339cedb4537be9425192721d1144ec833c5df2cf7827d'
TARGET=ANCHOR_MS+72_900_000
MILESTONE='turn-1130-after-round39-72900'

def anchor(lines,rows):
    if len(rows)<ANCHOR_ROW or sha(b''.join(lines[:ANCHOR_ROW]))!=ANCHOR_HASH:
        raise ValueError('different turn boundary')
    if sum(map(milliseconds,rows[:ANCHOR_ROW]))!=ANCHOR_MS:
        raise ValueError('turn boundary duration changed')

def receipt(root,lines,rows):
    anchor(lines,rows)
    full=verified_gate(root,lines,rows,TARGET)
    if full is None:return None
    return dict(first_crossing=full,turn_anchor_row=ANCHOR_ROW,turn_anchor_ms=ANCHOR_MS,
                turn_anchor_prefix_sha256=ANCHOR_HASH,accepted_after_anchor_ms=full['accepted_ms']-ANCHOR_MS,
                requested_new_ms=72_900_000)

def observe(area):
    target=area/'new-work-gate.json';log=area/'science-events.jsonl'
    with log.open('rb') as f,closing(select.kqueue()) as queue:
        queue.control([select.kevent(f.fileno(),filter=select.KQ_FILTER_VNODE,
                flags=select.KQ_EV_ADD|select.KQ_EV_CLEAR,fflags=select.KQ_NOTE_WRITE|
                select.KQ_NOTE_DELETE|select.KQ_NOTE_RENAME)],0,0)
        print('registered predecessor receipt event',flush=True)
        while not target.exists():
            if not os.path.samestat(os.fstat(f.fileno()),log.stat()):raise RuntimeError('event file replaced')
            f.seek(0)
            for ln in f:
                if ln.endswith(b'\n') and json.loads(ln)['event'] in ('original_stopped_before_gate','extended_science_stopped_before_gate'):
                    raise RuntimeError('original scientist needs repair before its gate')
            queue.control(None,1,None)
    return json.loads(target.read_text())

def scientific(root):
    area=root/'continuation-state'; original=root/'supervise.py'
    os.environ['TMPDIR']=str(root.resolve()/'runtime-storage'/'tmp')
    os.environ['PATH']='/opt/homebrew/bin:'+os.environ.get('PATH','/usr/bin:/bin')
    if sha(original.read_bytes())!=SUPERVISOR_SHA:raise ValueError('original source changed')
    with (area/'strict-turn-science-owner.lock').open('a') as own:
        fcntl.flock(own,fcntl.LOCK_EX|fcntl.LOCK_NB)
        lines,rows=read_journal(root);anchor(lines,rows)
        emit(area,'strict_turn_clock_bound',anchor_row=ANCHOR_ROW,anchor_ms=ANCHOR_MS,target_ms=TARGET)
        old=observe(area)
        with (root/'session-index.jsonl').open('rb') as journal:
            fcntl.flock(journal,fcntl.LOCK_EX)
            lines,rows=read_journal(root)
            if verified_gate(root,lines,rows,FINAL_MS)!=old:raise RuntimeError('predecessor receipt differs')
            result=receipt(root,lines,rows)
            if result is None:
                if (root/'rounds'/str(len(rows)+1).zfill(4)).exists():raise RuntimeError('unindexed scientific round')
                spec=importlib.util.spec_from_file_location('hepta_turn_scientist',original)
                module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
                if module.ROOT.resolve()!=root.resolve() or module.SECONDS*1000!=ORIGINAL_MS:raise ValueError('original science settings differ')
                module.SECONDS=TARGET/1000
                emit(area,'strict_turn_science_started',next_round=len(rows)+1,target_ms=TARGET)
                code=module.run()
                lines,rows=read_journal(root);result=receipt(root,lines,rows)
                if code or result is None:raise RuntimeError('original investigation ended before turn goal')
            write_once(area/'strict-turn-verified.json',result)
            emit(area,'strict_turn_duration_verified',**result)
    return 0

def publishing(root):
    area=root/'continuation-state'
    with (area/'strict-turn-publication-owner.lock').open('a') as own:
        fcntl.flock(own,fcntl.LOCK_EX|fcntl.LOCK_NB)
        lines,rows=read_journal(root);anchor(lines,rows)
        print('attached strict turn archival successor',flush=True)
        observe(area)
        archive(root,extra_gate=(MILESTONE,TARGET,receipt),blocking_lock=True)
    return 0

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['science','archive'])
    p.add_argument('root',type=Path);opt=p.parse_args()
    raise SystemExit((scientific if opt.action=='science' else publishing)(opt.root))
