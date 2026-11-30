"""Hand off the original scientific program only after the registered owner has exited."""
from contextlib import closing
import argparse
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import select
import subprocess
from study_records import (BASE_MS, FINAL_MS, ORIGINAL_MS, SUPERVISOR_SHA, milliseconds,
                           read_journal, sha, utc, verified_gate, wire_json)

def emit(area, event, **values):
    obj = dict(at=utc(), event=event, **values)
    line=json.dumps(obj,sort_keys=True)
    print(line,flush=True)
    with (area/"science-events.jsonl").open("a") as f:
        f.write(line+"\n"); f.flush(); os.fsync(f.fileno())

def identity(pid, script):
    cmd=subprocess.run(["/bin/ps","-p",str(pid),"-o","lstart=,command="],text=True,capture_output=True)
    full=cmd.stdout.strip()
    if cmd.returncode or not full.endswith(" -u "+str(script)):
        return None
    return hashlib.sha256(full.encode()).hexdigest()

def wait_for_bound_exit(pid, script, expected, on_registered=None):
    if identity(pid,script)!=expected:
        raise RuntimeError("original scientific owner is absent or differs at attachment")
    with closing(select.kqueue()) as kq:
        try:
            kq.control([select.kevent(pid,filter=select.KQ_FILTER_PROC,flags=select.KQ_EV_ADD,
                                      fflags=select.KQ_NOTE_EXIT)],0,0)
        except ProcessLookupError:
            if identity(pid,script) is not None: raise
            return
        if identity(pid,script)==expected:
            if on_registered is not None:
                on_registered()
            kq.control(None,1,None)

def write_once(path, obj):
    raw=wire_json(obj)
    if path.exists():
        if path.read_bytes()!=raw: raise ValueError("different milestone already exists")
    else:
        with path.open("xb") as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())

def continue_original(root, original_pid, original_identity):
    os.environ["TMPDIR"]=str(root.resolve() / "runtime-storage" / "tmp")
    os.environ["PATH"]="/opt/homebrew/bin:"+os.environ.get("PATH","/usr/bin:/bin:/usr/sbin:/sbin")
    script=root/"supervise.py"
    area=root/"continuation-state";area.mkdir(mode=0o700,exist_ok=True)
    if sha(script.read_bytes())!=SUPERVISOR_SHA:
        raise RuntimeError("scientific program differs")
    with (area/"standby-owner.lock").open("a") as standby:
        fcntl.flock(standby,fcntl.LOCK_EX|fcntl.LOCK_NB)
        lines,rows=read_journal(root)
        emit(area,"standby_attached",original_pid=original_pid,identity=original_identity,
             baseline_ms=BASE_MS,original_gate_ms=ORIGINAL_MS,extended_gate_ms=FINAL_MS,
             accepted_ms=sum(map(milliseconds,rows)))
        def registered():
            emit(area,"kernel_exit_watch_registered",original_pid=original_pid,identity=original_identity)
        wait_for_bound_exit(original_pid,script,original_identity,registered)
        with (root/"session-index.jsonl").open("rb") as journal:
            fcntl.flock(journal,fcntl.LOCK_EX|fcntl.LOCK_NB)
            lines,rows=read_journal(root)
            gate=verified_gate(root,lines,rows,ORIGINAL_MS)
            if gate is None:
                emit(area,"original_stopped_before_gate",accepted_ms=sum(map(milliseconds,rows)),
                     index_sha256=sha(b"".join(lines)))
                return 2
            prefix=b"".join(lines[:gate["crossing_round"]])
            immutable=area/"original-gate-index.jsonl"
            if not immutable.exists():
                with immutable.open("xb") as f:
                    f.write(prefix); f.flush(); os.fsync(f.fileno())
            if immutable.read_bytes()!=prefix: raise ValueError("changed original gate index")
            write_once(area/"original-gate.json",gate)
            emit(area,"original_gate_reverified",**gate)
            final=verified_gate(root,lines,rows,FINAL_MS)
            if final is None:
                if (root/"rounds"/str(len(rows)+1).zfill(4)).exists():
                    raise RuntimeError("unindexed round already exists; inspect original owner")
                ps=subprocess.check_output(["/bin/ps","-axo","command="],text=True).splitlines()
                if any(x.strip().endswith(" -u "+str(script)) for x in ps):
                    raise RuntimeError("another scientific supervisor is active")
                if sha(script.read_bytes())!=SUPERVISOR_SHA:
                    raise RuntimeError("scientific source changed before handoff")
                spec=importlib.util.spec_from_file_location("original_hcsn_supervisor",str(script))
                module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
                if module.SECONDS*1000!=ORIGINAL_MS or module.ROOT.resolve()!=root.resolve():
                    raise RuntimeError("imported original scheduler does not use the registered study")
                module.SECONDS=FINAL_MS/1000
                emit(area,"extended_scientific_owner_started",pid=os.getpid(),next_round=len(rows)+1,
                     target_ms=FINAL_MS,source_sha256=SUPERVISOR_SHA)
                result=module.run()
                lines,rows=read_journal(root)
                final=verified_gate(root,lines,rows,FINAL_MS)
                if result or final is None:
                    emit(area,"extended_science_stopped_before_gate",result=result,
                         accepted_ms=sum(map(milliseconds,rows)),index_sha256=sha(b"".join(lines)))
                    return 3
            write_once(area/"new-work-gate.json",final)
            emit(area,"new_research_duration_verified",**final)
            return 0

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path);p.add_argument("original_pid",type=int);p.add_argument("original_identity")
    a=p.parse_args()
    raise SystemExit(continue_original(a.root,a.original_pid,a.original_identity))
