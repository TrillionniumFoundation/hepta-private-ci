"""Apply the isolated U31C overlay to a previously reproduced U31B fixture."""
from hashlib import sha256
from pathlib import Path
import json
import os
import sys

OLD_TREE = '2005145d6af0ee52650793e28b7deb3edd0ba009d34bbf798463275c876c358e'
PREFIX = 'hepta-neuron/src/'
ADDITIONS = ['hcsn_bound_editor.py','hcsn_role_editor.rs','cell_hcsn_bound_tests.rs']
APPEND = {'lib.rs':'REGISTER_LIB.rs','cell_hcsn_update_matrix_tests.rs':'REGISTER_TEST.rs'}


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
    check(len(original)==244 and digest(inventory(original))==OLD_TREE,'unaltered U31B root')
    for file, snippet in APPEND.items():
        original[PREFIX+file] += read(tools/snippet)
    for name in ADDITIONS:
        original[PREFIX+name] = read(tools/name)
    check(len(original)==247 and inventory(original)==catalogue,'tested U31C tree')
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
