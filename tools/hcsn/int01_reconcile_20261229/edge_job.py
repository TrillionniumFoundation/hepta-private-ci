"""Generate a source-only checked Rust replay for 76 original and 12 boundary batches."""
import argparse
import base64
import json
import os
from pathlib import Path
import struct
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from endpoints import OUT,F,S,T,H,packets,trunc,core,job,sha,need

UPSTREAM='e1a1f48364d34bff7d273d05292ec8b96446bf51eeaa35510ab0a80d33c84c61'
GATE='78bb4e533694e8a104efb59e98fb32b25d531a49ffad8b3816a693955c8bab83'
ABI='649430af2f0b124ecabc7626ec15ba144e4270282129c20a50093e0f7aa37f72'


def corpus(repo):
    abi=(repo/'research/hcsn_int01_native_20261229/ABI.jsonl').read_bytes()
    need(sha(abi)==ABI,'physical ABI')
    rows=list(map(json.loads,abi.splitlines()))
    need(len(rows)==608,'original decisions')
    originals=[tuple(b''.join(bytes.fromhex(x[k]) for x in rows[i:i+8]) for k in ('input_hex','output_hex'))
               for i in range(0,len(rows),8)]
    boundary=json.loads((OUT/'EDGE.json').read_text())
    extra=[(bytes.fromhex(x['request']),bytes.fromhex(x['response'])) for x in boundary['cases']]
    need(extra==list(packets()) and boundary['native']==core.LIBRARY and boundary['lanes']==96,'endpoints')
    return originals,extra


def inspect(groups):
    unique=[]
    overflow=correct=without_projection=outside_host=0
    positive=negative=0
    for request,response in groups:
        need(len(request)==320 and len(response)==192,'batch')
        pair=set()
        for i in range(8):
            src=request[i*40:(i+1)*40]
            out=response[i*24:(i+1)*24]
            old=int.from_bytes(src[:16],'big',signed=True)
            drive,tau,dt=struct.unpack('>qQQ',src[16:])
            pair.add((tau,dt))
            need(abs(old)<=S and abs(drive)<=H and 1<=tau<=T and 1<=dt<S,'domain')
            target=drive*F
            q=trunc(tau*(old-target),tau+dt)
            rem=tau*(old-target)-q*(tau+dt)
            base=target+q
            correction=int(base<0 and rem>0)-int(base>0 and rem<0)
            x=base+correction
            check=trunc(tau*old+dt*target,tau+dt)
            p=trunc(check,F)
            need(x==check and out==x.to_bytes(16,'big',signed=True)+p.to_bytes(8,'big',signed=True),'arithmetic')
            overflow+=int(not -(1<<127)<=target*dt<1<<127)
            correct+=int(correction!=0)
            positive+=int(correction==1)
            negative+=int(correction==-1)
            without_projection+=int(abs(x^1)<=S and trunc(x^1,F)==p)
            outside_host+=int(dt==S-1)
            unique.append(src)
        need(len(pair)==1,'per-batch time')
    n=len(groups)
    return dict(rows=len(unique),distinct=len(set(unique)),positive_adjustments=positive,
                negative_adjustments=negative,kernel_only_max_dt=outside_host,
                counts=[n,255*n,320*n,192*n,2*n,2560*n,1024*n,512*n,without_projection,overflow,correct,n])


def source(repo,later):
    raw=(later/'codex-rs/hepta-neuron/src/temporal_trace_v2.rs').read_bytes()
    gate=(repo/'tools/hcsn/int01_owner_20261229/vm_gate.rs').read_bytes()
    need(sha(raw)==UPSTREAM and sha(gate)==GATE,'Rust source')
    src=raw.decode()
    constants=src[src.index('const H:'):src.index('/// Implicit-Euler')].rstrip()
    integral=src[src.index('fn integrate_q61('):src.index('#[cfg(test)]')].rstrip()
    return constants,integral,gate.decode()


def package(repo,later):
    constants,integral,gate=source(repo,later)
    rust=(HERE/'edge.rs').read_text().replace('__SOURCE__',constants+'\n'+integral).replace('__GATE__',gate)
    original,extra=corpus(repo)
    messages=original+extra
    frames=b''.join(x+y for x,y in messages)
    answers=b''.join(y for _,y in messages)
    expected=inspect(messages)['counts']
    pins=dict(rust_sha256=sha(rust.encode()),frames_sha256=sha(frames),committed_sha256=sha(answers),
              integrate_sha256=sha(integral.encode()),gate_sha256=sha(gate.encode()))
    runner=(repo/'tools/hcsn/int01_handoff_20261229/desktop.py').read_bytes()
    need(sha(runner)=='87fdbe19371c192b5229f7bec6dae6302343c25c72a195ff4efd15aa4296b327','driver')
    script=runner.decode().replace('__RECEIVER__',repr(rust)).replace('__FRAMES__',repr(base64.b64encode(frames)))
    script=script.replace('__PINS__',repr(pins)).replace('fields[:9]','fields[:12]').replace('fields)!=10','fields)!=13')
    script=script.replace('[12,15,1,1,2304,1536,768,84,48]',repr(expected))
    compile(script,'edge probe','exec')
    raw=script.encode()
    return raw,dict(pins,script=sha(raw),bytes=len(raw),physical=inspect(original),endpoints=inspect(extra),
                    all=inspect(messages))


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','later','output'):
        cli.add_argument(name,type=Path)
    a=cli.parse_args()
    script,meta=package(a.repo,a.later)
    os.umask(0o077)
    with a.output.open('xb') as f:
        f.write(script)
    print(json.dumps(meta,indent=2,sort_keys=True))
