"""Copy only the verified 242-file fixture to a fresh 244-file matrix workspace."""
from hashlib import sha256
from pathlib import Path
import json
import os
import sys

OLD_TREE = '6964a695945ce501c118559f83fea4989a7571f3947f5f86f6f7dd16c48ff621'
NEW_TREE = '2005145d6af0ee52650793e28b7deb3edd0ba009d34bbf798463275c876c358e'
EVENT = 'hepta-neuron/src/cell_hcsn_event_journal_tests.rs'
OLD_EVENT = '046c4d68d1533a3579602d5390cf145d09fde5cc2f62255a55fd2125abd2fdc7'
ADDED = ['hepta-neuron/src/cell_hcsn_update_matrix_tests.rs', 'hepta-neuron/src/hcsn_matrix_editor.py']


def check(ok, label):
    if not ok:
        raise ValueError(label)


def digest(data):
    return sha256(data).hexdigest()


def read(path):
    check(path.is_file() and path.resolve() == path and path.stat().st_size < 16 * 1024 * 1024, path.name)
    return path.read_bytes()


def inventory(parts):
    tree = {k: digest(v) for k, v in parts.items()}
    return digest((json.dumps(tree, indent=2, sort_keys=True) + '\n').encode())


def merge(base, tools, catalogue):
    check(digest(catalogue) == NEW_TREE, 'manifest identity')
    expected = json.loads(catalogue)
    original = {k: read(base / k) for k in expected if k not in ADDED}
    check(digest(original[EVENT]) == OLD_EVENT and len(original) == 242 and inventory(original) == OLD_TREE, 'base')
    patched = original.copy()
    patched[EVENT] += read(tools / 'REGISTER.rs')
    for k in ADDED:
        patched[k] = read(tools / Path(k).name)
    check(len(patched) == 244 and inventory(patched) == NEW_TREE, 'patched')
    return patched


if __name__ == '__main__':
    base, out, manifest = (Path(p).absolute() for p in sys.argv[1:])
    check(out.resolve() == out and not out.is_relative_to(base.resolve()), 'independent destination')
    patched = merge(base, Path(__file__).resolve().parent, read(manifest))
    os.umask(0o077)
    out.mkdir(mode=0o700)
    for name, data in patched.items():
        p = out / name
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open('xb') as f:
            f.write(data)
    check(inventory({k: read(out / k) for k in patched}) == NEW_TREE, 'written tree')
    print(NEW_TREE)
