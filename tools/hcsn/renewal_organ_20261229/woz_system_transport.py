"""Isolated numeric consumer. Process is fed one 9-byte frame per user turn,
and the NEXT frame depends on its 5-byte output. No transcript enters it.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess as sp
import sys
from tempfile import TemporaryDirectory

import woz_system as adapter
import woz_system_core as core
import woz_predict as original
import hia_q38 as h

ROOT=Path(__file__).resolve().parent
need=original.need

def reconstruct(folder,split,work):
    source=json.loads((ROOT/'results/woz_seal.json').read_bytes())[split]
    out=[]
    order=sha256()
    seen=sha256()
    made=sha256()
    warm=0
    n=0
    runner='woz_system_worker.py'
    env=dict(PATH=os.defpath,PYTHONNOUSERSITE="1")
    with sp.Popen([sys.executable,'-B','-u',runner],cwd=work,env=env,stdin=sp.PIPE,
                  stdout=sp.PIPE,stderr=sp.PIPE,bufsize=0) as proc:
        try:
            for uid,first,line,earlier in original.messages(split,folder):
                order.update(uid.encode())
                if first:
                    state=core.EMPTY
                    n+=1
                hint=adapter.hint(earlier)
                pending=core.suspend(state,hint)
                target=core.prepare(state,hint)
                saved,restored=core.resume(pending)
                need(saved==state and len(pending)==5 and core.suspend(saved,restored)==pending,"cue checkpoint")
                ready=core.prepare(saved,restored)
                need(target==ready,"changed numeric input")
                packet=ready+adapter.event(line)
                need(len(packet)==9 and proc.stdin.write(packet)==9,"short write")
                seen.update(packet)
                state=proc.stdout.read(5)
                need(len(state)==5,"short response")
                made.update(state)
                out.append(adapter.visible(state))
                warm+=1
            proc.stdin.close()
            need(proc.wait(timeout=30)==0 and not proc.stdout.read(),"worker")
            stat=json.loads(proc.stderr.read())
        finally:
            if proc.poll() is None:
                proc.kill()
    need(stat['n']==source["users"]==warm and n==source['dialogues'],"population")
    need(stat['h_calls']==30*warm and stat['weights']==core.WEIGHT_SHA256,"calls")
    need(stat['input_sha256']==seen.hexdigest() and stat['output_sha256']==made.hexdigest(),"receipts")
    need(not stat['text_adapter_loaded'] and not stat['source_model_loaded'],"consumer scope")
    output=sha256(original.chars(out)).hexdigest()
    need(order.hexdigest()==source['uids_sha256'] and output==source['arms']['system']['hash'],"parity")
    return dict(worker=stat,equal_to_system=output,dialogs=n,users=warm,checkpoint_bytes=5,
                bytes_received=warm*9,bytes_sent=warm*5)

def main(folder):
    report=dict(production_admission=False,actions=0,source={})
    for name in ('woz_system.py','woz_system_core.py','woz_system_worker.py','woz_system_transport.py',
                 'results/woz_seal.json'):
        report['source'][name]=sha256((ROOT/name).read_bytes()).hexdigest()
    with TemporaryDirectory(prefix='offline_hia_') as tmp:
        work=Path(tmp)
        for name in ('woz_system_worker.py','woz_system_core.py','hia_q38.py','hia_q38.hepta'):
            (work/name).write_bytes((ROOT/name).read_bytes())
        # Copy only the known kernel. The worker checks this hash independently.
        path=Path(os.environ.get('HEPTA_Q38_ELF',ROOT/h.ELF_NAME))
        lib=path.read_bytes()
        need(sha256(lib).hexdigest()==h.ELF,"kernel")
        (work/h.ELF_NAME).write_bytes(lib)
        for split in ('test','dev'):
            report[split]=reconstruct(folder,split,work)
    return report

if __name__=="__main__":
    print(json.dumps(main(Path(sys.argv[1])),indent=2,sort_keys=True))
