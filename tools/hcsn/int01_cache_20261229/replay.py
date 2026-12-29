"""Run the two peer protocols locally, using approved historical Q61 bytes only."""
import argparse
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

from cache_job import OUT,worker,parent,LIBRARY,sha,need
import verify_history as history
from verify_native import expected_schedule,PARENT


def stream():
    rows=[json.loads(x) for x in (PARENT/'LONG_ABI.jsonl').read_bytes().splitlines()]
    batches=[]
    for i in range(0,len(rows),8):
        one=rows[i:i+8]
        batches.append(tuple(b''.join(bytes.fromhex(x[k]) for x in one) for k in ('input_hex','output_hex')))
    seq=expected_schedule(16,history_scans=3)
    schedule=bytearray()
    transcript=bytearray()
    for i,v in enumerate(seq):
        if i in (0,420):
            schedule.extend(b'1' if i==0 else b'2')
        key,value=batches[v&127]
        schedule.extend((b'D' if v>=128 else b'R')+key)
        transcript.extend(key+value)
    known=json.loads((parent.OUT/'CHECK.json').read_bytes())['native']
    need(sha(transcript)==known['transcript'] and len(seq)*8==known['calls']==6720,'real request order')
    return bytes(schedule),bytes(transcript)


def run(library):
    data=library.read_bytes()
    need(sha(data)==LIBRARY,'pinned artifact')
    src=worker()
    schedule,transcript=stream()
    results=[]
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        for name,b in [('service.py',src),('trace.so',data)]:
            (root/name).write_bytes(b)
            (root/name).chmod(0o400)
        for cap in (0,30):
            p=subprocess.run([sys.executable,'-I','-B','service.py',str(cap)],input=schedule,cwd=root,
                             capture_output=True,timeout=30)
            need(p.returncode==0 and not p.stderr,'worker execution')
            want=bytearray.fromhex(LIBRARY)
            for i,v in enumerate(expected_schedule(16,history_scans=3)):
                if i in (0,420):
                    want.extend(b'1' if i==0 else b'2')
                want.append(int(cap and v<128))
                want.extend(transcript[i*512+320:(i+1)*512])
            want.extend(struct.pack('>Q',6720)+bytes.fromhex(sha(transcript)))
            need(p.stdout.startswith(want),'every response')
            extra=json.loads(p.stdout[len(want):])
            need(extra['hits']==(780 if cap else 0) and extra['scalar_calls']==(480 if cap else 6720),'actual calls')
            results.append({k:v for k,v in extra.items() if k not in ('phase_ns','peak_process_bytes')})
    return dict(service=sha(src),library=LIBRARY,transcript=sha(transcript),standalone=results,host=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('library',type=Path)
    print(json.dumps(run(p.parse_args().library),indent=2))
