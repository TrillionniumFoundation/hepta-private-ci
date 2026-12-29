"""Read-only restart classifier. Trusted input is outside the directory under examination."""
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import sys


def digest(data):
    return sha256(data).digest()


def need(ok):
    if not ok:
        raise ValueError('unconfirmed transition')


def classify(folder,external):
    def read(name,lengths):
        p=folder/name
        need(not p.is_symlink() and p.is_file() and p.stat().st_size in lengths)
        data=p.read_bytes()
        need(len(data) in lengths)
        return data
    def pin(name):
        x=bytes.fromhex(external[name])
        need(len(x)==32)
        return x
    def checkframe(b,i,k):
        need(len(b)==196816 and b[:8]==b'HCSNFR01' and b[8:40]==pin(k))
        need(b[40:48]==struct.pack('<Q',i) and digest(b[:-32])==b[-32:])
    need(external['scope']=='denoland/deno:254549617' and external['window']==[1,2,8,9])
    old=read('old.journal',{3592})
    previous=read('8.frame',{196816})
    intent=read('9.intent',{197424})
    need(digest(old)==pin('history') and digest(previous)==pin('prior') and digest(intent)==pin('pending'))
    checkframe(previous,8,'from_id')
    need(previous[48:80]==pin('floor')==old[-96:-64])
    need(intent[:16]==b'PREDWAL1'+struct.pack('>Q',9) and intent[16:48]==pin('prior'))
    tick= intent[176:608]
    image=intent[608:]
    checkframe(image,9,'to_id')
    need(tick[:16]==struct.pack('>QQ',9,9000) and digest(tick[:-32])==tick[-32:])
    need(intent[112:144]==image[80:112] and intent[144:176]==tick[144:176])
    need(tick[304:336]==pin('floor') and tick[336:368]==image[48:80])
    need(struct.unpack('>8q',tick[240:304])==struct.unpack('<8q',previous[112:176]))
    block=read('journal',{176,608})
    before=block[:176]
    need(before[:8]==b'HPTNSJ02' and before[104:112]==struct.pack('>Q',8) and
         before[112:144]==pin('floor') and before[40:104]==old[40:104])
    need(digest(before[:-32])==before[-32:] and digest(before)==intent[48:80] and
         digest(before+tick)==intent[80:112])
    linked=os.path.lexists(folder/'9.frame')
    if len(block)==176:
        need(not linked)
        return dict(action='pending_without_commit',minimum_repeated_calls=1)
    need(block==before+tick)
    if linked:
        need(read('9.frame',{196816})==image)
    return dict(action='exact_existing_link' if linked else 'exact_pending_link',
                minimum_repeated_calls=0,expected_witness=digest(image).hex(),
                expected_segment=digest(block).hex(),expected_checkpoint=tick[336:368].hex())


if __name__=='__main__':
    try:
        answer=classify(Path(sys.argv[1]),json.load(sys.stdin))
    except (OSError,KeyError,ValueError,TypeError):
        print('unconfirmed')
        sys.exit(3)
    print(json.dumps(answer,separators=(',',':')))
