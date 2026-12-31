"""Produce one self-contained page from the actual projected output. No CDN or network."""
from base64 import b64encode
from hashlib import sha256
from pathlib import Path
import json,sys

HERE=Path(__file__).resolve().parent
PAGE='33e85fdc711e9c3403ddd2b0bf7a626aa26469bb60d250e5ab428da34c7e6e71'
SLICES={
 'pen':(50336,5960,'f201e392678d865cbb4a3fadd215cbf8930bb3206f778c98c7375736a92193a2'),
 'sequence':(35840,8489,'81438ef00a36a91f1c56d6566580e25e741b8b3e1302afc4b02a896f2f096cdf')}


def need(ok):
    if not ok:
        raise ValueError('unexpected physical page')


def pack(path):
    raw=Path(path).read_bytes()
    need(sha256(raw).hexdigest()==PAGE and len(raw)==71680 and max(raw)==1)
    result={}
    for name,(start,n,pin) in SLICES.items():
        packed=bytearray((n+7)//8)
        for i,v in enumerate(raw[start:start+n]):
            packed[i//8]|=v<<(i%8)
        need(sha256(packed).hexdigest()==pin)
        result[name]=dict(pin=pin,data=b64encode(packed).decode())
    return result


def build(path,legacy=False):
    html=(HERE/'layout.in').read_text()
    code=(HERE/'reader.js').read_text()+'\n'+(HERE/'ui.js').read_text()
    if not legacy:
        code+='\n'+(HERE/'gesture.js').read_text()
    return html.replace('@PROGRAM@',code).replace('@DATA@',json.dumps(pack(path),separators=(',',':')))


if __name__=='__main__':
    print(build(sys.argv[1]),end='')
