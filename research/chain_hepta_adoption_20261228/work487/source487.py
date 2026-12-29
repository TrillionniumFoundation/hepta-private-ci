"""One disposable fixture writer, or a read-only piece provider over two anonymous pipes."""
from pathlib import Path
import hashlib
import json
import runpy
import struct
import sys

HERE=Path(__file__).resolve().parent
HEADER=struct.Struct('>cBHI')
ROLES=(3,12,5,10,9,6,3,12,9,6,5,10)
DELTA={3:5,7:3}
def check(ok):
    if not ok:
        raise ValueError('piece provider')
def sha(b): return hashlib.sha256(b).digest()

def seed():
    sw=runpy.run_path(str(HERE.parent/'work468/switch468.py'))
    dest=Path('sink')
    dest.mkdir()
    for j in range(4):
        Path(str(j)).mkdir()
    placed=set()
    for version in 'AB':
        bodies=sw['example'](version)
        wire=sw['encode'](version,bodies)
        sw['decode'](wire)
        (dest/(version+'.tcv')).write_bytes(wire)
        for i,file in enumerate(bodies):
            for r,start in enumerate(range(0,len(file),16384)):
                k=i*3+r
                b=file[start:start+16384]
                h=sha(b).hex()
                if h in placed:
                    continue
                placed.add(h)
                mask=ROLES[k] if version=='A' else DELTA[k]
                for j in range(4):
                    if mask>>j & 1:
                        with (Path(str(j))/(h+'.bin')).open('xb') as f:
                            f.write(b)
    check(len(placed)==14)
    print(json.dumps(dict(pieces=len(placed),replicas=sum(1 for _ in Path('.').glob('*/*.bin')),
                          bytes=sum(p.stat().st_size for p in Path('.').glob('*/*.bin')))))

def serve():
    # The supply process reads only this directory's materialized chunks.
    pieces={}
    for file in Path('.').glob('*.bin'):
        data=file.read_bytes()
        key=bytes.fromhex(file.stem)
        check(key==sha(data))
        pieces[key]=data
    roster=sorted(pieces)
    listing=b''.join(h+len(pieces[h]).to_bytes(2,'big') for h in roster)
    src,dst=sys.stdin.buffer,sys.stdout.buffer
    inbound,outbound=hashlib.sha256(),hashlib.sha256()
    pulled=sent=calls=0
    while True:
        raw=src.read(HEADER.size)
        code,round_id,bits,n=HEADER.unpack(raw)
        check(not n and bits<(1<<len(roster)))
        if code==b'I':
            reply,body=b'L',listing
        elif code==b'G':
            check(bits)
            reply=b'D'
            body=b''.join(pieces[h] for i,h in enumerate(roster) if bits>>i & 1)
        else:
            check(code==b'X')
            reply,body=b'K',b''
        answer=HEADER.pack(reply,round_id,bits,len(body))+body
        dst.write(answer)
        dst.flush()
        calls+=1
        inbound.update(raw)
        outbound.update(answer)
        pulled+=len(raw)
        sent+=len(answer)
        if code==b'X':
            break
    print(json.dumps(dict(calls=calls,request_B=pulled,response_B=sent,
        received=inbound.hexdigest(),sent=outbound.hexdigest(),
        pieces=len(roster),payload_B=sum(map(len,pieces.values())))),file=sys.stderr)

if __name__=='__main__':
    if sys.argv[1:]==['seed']:
        seed()
    elif sys.argv[1:]==['serve']:
        serve()
    else:
        raise SystemExit(2)
