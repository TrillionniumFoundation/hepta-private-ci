"""Reconstruct the isolated installer from pinned public files and source changes."""
from pathlib import Path
from hashlib import sha256
import base64
import lzma
import argparse
import json
import port

HERE=Path(__file__).resolve().parent
OVERLAY='6be262f5af08536d7739a83d4b6ebb95e843cbb784232866d45636d7c3a66c0a'
DRIVER='5000ab4e57eadf1c6f0bb5b7cd31d749de2405494540f2b2f2b0efa64a092d1c'


def read(p,h):
    b=p.read_bytes()
    if sha256(b).hexdigest()!=h:
        raise ValueError(p.name)
    return b


def pack(roots):
    overlay=json.loads(read(HERE/'overlay.json',OVERLAY))
    template=read(HERE/'isolated.in',DRIVER).decode()
    encode=lambda b: base64.b64encode(b).decode()
    files=port.source(roots)
    for p,t in files['main'].items():
        if (roots['latest']/p).read_bytes()!=t.encode():
            raise ValueError('main moved on scoped source '+p)
    changes=port.patch(files)
    patch={p.removeprefix('codex-rs/'): encode(s.encode()) for p,s in changes.items()}
    blobs={}
    for oid,(branch,name) in overlay['sources'].items():
        data=(roots[branch]/name).read_bytes()
        if port.blob(data)!=oid:
            raise ValueError(name)
        blobs[oid]=encode(data)
    if sorted(blobs)!=overlay['expected']:
        raise ValueError('incomplete overlay')
    cfg=(roots['latest']/'.cargo/config.toml').read_bytes()
    if port.blob(cfg)!='997a73ad9294548674ff7c9dd8f2b0fb8e38c00f':
        raise ValueError('wrong workspace config')
    bundle=dict(changes=overlay['changes'],before=overlay['before'],blobs=blobs,patch=patch,
                extra={'.cargo/config.toml':[0o600,encode(cfg)]})
    payload=encode(lzma.compress(json.dumps(bundle,sort_keys=True,separators=(',',':')).encode()))
    body=template.replace('@@TRIAL@@',overlay['candidate']).replace('@@PAYLOAD@@',payload)
    compile(body,'restore','exec')
    if sha256(body.encode()).hexdigest()!=overlay['candidate_sha256']:
        raise ValueError('installer differs')
    return body.encode()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for k in [*port.REVISIONS,'latest']:
        parser.add_argument(k,type=Path)
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    script=pack({k:getattr(args,k) for k in [*port.REVISIONS,'latest']})
    if args.output:
        with args.output.open('xb') as f:
            f.write(script)
    print('isolated script',len(script),sha256(script).hexdigest())
