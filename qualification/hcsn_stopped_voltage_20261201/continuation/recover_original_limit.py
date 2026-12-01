"""Resume the same scientific owner once its explicit provider limit has reset."""
from datetime import datetime, timezone
import argparse
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import time

# Original CLI renders its reset using the host local clock, UTC+08:00.
# A one-minute margin avoids starting ahead of a time printed only to the minute.
NOT_BEFORE=datetime.fromisoformat("2026-12-05T08:27:00+08:00")
FAILED_PREFIX="c2028e976f4b17a8fbe7a794f5ad769f5e27247b3c82aaae58a621d28becd6c5"

def module(path,name):
    s=importlib.util.spec_from_file_location(name,path)
    m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
    return m

def main(root):
    root=root.resolve(strict=True)
    area=root/"continuation-state"
    state=area/"telemetry-dec01-research"
    previous,records=module(area/"extend-verified-science-81306b1f-v2.py","outer").load_helpers(area)
    guard=(state/"provider-reset-recovery.lock").open("a")
    fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
    def check():
        lines,rows=records.read_journal(root)
        if len(rows)<89 or records.sha(b"".join(lines[:89]))!=FAILED_PREFIX or rows[88]["accepted"]:
            raise ValueError("Original stop row changed")
        failure=(root/"rounds/0089/run.log").read_text(errors="replace")
        if "Dec 5th, 2026 8:26 AM" not in failure or "usage limit" not in failure:
            raise ValueError("Provider retry time differs")
        return lines,rows
    check()
    print(json.dumps(dict(event="registered_single_provider_reset_recovery",
        not_before=NOT_BEFORE.isoformat(),failed_round=89,failed_round_time_counted=0)),flush=True)
    # Clock sleep is outside the journal, and can never count as scientific work.
    while datetime.now(timezone.utc)<NOT_BEFORE:
        time.sleep(max(0,(NOT_BEFORE-datetime.now(timezone.utc)).total_seconds()))
    os.environ["TMPDIR"]=str(root/"runtime-storage"/"tmp")
    os.environ["PATH"]="/opt/homebrew/bin:"+os.environ.get("PATH","/usr/bin:/bin")
    with (root/"session-index.jsonl").open("rb") as journal:
        fcntl.flock(journal,fcntl.LOCK_EX)
        for target,name in [(records.FINAL_MS,"new-work-gate.json"),(previous.TARGET,"strict-turn-verified.json")]:
            lines,rows=check()
            if records.verified_gate(root,lines,rows,target) is None:
                original=root/"supervise.py"
                if hashlib.sha256(original.read_bytes()).hexdigest()!=records.SUPERVISOR_SHA:
                    raise ValueError("Original supervisor changed")
                if (root/"rounds"/f"{len(rows)+1:04d}").exists():
                    raise RuntimeError("Unindexed round already exists")
                m=module(original,"same_investigator")
                if m.ROOT.resolve()!=root or m.SECONDS*1000!=records.ORIGINAL_MS:
                    raise ValueError("Original configuration changed")
                m.SECONDS=target/1000
                print(json.dumps(dict(event="resuming_scientist",next_round=len(rows)+1,target_ms=target)),flush=True)
                if m.run(): raise RuntimeError("Same scientist stopped. Inspect original provider response; no automatic repeat.")
            lines,rows=check()
            receipt=records.verified_gate(root,lines,rows,target) if name=="new-work-gate.json" else previous.receipt(root,lines,rows)
            if receipt is None: raise RuntimeError("Required evidence missing")
            previous.write_once(area/name,receipt)
            print(json.dumps(dict(event="restored_predecessor_receipt",name=name)),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);main(p.parse_args().root)
