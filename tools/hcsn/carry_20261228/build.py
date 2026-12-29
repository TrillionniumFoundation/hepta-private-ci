"""Build a deterministic allowlisted portable bundle, with no training or evaluation data."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED,ZipFile,ZipInfo

ROOT=Path(__file__).resolve().parent
FILES={
  'packed/0.1B/manifest.json':'bb307e26b71aea479d9a191ad026d41e551d2d4a878eb94d1ebcfff2562636ae',
  'packed/0.1B/factors.npz':'cd2cd9f884d90288aab93f94578e745d0c9ba17916ec1e1a6dc4661633891ab8',
  'drive/0.1B/body.json':'e61422e3eba29f1780dbddf0890522f90811d876a803ded4efe75cf68edf7861',
  'drive/0.1B/factors.npy':'27eeaf476d360bcbb6432dd28b58e19a3875b183c5a457e2068f58f8e3d7a8b1',
  'pred/native.json':'8ac8cccb7a887bba321080165fdfd02577a3146add1bca9b994ebbe5849d367b',
  'categories.json':'53261da888122daf2d120d925458631d9619e15d82e56052e7a42e535ce32b63',
  'tools/hcsn/intent77_20261228/vocabulary.tsv':'3699ca30b7abc5e946ba5e916f0223b4f17688c4c6bb5d1767a1b8f88e066c17',
  'tools/hcsn/standalone_20261228/hcsn.py':'796132ef38a80d634d50743b3d11c065025ecd4fb1a9247b48b599885147098c',
  'tools/hcsn/stem_host_20261228/model.py':'3b5205989bd7760f4e9fa42318f84f93c6cd2ec62dd6b0fff14dc9a13d4cd443',
}
BUILD='3853076e46be39d809558b51a8c33abc28ef8adccfea8d7267f307480af3481f'
BUNDLE='hcsn_carry_0p1B'


def sha(raw):
    return sha256(raw).hexdigest()


def checked(path,expected):
    raw=path.read_bytes()
    if path.is_symlink() or sha(raw)!=expected:
        raise ValueError('changed asset '+path.name)
    return raw


def assets(args):
    data={}
    for name,pin in FILES.items():
        target=name.replace('tools/hcsn/intent77_20261228/','').replace('tools/hcsn/','_carry/')
        data[target]=checked(args.consolidated/name,pin)
    raw=checked(args.interior/'BUILD.json',BUILD)
    data['interior/BUILD.json']=raw
    patches=json.loads(raw)['manifest']['patches']
    for block in (5,11,17):
        for site in ('drive','time','gate','out'):
            name=f'blocks.{block}.{site}.weight'
            data[f'interior/{name}.f32']=checked(args.patch/(name+'.f32'),patches[name]['patch'])
    manifest={k:dict(bytes=len(v),sha256=sha(v)) for k,v in data.items()}
    content=json.dumps(manifest,sort_keys=True,indent=2).encode('ascii')+b'\n'
    return data,content


def build(args):
    data,manifest=assets(args)
    if manifest!=(args.report/'ASSETS.json').read_bytes():
        raise ValueError('unexpected allowlist')
    data['ASSETS.json']=manifest
    for k in ('carry.py','portable.py','check.py'):
        data[k]=(ROOT/k).read_bytes()
    for k in ('START_ZH.md','REFERENCE.json'):
        data[k]=(args.report/k).read_bytes()
    data['SHA256SUMS']=''.join(sha(data[k])+'  '+k+'\n' for k in sorted(data)).encode('ascii')
    with ZipFile(args.output,'x') as archive:
        for name in sorted(data):
            info=ZipInfo(BUNDLE+'/'+name,(2026,12,28,0,0,0))
            info.compress_type=ZIP_DEFLATED
            info.external_attr=0o100644<<16
            archive.writestr(info,data[name])
    return dict(items=len(data),payload_bytes=sum(map(len,data.values())),
                zip_bytes=args.output.stat().st_size,zip_sha256=sha(args.output.read_bytes()))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for key in ('consolidated','interior','patch','report','output'):
        p.add_argument(key,type=Path)
    print(json.dumps(build(p.parse_args()),indent=2))
