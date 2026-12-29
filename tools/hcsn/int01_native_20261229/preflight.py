"""Exercise the isolated native worker with independent streamed layer results, before host qualification."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from verify_native import HERE,OUT,WIDE,CASES,STEPS,LIBRARY,sha,read,need,TAU,F
from trace_math import trunc


def vector_stream(label):
    scan=read(WIDE/'SWEEP_SMALL.json' if label=='SMALL' else OUT/f'SCAN_{label}.json')
    states={}
    changed=visible=0
    for r in scan['records']:
        for part,tau in TAU.items():
            drive=r['scores_q24'][:8]
            if r['index']==1:
                states[part]=[v*F for v in drive]
                continue
            inp=bytearray()
            ans=bytearray()
            for j,(x,d) in enumerate(zip(states[part],drive,strict=True)):
                nxt=trunc(x*tau+d*1000*F,tau+1000)
                alt=trunc(trunc(x,F)*F*tau+d*1000*F,tau+1000)
                changed+=int(nxt!=alt)
                visible+=int(trunc(nxt,F)!=trunc(alt,F))
                inp.extend(x.to_bytes(16,'big',signed=True)+struct.pack('>qQQ',d,tau,1000))
                ans.extend(nxt.to_bytes(16,'big',signed=True)+struct.pack('>q',trunc(nxt,F)))
                states[part][j]=nxt
            yield bytes(inp),bytes(ans),changed,visible


def check(library):
    lib=library.read_bytes()
    need(sha(lib)==LIBRARY,'pinned native artifact')
    service=(HERE/'service.py').read_bytes()
    summary={}
    with tempfile.TemporaryDirectory(prefix='hia-worker-preflight-') as tmp:
        root=Path(tmp)
        for filename,b in [('service.py',service),('trace.so',lib)]:
            (root/filename).write_bytes(b)
            (root/filename).chmod(0o400)
        def trial(raw):
            return subprocess.run([sys.executable,'-I','-B','service.py'],cwd=root,input=raw,
                                  timeout=20,capture_output=True)
        for label,size in CASES.items():
            seq=list(vector_stream(label))
            need(len(seq)==4*(STEPS[size]-1),'stream length')
            req=b''.join(item[0] for item in seq)
            out=b''.join(item[1] for item in seq)
            h=sha256(b''.join(a+b for a,b,_,_ in seq))
            n=8*len(seq)
            want=bytes.fromhex(LIBRARY)+out+struct.pack('>Q',n)+h.digest()
            proc=trial(req)
            need(proc.returncode==0 and not proc.stderr and proc.stdout==want,'full pipe equality')
            summary[label]=dict(calls=n,request=sha(req),response=sha(out),ordered_transcript=h.hexdigest(),
                                lost_low_bits_changes_state=seq[-1][2],lost_low_bits_changes_projection=seq[-1][3])
        first=seq[0][0]
        negatives=[]
        for tag,raw,why in [('partial',first[:-1],b'request'),('tau_zero',first[:24]+bytes(8)+first[32:],b'domain'),
                            ('dt_zero',first[:32]+bytes(8)+first[40:],b'domain'),
                            ('drive_high',first[:16]+struct.pack('>q',(1<<27)+1)+first[24:],b'domain'),
                            ('state_high',((1<<64)+1).to_bytes(16,'big')+first[16:],b'domain')]:
            bad=trial(raw)
            need(bad.returncode!=0 and bad.stdout==bytes.fromhex(LIBRARY) and why in bad.stderr,'negative '+tag)
            negatives.append(tag)
        (root/'trace.so').unlink()
        (root/'trace.so').write_bytes(b'wrong identity')
        bad=trial(first)
        need(bad.returncode!=0 and not bad.stdout and b'library identity' in bad.stderr,'unbound artifact')
        negatives.append('wrong_identity')
    return dict(library=LIBRARY,service=sha(service),independent_streams=summary,negative_rejections=negatives,
                host_ran=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('library',type=Path)
    print(json.dumps(check(p.parse_args().library),indent=2))
