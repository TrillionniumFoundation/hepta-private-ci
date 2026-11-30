"""Run exact original-model updates in bounded-memory slices and resume automatically after a failed process."""
import datetime
import fcntl
import json
from pathlib import Path
import subprocess
import sys
import time

def main(args):
    dest=Path(args[-2]);seed=int(args[-1]);status=dest/f'cpu-transformer-{seed}.json'
    with (dest/'one-recovery-owner.lock').open('w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        journal=dest/'recovery-invocations.jsonl'
        def entry(**event):
            with journal.open('a') as output:
                output.write(json.dumps(dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),**event))+'\n')
        while True:
            before=json.loads(status.read_text()) if status.exists() else {'step':0,'terminal':False}
            if before['terminal']:return
            entry(event='starting slice',checkpoint=before['step'])
            tick=time.perf_counter()
            rc=subprocess.call([sys.executable,'-u',str(Path(__file__).with_name('cpu_model_slice.py')),*args])
            after=json.loads(status.read_text()) if status.exists() else before
            entry(event='slice returned',ret=rc,step=after['step'],seconds=time.perf_counter()-tick)
            if rc!=0:time.sleep(15.)

if __name__=='__main__':main(sys.argv[1:])
