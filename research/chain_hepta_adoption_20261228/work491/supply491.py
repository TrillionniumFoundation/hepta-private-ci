"""Static piece store. A one-byte ready/release pair marks each prepared response."""
import hashlib
import json
from pathlib import Path
import struct
import sys

H=struct.Struct('>cBHI')
def main():
    data={}
    for path in Path('.').glob('*.bin'):
        digest=bytes.fromhex(path.stem)
        b=path.read_bytes()
        if hashlib.sha256(b).digest()!=digest:
            raise ValueError('identity')
        data[digest]=b
    order=sorted(data)
    src=sys.stdin.buffer
    dst=sys.stdout.buffer
    sent=hashlib.sha256()
    seen=hashlib.sha256()
    tx=rx=0
    gates=[]
    def take(n):
        nonlocal rx
        b=src.read(n)
        if len(b)!=n:
            raise ValueError('incomplete command')
        rx+=len(b)
        seen.update(b)
        return b
    def put(b):
        nonlocal tx
        dst.write(b)
        dst.flush()
        tx+=len(b)
        sent.update(b)
    while True:
        cmd,stage,bits,size=H.unpack(take(H.size))
        if size or bits>=1<<len(order):
            raise ValueError('selector')
        if cmd==b'I':
            content=b''.join(k+struct.pack('>H',len(data[k])) for k in order)
            answer=b'L'
        elif cmd==b'G':
            content=b''.join(data[k] for i,k in enumerate(order) if bits>>i&1)
            answer=b'D'
            put(b'Y')
            if take(1)!=b'T':
                raise ValueError('release')
            gates.append(stage)
        elif cmd==b'X':
            answer,content=b'K',b''
        else:
            raise ValueError('operation')
        put(H.pack(answer,stage,bits,len(content))+content)
        if cmd==b'X':
            break
    print(json.dumps(dict(received=seen.hexdigest(),sent=sent.hexdigest(),request_B=rx,
                          response_B=tx,gated=gates,pieces=len(order),payload_B=sum(map(len,data.values())))),
          file=sys.stderr)

if __name__=='__main__':
    main()
