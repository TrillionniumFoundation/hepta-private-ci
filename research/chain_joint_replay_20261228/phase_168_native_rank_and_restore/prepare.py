"""Unpack already obtained public G17A payloads. Never score inputs or construct new shards."""
from base64 import b64decode,b64encode
from hashlib import sha256
import argparse
import json
from pathlib import Path
import re
import struct
import zlib

HERE = Path(__file__).resolve().parent
H = lambda b: sha256(b).hexdigest()
REFERENCE = '2790ec36a9a84da4144b0c6c47b96a90f4507ee38fdd6fd872f56f11f880b3c2'
SOURCE = '1db506fd53cda0e29a90e3f78f4965bb89195662ea218650b972d29f07dbff56'
INPUT = '5534ef21d7c0f4bffdf64286d15415480b8fd81ce28436d9c207652fe54d2e63'
THIRD = '72c6294cd28a71254f3581e96c72a06c1085f54d4b5a2aa6f124d8d1ad921dfe'
FRAMES = ['1e63ef3f7fe704b89ae66cee84c1df1b358e383a5bc43e9de407c03086bd0691',
          'fe3d0b88de0ec368f2dd609358769061612c4d631cc4bb73fcc8bb2c71ce6849',
          'bff806d4185d8b22f8810c8757df300f48041971a779dc67750b847dbdd63ace']
ROLES = dict(manifest=108,body=1093,offset=514)
PACK = 'ab2945844bb1cf663089b223ac5e4dbf4c9fd01ae6607d58c303bd98faaceaeb'


def need(ok,scope):
    if not ok:
        raise ValueError(scope)


def original(folder):
    raw=(folder/'relative156.py').read_bytes()
    data=(folder/'rog.json').read_bytes()
    need(H(raw)==SOURCE and H(data)==REFERENCE and (folder/'desktop.json').read_bytes()==data,'reference')
    compressed=re.findall(rb"(?m)^ *(?:m|raw)=zlib.decompress\(base64.b64decode\(b'([A-Za-z0-9+/=]+)'",raw)
    third,joined=[zlib.decompress(b64decode(x,validate=True)) for x in compressed]
    pieces={'expected.json':data,'features.i8':joined[3084:],
            '0.i16le':joined[:1542],'1.i16le':joined[1542:3084],'2.i16le':third}
    rows=json.loads(data)['rows']
    for j,(role,n) in enumerate(ROLES.items()):
        f=(folder/f'fetch{j}.json').read_bytes()
        need(H(f)==FRAMES[j],'frame source')
        for i,(item,version) in enumerate(zip(json.loads(f),rows,strict=True)):
            reply=bytes.fromhex(item['response'])
            need(item['index']==i and item['kind']==role and item['host']==('desktop','rog')[(i+j)%2]
                 and item['request']=='47455431'+version[role] and len(reply)==n+4
                 and int.from_bytes(reply[:4],'big')==n,'GET1')
            pieces[f'{i}.{role}']=reply[4:]
    return pieces


def check(parts):
    raw=parts['expected.json']
    need(H(raw)==REFERENCE and len(raw)==2376,'frozen expected result')
    data=json.loads(raw)
    need(set(parts)=={'expected.json','features.i8'} | {f'{i}.{role}' for i in range(3)
         for role in (*ROLES,'i16le')},'14 artifacts')
    x=parts['features.i8']
    need(len(x)==257*271 and H(parts['0.i16le']+parts['1.i16le']+x)==INPUT==data['input_sha256']
         and H(parts['2.i16le'])==THIRD,'original input identity')
    for vector in struct.iter_unpack('<257b',x):
        need(vector[-1]==8 and -8<=min(vector)<=max(vector)<=8,'feature contract')
    for i,v in enumerate(data['rows']):
        w=parts[f'{i}.i16le']
        need(len(w)==1542 and H(w)==v['matrix'],'original file')
        for name,n in ROLES.items():
            b=parts[f'{i}.{name}']
            need(len(b)==n and H(b)==v[name],'frozen payload')
        header=struct.pack('<4sBBHHH',b'G17A',int(i!=0),3,257,1093,514)
        need(parts[f'{i}.manifest']==header+b''.join(bytes.fromhex(v[k]) for k in ('matrix','body','offset')),
             'published manifest bytes')
    return data['rows']


def bundle(parts):
    wire=json.dumps({k:b64encode(v).decode() for k,v in parts.items()},sort_keys=True,separators=(',',':'))
    return b64encode(zlib.compress(wire.encode(),9))+b'\n'


def load():
    p=(HERE/'inputs.zb64').read_bytes()
    need(H(p)==PACK,'fixture bundle')
    items=json.loads(zlib.decompress(b64decode(p.rstrip(b'\n'),validate=True)))
    data={k:b64decode(v,validate=True) for k,v in items.items()}
    return data,check(data)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('dest',nargs='?',type=Path)
    ap.add_argument('--actual159',type=Path)
    args=ap.parse_args()
    parts,rows=load()
    if args.actual159:
        need(original(args.actual159)==parts,'independent source')
    if args.dest:
        args.dest.mkdir(mode=0o700)
        for name,raw in parts.items():
            with (args.dest/name).open('xb') as out:
                out.write(raw)
    print('G17A fixture',PACK,len(parts),sum(map(len,parts.values())),len(rows),H(parts['features.i8']))


if __name__=='__main__':
    main()
