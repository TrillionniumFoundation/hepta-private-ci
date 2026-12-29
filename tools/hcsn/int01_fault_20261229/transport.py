"""Reconstruct the deterministic warmup and fault bytes independently of the Rust test process."""
from pathlib import Path
import argparse
import json
import struct
import subprocess
import sys
import tempfile

from fault_job import worker,need,sha,LIBRARY
from replay import stream
from trace_math import F,trunc


def packets(g):
    _,transcript=stream()
    begin=g*420
    # Extract each new eight-lane decision once, in temporal-role order.
    from verify_native import expected_schedule
    seq=expected_schedule(16,history_scans=3)
    warm=b''.join(transcript[512*i:512*(i+1)] for i in range(begin,begin+420) if seq[i]>=128)
    need(len(warm)==30*512,'cold vectors')
    faulty=bytearray(warm[:512])
    faulty[335]^=1
    x=int.from_bytes(warm[320:336],'big',signed=True)
    y=int.from_bytes(faulty[320:336],'big',signed=True)
    p=int.from_bytes(warm[336:344],'big',signed=True)
    need(abs(x-y)==1 and trunc(x,F)==trunc(y,F)==p,'one hidden bit')
    data=dict(clean_receipt=sha(warm+warm),bad_receipt=sha(warm+faulty),old=str(x),
              injected=str(y),projection=p,expected_replay_key=sha(warm[:320]))
    return warm,bytes(faulty),data


def check(library):
    lib=library.read_bytes()
    need(sha(lib)==LIBRARY,'library pin')
    rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        for name,b in [('trace.so',lib),('service.py',worker())]:
            file=root/name
            file.write_bytes(b)
            file.chmod(0o400)
        for g in [0,1]:
            warm,one,data=packets(g)
            rows.append(data)
            for flipped in (False,True):
                msg=bytearray(b'1')
                reply=bytearray.fromhex(LIBRARY)
                reply.extend(b'1')
                for series,tag in [(warm,b'D'),(one if flipped else warm,b'R')]:
                    if flipped and tag==b'R':
                        msg.extend(b'F')
                        reply.extend(b'F')
                    for i in range(0,len(series),512):
                        msg.extend(tag+series[i:i+320])
                        reply.append(int(tag==b'R'))
                        reply.extend(series[i+320:i+512])
                hits=1 if flipped else 30
                reply.extend(struct.pack('>Q',(30+hits)*8))
                reply.extend(bytes.fromhex(data['bad_receipt' if flipped else 'clean_receipt']))
                proc=subprocess.run([sys.executable,'-I','-B','service.py','30','diagnostic'],cwd=root,input=msg,
                                    capture_output=True,timeout=20)
                need(proc.returncode==0 and not proc.stderr and proc.stdout.startswith(reply),'full wire equality')
                counts=json.loads(proc.stdout[len(reply):])
                need(counts['scalar_calls']==240 and counts['hits']==hits,'warmup census')
            # The diagnostic operation is not accepted in the normal study protocol.
            proc=subprocess.run([sys.executable,'-I','-B','service.py','30'],cwd=root,input=msg,
                                capture_output=True,timeout=20)
            need(proc.returncode!=0 and b'RuntimeError: frame' in proc.stderr,'isolated control opcode')
    return dict(generations=rows,service=sha(worker()),artifact=LIBRARY,normal_mode_rejects_fault=True,host=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('library',type=Path)
    print(json.dumps(check(p.parse_args().library),indent=2))
