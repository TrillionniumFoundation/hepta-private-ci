"""Apply the isolated U31D speech overlay to an existing U31C fixture."""
from hashlib import sha256
from pathlib import Path
import json
import os
import sys

OLD_TREE = '67a3ee551480ac51995b088c90c82da003f11fd1f1d91c88b105447c38e6d41a'
PREFIX = 'hepta-neuron/src/'
ADDITIONS = ['hcsn_spoken_editor.py','hcsn_spoken.rs','cell_spoken_update_tests.rs']
APPEND = {'cell_hcsn_event_journal_tests.rs':'REGISTER_SPOKEN.rs'}


def check(ok, label):
    if not ok:
        raise ValueError(label)


def digest(data):
    return sha256(data).hexdigest()


def read(path):
    check(path.resolve() == path and path.is_file() and path.stat().st_size < 16*1024*1024, path.name)
    return path.read_bytes()


def inventory(sources):
    tree = {k:digest(v) for k,v in sources.items()}
    return (json.dumps(tree,indent=2,sort_keys=True)+'\n').encode()


def merge(base, tools, catalogue):
    expected = json.loads(catalogue)
    for name in expected:
        check(not Path(name).is_absolute() and '..' not in Path(name).parts, 'relative source path')
    add = {PREFIX+k for k in ADDITIONS}
    original = {k:read(base/k) for k in expected if k not in add}
    check(len(original)==247 and digest(inventory(original))==OLD_TREE,'unaltered U31C root')
    for file, snippet in APPEND.items():
        original[PREFIX+file] += read(tools/snippet)
    for name in ADDITIONS+['hcsn_role_editor.rs']:
        original[PREFIX+name] = read(tools/name)
    check(len(original)==250 and inventory(original)==catalogue,'tested U31D tree')
    return original


if __name__ == '__main__':
    base, out, manifest = (Path(p).absolute() for p in sys.argv[1:])
    check(out.resolve()==out and not out.is_relative_to(base.resolve()),'separate workspace')
    catalogue = read(manifest)
    source = merge(base,Path(__file__).resolve().parent,catalogue)
    os.umask(0o077)
    out.mkdir(mode=0o700)
    for k,b in source.items():
        dst = out/k
        dst.parent.mkdir(parents=True,exist_ok=True)
        with dst.open('xb') as f:
            f.write(b)
    check(inventory({k:read(out/k) for k in source}) == catalogue,'written files')
    print(digest(catalogue))
