"""Rebuild B from pinned public checkouts. The script is emitted only on request."""
from pathlib import Path
from hashlib import sha256
import argparse
import json
import base64
import lzma
import increment
import port
import assemble
HERE=Path(__file__).resolve().parent


def pack(roots):
    inputs=increment.load(roots)
    output=increment.patch(inputs)
    a=assemble.pack(roots).decode()
    bundle=json.loads(lzma.decompress(base64.b64decode(a.split('\nPAYLOAD = "',1)[1].split('"',1)[0])))
    index=json.loads((HERE/'B.json').read_bytes())
    for path,code in inputs['main'].items():
        if (roots['latest']/path).read_bytes()!=code.encode():
            raise ValueError(path)
    if {k:port.blob(v.encode()) for k,v in output.items()}!=index['git_blobs']:
        raise ValueError('wrong B source')
    enc=lambda b:base64.b64encode(b).decode()
    bundle['patch']={k[9:]:enc(src.encode()) for k,src in output.items()}
    compressed=enc(lzma.compress(json.dumps(bundle,sort_keys=True,separators=(',',':')).encode()))
    body=assemble.read(HERE.parent/'isolated.in',assemble.DRIVER).decode()
    body=port.once(body,'len(patch) == 17 and len(set(patch) - set(entries)) == 5',
                   'len(patch) == 19 and len(set(patch) - set(entries)) == 6')
    body=port.once(body,'@@TRIAL@@',index['candidate_tree'])
    body=port.once(body,'@@PAYLOAD@@',compressed)
    compile(body,'restore','exec')
    return body.encode()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for k in [*port.REVISIONS,'latest']:
        parser.add_argument(k,type=Path)
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    script=pack({k:getattr(args,k) for k in [*port.REVISIONS,'latest']})
    print(len(script),sha256(script).hexdigest())
    if args.output:
        with args.output.open('xb') as f:
            f.write(script)
