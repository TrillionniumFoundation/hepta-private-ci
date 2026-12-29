"""Build deterministic offline package. Only the listed 0.1B assets and static code."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED,ZipFile,ZipInfo

HERE=Path(__file__).resolve().parent
NAME='hcsn_mq_0p1B'
ASSETS={
 'packed/0.1B/manifest.json':'bb307e26b71aea479d9a191ad026d41e551d2d4a878eb94d1ebcfff2562636ae',
 'packed/0.1B/factors.npz':'cd2cd9f884d90288aab93f94578e745d0c9ba17916ec1e1a6dc4661633891ab8',
 'drive/0.1B/body.json':'e61422e3eba29f1780dbddf0890522f90811d876a803ded4efe75cf68edf7861',
 'drive/0.1B/factors.npy':'27eeaf476d360bcbb6432dd28b58e19a3875b183c5a457e2068f58f8e3d7a8b1',
 'pred/native.json':'8ac8cccb7a887bba321080165fdfd02577a3146add1bca9b994ebbe5849d367b',
}
MODULES={
 'standalone_20261228/hcsn.py':'796132ef38a80d634d50743b3d11c065025ecd4fb1a9247b48b599885147098c',
 'stem_host_20261228/model.py':'3b5205989bd7760f4e9fa42318f84f93c6cd2ec62dd6b0fff14dc9a13d4cd443',
 'multihop_20261229/facts.py':'d31c4f2505729c916c8e537e6b2cc9705ba3cd14311f527ee37056ba79908676',
 'multihop_20261229/physical.py':'d212e9286eaa7d15c746fa7ef06f0f1417798c63eb00e174b8c14b7e8183317b',
 'multihop_20261229/object.hepta':'193074b0487201a6ac03e68fa6bc5c6aab8e6fc7b73fca60bc4df3c157d1bdf6',
 'mqtext_20261228/frontend.py':'d753f4e03141b1c7403516061ae059abf90c83a80111283b9fa3807d8d20b007',
 'mqtext_20261228/dataset.py':'1641811c3a95f0eb98817c0a3e0b2122e455c5d7e38c79cbeb26ea56bb731289',
}


def sha(raw):
    return sha256(raw).hexdigest()


def read(path,digest=None):
    raw=path.read_bytes()
    if path.is_symlink() or (digest is not None and sha(raw)!=digest):
        raise ValueError('wrong file '+str(path))
    return raw


def build(a):
    files={key:read(a.kit/key,digest) for key,digest in ASSETS.items()}
    for suffix,digest in MODULES.items():
        name='tools/hcsn/'+suffix
        files[name]=read(a.repo/name,digest)
    for name in ('engine.py','session.py','source.py'):
        files['tools/hcsn/mqtool_20261229/'+name]=read(HERE/name)
    for name in ('mq.py','check.py','verify_import.py'):
        files[name]=read(HERE/name)
    for name in ('demo.json','labels.json','batch.json','START_ZH.md','REFERENCE.json'):
        files[name]=read(a.report/name)
    files['SHA256SUMS']=''.join(sha(files[k])+'  '+k+'\n' for k in sorted(files)).encode()
    with ZipFile(a.destination,'x') as z:
        for key in sorted(files):
            info=ZipInfo(NAME+'/'+key,(2026,12,29,0,0,0))
            info.compress_type=ZIP_DEFLATED
            info.external_attr=0o100644<<16
            z.writestr(info,files[key])
    return dict(files=len(files),unpacked_bytes=sum(map(len,files.values())),
                zip_bytes=a.destination.stat().st_size,sha256=sha(a.destination.read_bytes()))


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('kit','repo','report','destination'):
        cli.add_argument(name,type=Path)
    print(json.dumps(build(cli.parse_args()),sort_keys=True,indent=2))
