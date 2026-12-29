"""Direct integer oracle. Use the actual clock recorded by the V2 checkpoint."""
from pathlib import Path
import base64
import json
import re
import struct
import zlib

from v2_job import need,sha,job,OUT
from verify_live import words

F=1<<37
Q=1<<24
TAU={1:86_400_000_000,2:30_001}
ZERO='0'*64


def trunc(n,d):
    return (1 if n>=0 else -1)*(abs(n)//d)


def decode(obs):
    if 'trace_frames' in obs:
        need('trace_frames_b64z' not in obs,'one encoding')
        return obs['trace_frames']
    raw=zlib.decompress(base64.b64decode(obs['trace_frames_b64z'],validate=True))
    need(sha(raw)==obs['trace_frames_sha256'],'trace transfer')
    rows=json.loads(raw)
    need(job.canonical(rows)==raw,'canonical trace payload')
    return rows


def terms(x):
    need(len(x)==8 and all(type(v)==str and str(int(v))==v and abs(int(v))<=1<<64 for v in x),'Q61 words')
    return list(map(int,x))


def trace_check(obs,reference,*,steps=2):
    need(steps in (2,16) and len(reference)==2*steps,'length')
    need(obs['trace_reopens']==4*steps and obs['old_schema_refusals']==4,'cold and version checks')
    previous={}
    rows=decode(obs)
    need(len(rows)==4*steps,'two roles per event')
    transitions=[]
    residuals=0
    negative_corrections=0
    for i,row in enumerate(rows):
        g,position=divmod(i,2*steps)
        index,role=divmod(position,2)
        key=(g,role)
        tau=TAU[role+1]
        ref=reference[i//2]
        need(row['generation']==g+1 and row['index']==index+1 and row['partition']==role+1,'scope')
        need(row['tau_micros']==tau and row['normalization']==sha(b'normalization'),'profile')
        config=(b'hepta.cell.temporal-trace.config.v2'+bytes.fromhex(ref['heads'])+
                bytes.fromhex(row['normalization'])+struct.pack('>QQQQ',g+1,8,tau,37))
        need(sha(config)==row['config'],'V2 native identity')
        stamp=row['monotonic_micros']
        need(type(stamp)==int and 0<stamp<1<<64,'checkpoint clock')
        current=terms(row['trace_q61'])
        projection=row['projection_q24']
        drive=row['drive_q24']
        need(len(drive)==8 and all(type(v)==int and abs(v)<=8*Q for v in drive)
             and drive==ref['scores_q24'][:8],'physical drive')
        need(len(projection)==8 and all(type(v)==int for v in projection),'projection shape')
        cp=row['checkpoint']
        need(re.fullmatch('[0-9a-f]{64}',cp) and cp!=ZERO,'checkpoint')
        if key not in previous:
            need(row['dt_micros'] is None and row['prior_q61'] is None
                 and row['checkpoint_before']==ZERO,'fresh lineage')
            need(current==[v*F for v in drive],'initial state')
        else:
            prior,time,before=previous[key]
            dt=stamp-time
            need(terms(row['prior_q61'])==prior and row['checkpoint_before']==before
                 and row['dt_micros']==dt==1000,'reopened predecessor')
            for lane,(x,z,y,p) in enumerate(zip(prior,drive,current,projection)):
                target=tau*x+dt*z*F
                need(trunc(target,tau+dt)==y,'integer Euler')
                residuals+=int(y%F!=0)
                negative_corrections+=int(y<0 and y%F!=0)
                transitions.append([g+1,role+1,lane,x,z,tau,dt,y,p])
        need(projection==[trunc(x,F) for x in current],'toward-zero projection')
        previous[key]=(current,stamp,cp)
    need(len(transitions)==32*(steps-1) and len({r['checkpoint'] for r in rows})==4*steps,'all trace transitions')
    return dict(states=4*steps,initial_lanes=32,updated_lanes=len(transitions),reopens=4*steps,
                nonzero_sub_q24=residuals,negative_nonmultiples=negative_corrections,
                rejections_v1=4,trace_sha256=sha(job.canonical(rows))),transitions


def abi_rows(size,transitions,*,steps=2):
    for slot,(gen,role,lane,old,drive,tau,dt,new,value) in enumerate(transitions):
        source=old.to_bytes(16,'big',signed=True)+struct.pack('>qQQ',drive,tau,dt)
        target=new.to_bytes(16,'big',signed=True)+struct.pack('>q',value)
        yield dict(size=size,generation=gen,index=2+(slot//16)%(steps-1),partition=role,lane=lane,
                   input_hex=source.hex(),output_hex=target.hex())


def export(folder,label,size):
    raw=(folder/(label+'.log')).read_text()
    rec=json.loads(raw.split('RESULT ')[1])
    obs=rec['diagnostics']['observed']
    hist=json.loads((job.OUT/f'WIDE_{label}.json').read_bytes())['wide']
    stats,events=trace_check(obs,hist)
    abi=b''.join(job.canonical(x)+b'\n' for x in abi_rows(size,events))
    return stats,abi


if __name__=='__main__':
    import sys
    from verify_live import CASES
    for label,size in CASES.items():
        _,payload=export(OUT,label,size)
        sys.stdout.buffer.write(payload)
