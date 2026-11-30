"""Resume the two interrupted original-model seeds serially after the remaining in-flight seed reaches its endpoint."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import subprocess
import sys
import time

def now():return datetime.now(timezone.utc).isoformat()
def read(p):
    try:return json.loads(p.read_bytes())
    except OSError:return {}
def main(basedir,data):
    journal=basedir/'sequential-recovery.jsonl'
    def log(**x):
        with journal.open('a') as f:f.write(json.dumps(dict(utc=now(),**x))+'\n')
    def endpoint(seed):
        p=basedir/f'resumed-{seed}'/f'cpu-transformer-{seed}.json'
        return bool(read(p).get('terminal'))
    log(event='waiting for in-flight seed',seed=38113)
    while not endpoint(38113):time.sleep(20)
    for seed in (38287,38071):
        dest=basedir/f'resumed-{seed}'
        attempt=0
        while not endpoint(seed):
            attempt+=1
            log(event='resume original optimizer from successful checkpoint',seed=seed,attempt=attempt)
            args=[sys.executable,'-u',str(data/'cpu_resumable.py'),str(data/'legacy'),str(data/f'scale-{seed}'),
                  str(data/'original_t4_result.json'),str(dest),str(seed)]
            with (dest/'stdout.log').open('ab') as out:rc=subprocess.call(args,stdout=out,stderr=subprocess.STDOUT)
            log(event='process returned',seed=seed,return_code=rc)
            if not endpoint(seed):time.sleep(min(10*attempt,60))
    log(event='all three validated terminal snapshots present')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('basedir',type=Path);p.add_argument('data',type=Path)
    a=p.parse_args();main(a.basedir,a.data)