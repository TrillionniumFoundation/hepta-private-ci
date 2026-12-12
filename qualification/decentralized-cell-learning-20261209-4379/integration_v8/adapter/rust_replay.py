"""Replay frozen recorded features only, with an exact independent integer verifier."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import base64
import json
import struct
import subprocess
import sys
import time
import zlib

QUALIFIED='f4f2721a1405799d2188b03c0e9d3c0d99a1a19f09277f955f6312eb674dfca7'
Q=2**24


def need(test,why):
    if not test:raise ValueError(why)


def sha(b):
    return sha256(b).hexdigest()


def encode(x):
    return json.dumps(x,separators=(',',':'),sort_keys=True,allow_nan=False).encode()


def qvec(x):
    return struct.pack('>Q',len(x))+struct.pack('>'+str(len(x))+'q',*x)


def verify(candidate,obs,sparse,output):
    head=candidate['head']
    n=head['action_width']
    width=head['input_width']
    q=head['weights_q24']
    logits=[]
    for r in range(n):
        z=Q*head['bias_q24'][r]+sum(q[r*width+j]*v for j,v in sparse)
        logits.append((-1 if z<0 else 1)*(abs(z)//Q))
    x=qvec(obs['features_q24'])
    inp=sha256(b'hepta.neuron.shared-encoder.input.q24.v1'+x).digest()
    ft=sha256(b'hepta.neuron.shared-encoder.feature.q24.v1'+x).digest()
    cell=head['cell_id'].encode()
    hh=head['expected_head_digest']
    act=sha(b'hepta.neuron.cell-head.action.v1'+struct.pack('>Q',len(cell))+cell+
            struct.pack('>Q',candidate['generation'])+bytes.fromhex(candidate['encoder_digest'])+
            bytes.fromhex(hh)+inp+ft+qvec(logits)+struct.pack('>qqB',0,0,0))
    expected=dict(request_id=obs['request_id'],input_digest=inp.hex(),feature_digest=ft.hex(),
                  action_digest=act,head_digest=hh,action_logits_q24=logits,
                  value_q24=0,uncertainty_q24=0,abstain=False)
    need(encode(output)==encode(expected),'row '+obs['request_id']+' '+
         ','.join(k for k,v in expected.items() if output.get(k)!=v))
    return output['action_logits_q24']


def replay(exe,work,domain,data):
    candidate=data['candidate']
    cbytes=encode(candidate)
    head=candidate['head']
    hh=head['expected_head_digest']
    width=head['input_width']
    na=head['action_width']
    rows=data['sparse']
    need(width==768 and len(rows)>0 and candidate['authority_claimed'] is False and
         candidate['fresh_encoder_forwards']==0,'replay scope')
    pred,logits,actions=sha256(),sha256(),sha256()
    records=[]
    with TemporaryDirectory(dir=work) as tmp:
        root=Path(tmp)
        cfile=root/'candidate.json'
        cfile.write_bytes(cbytes)
        for start in range(0,len(rows),96):
            window=rows[start:start+96]
            obs=[]
            for n,sp in enumerate(window,start):
                x=[0]*width
                for j,v in sp:
                    need(0<=j<width and 0<abs(v)<=8*Q and x[j]==0,'indices')
                    x[j]=v
                obs.append(dict(request_id='tau-'+domain+'-'+str(n),features_q24=x))
            data=encode(dict(schema='hepta.native.masked-cell-head-replay.v1',
                             expected_head_digest=hh,observations=obs))
            ofile=root/'observations.json'
            ofile.write_bytes(data)
            dest=root/('reply'+str(start)+'.json')
            tick=time.perf_counter_ns()
            proc=subprocess.run([exe,'replay',cfile,ofile,dest],cwd=root,timeout=25,
                                stdin=subprocess.DEVNULL,capture_output=True)
            duration=time.perf_counter_ns()-tick
            need(proc.returncode==0, 'replay failed '+proc.stderr.decode(errors='replace')[:220])
            raw=dest.read_bytes()
            decoded=json.loads(raw)
            outputs=decoded.pop('outputs')
            envelope=dict(schema='hepta.native.masked-cell-head-replay-result.v1',
                          candidate_bytes_digest=sha(cbytes),observation_bytes_digest=sha(data),
                          head_digest=hh,authority_claimed=False,fresh_encoder_forwards=0)
            need(len(outputs)==len(obs) and encode(decoded)==encode(envelope),'envelope')
            for x,sp,out in zip(obs,window,outputs):
                y=verify(candidate,x,sp,out)
                logits.update(struct.pack('<'+str(na)+'q',*y))
                pred.update(struct.pack('<q',y.index(max(y))))
                actions.update(bytes.fromhex(out['action_digest']))
            records.append(dict(start=start,rows=len(outputs),observation_sha256=sha(data),
                                result_sha256=sha(raw),process_elapsed_ns=duration,exit=proc.returncode))
    return dict(candidate_sha256=sha(cbytes),head=hh,rows=len(rows),action_logits=len(rows)*na,
                logits=logits.hexdigest(),argmax=pred.hexdigest(),actions=actions.hexdigest(),
                invocations=len(records),batches=records)


def main():
    _,binary,newdir,expected=sys.argv
    exe=Path(binary).resolve(strict=True)
    work=Path(newdir).absolute()
    need(sha(exe.read_bytes())==QUALIFIED,'binary')
    payload=sys.stdin.buffer.read(1048577).strip()
    need(len(payload)<=1048576 and sha(payload)==expected,'transport')
    body=zlib.decompress(base64.b64decode(payload,validate=True))
    source=json.loads(body)
    work.mkdir(mode=0o700)
    need(set(source)=={'retail','airline'},'domains')
    result={dm:replay(exe,work,dm,data) for dm,data in sorted(source.items())}
    need(sha(exe.read_bytes())==QUALIFIED,'binary changed')
    report=dict(binary_sha256=QUALIFIED,payload_sha256=expected,payload_uncompressed_sha256=sha(body),
                domains=result,role='recorded feature replay',masked_edit=False,fresh_encoder_forwards=0,
                authority_claimed=False)
    log=encode(report)
    with (work/'evidence.json').open('xb') as fd:fd.write(log)
    print(encode(dict(evidence_bytes=len(log),evidence_sha256=sha(log),
                      domains={dm:{k:v for k,v in r.items() if k!='batches'}
                               for dm,r in result.items()})).decode())


if __name__=='__main__':main()
