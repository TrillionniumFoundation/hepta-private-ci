"""Bundle pinned unmodified Rust PFT sources and the generation-2 test host for offline use."""
import argparse
import base64
from pathlib import Path
import zlib
from field import NATIVE, canon, digest, read
from offline import PHYSICAL

ROOT = Path(__file__).resolve().parent
PINS = {
    'pft_parameter_shards.rs': '49f0d5cf9919d5830a18774f840697eb1399f7200d4b655663f3fa9bd9ecf2d0',
    'pft_boundary_candidate.rs': 'fe4fc56c8ae49c030440fe2cd36b42ac1eda1bda9bedb1eb8e1d52bdf1530945',
    'digest.rs': '76de22474c4c4c9838bd185c23bad28e7889fa25f918deee6468e946a883abc1',
    'identity.rs': 'b3a20bdfa31e21380c29b3061a77c9aa552fa0d4ac8a1f7b5f51f2854d31cc9d',
    'bounded.rs': '5907602ef8128b3237991e737e2fc687eb5ac9c716505cc7d884eed9523ea2a9'}
BOOT = '''# Offline local PFT candidate checks.
import base64,json,pathlib,subprocess,sys,tempfile,zlib
files=json.loads(zlib.decompress(base64.b64decode({data!r})))
with tempfile.TemporaryDirectory(prefix="owner-pft-") as td:
    root=pathlib.Path(td).resolve()
    (root/'src').mkdir()
    for name,data in files.items():
        if pathlib.Path(name).name!=name:
            raise ValueError(name)
        ((root/'src' if name.endswith('.rs') else root)/name).write_bytes(data.encode())
    subprocess.run([sys.executable,'-B',str(root/'offline.py'),*sys.argv[1:]],check=True)
'''


def sources(rust, repo):
    base = repo/'tools/hcsn/field_binding_20261228'
    files = {}
    for name, pin in PINS.items():
        crate = 'hepta-learning-artifacts' if name.startswith('pft_') else 'hepta-types'
        full = rust/name if (rust/name).exists() else rust/crate/'src'/name
        files[name] = read(full, pin)
    main = read(base/'main.rs','cca2f4366ee72d9ea595883d39124c097021d8c9a5857dcf1f80e072082938fb')
    adapter = main.split(b'fn main() {')[0].replace(b'Generation::new(1)', b'Generation::new(2)')
    files['main.rs'] = adapter+(ROOT/'pred.rs').read_bytes()
    files['sandbox.rs'] = read(base/'sandbox.rs','e267708a250582eb6298c3b75a7bbad86aa1d5a01196d66caa4a5d493de06229')
    for name in ('offline.py', 'field.py'):
        files[name] = (ROOT/name).read_bytes()
    files['native.json'] = read(repo/'research/hcsn_owner_tick_20261228/native.json', NATIVE)
    files['PHYSICAL.json'] = read(ROOT.parents[2]/'research/hcsn_owner_pft_20261228/PHYSICAL.json', PHYSICAL)
    return files


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('rust', 'repo', 'out'):
        p.add_argument(key, type=Path)
    a = p.parse_args()
    items = {n:b.decode() for n,b in sources(a.rust, a.repo).items()}
    compressed = base64.b64encode(zlib.compress(canon(items), 9)).decode()
    raw = BOOT.format(data=compressed).encode()
    with a.out.open('xb') as f:
        f.write(raw)
    print(len(raw), digest(raw))
