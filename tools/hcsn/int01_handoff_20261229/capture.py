"""Send original 8-lane requests to fresh local HIA processes. Publication gate is external."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import struct
import subprocess
import sys
HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_int01_handoff_20261229'
sys.path.insert(0,str(HERE))
from provider import digest,require

PIN='649430af2f0b124ecabc7626ec15ba144e4270282129c20a50093e0f7aa37f72'
SIZES=('0.1B','0.5B','1B')
FAULTS=[('tick-9801',7),('tick-9802',7),('tick-9804',7),('tick-9806',7),('tick-9876',7),
        ('tick-9802',0),('tick-9804',4),('heap',7),('depth',7),('alloc1',7),('alloc2',7),
        ('status',7),('abort-stage',7),('abort-wire',7),('abort-exit',7)]


def fixture(repo):
    raw=(repo/'research/hcsn_int01_native_20261229/ABI.jsonl').read_bytes()
    require(digest(raw)==PIN,'actual frames')
    rows=defaultdict(list)
    for r in map(json.loads,raw.splitlines()):
        if r['generation']==2 and r['index'] in [2,3]:
            key=(SIZES.index(r['size']),r['partition'],r['index'])
            require(r['lane']==len(rows[key]),'lane sequence')
            rows[key].append(r)
    frames={}
    for key,g in sorted(rows.items()):
        req=b''.join(bytes.fromhex(r['input_hex']) for r in g)
        reply=b''.join(bytes.fromhex(r['output_hex']) for r in g)
        require(len(g)==8 and len(req)==320 and len(reply)==192,'shape')
        frames[key]=(req,reply)
    require(len(frames)==12,'all streams')
    return frames


def plan(frames):
    for key,(request,answer) in frames.items():
        if key==(0,1,3):
            for mode,lane in FAULTS:
                req=(request[:-8]+bytes(8)) if mode=='status' else request
                yield key,mode,lane,req,answer
        yield key,'ok',7,request,answer


def check_event(mode,lane,status,data,detail,answer):
    if mode=='ok':
        require(status==0 and data==answer and detail==dict(end='ok',completed=8,staged_bytes=192,lane_writes=[]),
                'original archive')
    elif mode.startswith('abort-'):
        n,rc=(0,20) if mode=='abort-stage' else (81,21) if mode=='abort-wire' else (192,22)
        require(status==rc and data==answer[:n] and detail['end']==mode and detail['completed']==8 and
                detail['staged_bytes']==192,'interruption')
    else:
        reason={'status':'status-5','heap':'heap','depth':'calls','alloc1':'allocation','alloc2':'allocation'}
        count=sum(k<=int(mode[5:]) for k in [9802,9804,9806]) if mode.startswith('tick-') else 0
        require(status==10 and data==b'' and detail['end']==reason.get(mode,'steps') and
                detail['completed']==lane and detail['staged_bytes']==24*lane and
                detail['lane_writes']==[9802,9804,9806][:count],'VM rejection')


def gate(actual,rc):
    if rc!=0 or len(actual)!=192:
        return None
    return tuple((int.from_bytes(row[:16],'big',signed=True),int.from_bytes(row[16:],'big',signed=True))
        for row in (actual[j:j+24] for j in range(0,192,24)))


def perform(repo,hepta):
    records=[]
    heads={}
    for key,mode,lane,req,answer in plan(fixture(repo)):
        src=key[:2]
        old=tuple(int.from_bytes(req[j:j+16],'big',signed=True) for j in range(0,320,40))
        if key[2]==2:
            heads[src]=(1,old)
        require((key[2]-1,old)==heads[src],'predecessor')
        snapshot=heads.copy()
        proc=subprocess.run([sys.executable,'-I','-B',str(HERE/'provider.py'),str(repo),str(hepta),
                             mode,str(lane)],capture_output=True,input=req,timeout=30)
        try:
            detail=json.loads(proc.stderr)
        except ValueError as exc:
            raise ValueError(('worker',mode,proc.returncode,proc.stderr[:1000])) from exc
        candidate=gate(proc.stdout,proc.returncode)
        # Assign only after all bytes and successful child exit. Numeric validation follows in Rust.
        if candidate is not None:
            heads[src]=(key[2],tuple(pair[0] for pair in candidate))
        require((candidate is not None)==(mode=='ok') and (heads==snapshot)==(mode!='ok'),'visible state')
        check_event(mode,lane,proc.returncode,proc.stdout,detail,answer)
        records.append(dict(key=list(key),mode=mode,lane=lane,request=digest(req),rc=proc.returncode,
            response_hex=proc.stdout.hex(),worker=detail,advanced=candidate is not None))
    require(len(records)==27 and len(heads)==6 and all(t==3 for t,_ in heads.values()),'all branches')
    return dict(abi_sha256=PIN,provider=digest((HERE/'provider.py').read_bytes()),records=records)


def evidence(repo):
    data=json.loads((OUT/'CAPTURE.json').read_bytes())
    require(data['abi_sha256']==PIN and data['provider']==digest((HERE/'provider.py').read_bytes()),'source pins')
    wire=bytearray()
    for r,(key,mode,lane,req,answer) in zip(data['records'],plan(fixture(repo)),strict=True):
        require(r['key']==list(key) and r['mode']==mode and r['lane']==lane and r['request']==digest(req)
                and r['advanced']==(mode=='ok'),'captured request')
        payload=bytes.fromhex(r['response_hex'])
        check_event(mode,lane,r['rc'],payload,r['worker'],answer)
        wire.extend(struct.pack('>BBBBH',*key,r['rc'],len(payload)))
        wire.extend(req+payload)
    return bytes(wire)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repo',type=Path)
    parser.add_argument('hepta',type=Path)
    parser.add_argument('--output',type=Path)
    a=parser.parse_args()
    raw=json.dumps(perform(a.repo.resolve(),a.hepta.resolve()),sort_keys=True,indent=2).encode()+b'\n'
    if a.output:
        a.output.write_bytes(raw)
    else:
        require(raw==(OUT/'CAPTURE.json').read_bytes(),'replay mismatch')
    print(digest(raw))
