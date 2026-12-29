"""Isolated offline import into the two original Rust PFT modules."""
import argparse
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

for var in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[var] = '1'
import numpy as np
from source import digest, read, require
import trial

FILES = {
    'pft_parameter_shards.rs': '49f0d5cf9919d5830a18774f840697eb1399f7200d4b655663f3fa9bd9ecf2d0',
    'pft_boundary_candidate.rs': 'fe4fc56c8ae49c030440fe2cd36b42ac1eda1bda9bedb1eb8e1d52bdf1530945',
    'digest.rs': '76de22474c4c4c9838bd185c23bad28e7889fa25f918deee6468e946a883abc1',
    'identity.rs': 'b3a20bdfa31e21380c29b3061a77c9aa552fa0d4ac8a1f7b5f51f2854d31cc9d',
    'bounded.rs': '5907602ef8128b3237991e737e2fc687eb5ac9c716505cc7d884eed9523ea2a9'}
TOML = """
[workspace]
[package]
name = "offline-field-check"
version = "0.0.0"
edition = "2024"
publish = false
[dependencies]
sha2 = "=0.10.9"
serde_json = "1"
"""
BASE = Path(__file__).resolve().parent


def sources(root):
    for name, pin in FILES.items():
        folder = 'hepta-learning-artifacts' if name.startswith('pft_') else 'hepta-types'
        src = root/name if (root/name).exists() else root/folder/'src'/name
        yield name, read(src, pin)


def assemble(root, files):
    target = root/'src'
    target.mkdir()
    for name, raw in files:
        (target/name).write_bytes(raw)
    for name in ('main.rs', 'sandbox.rs'):
        (target/name).write_bytes((BASE/name).read_bytes())
    (root/'Cargo.toml').write_text(TOML, encoding='utf8')


def command(root, *args):
    env = dict(os.environ, CARGO_NET_OFFLINE='true', CARGO_TARGET_DIR=str(root/'target'))
    res = subprocess.run(args, cwd=root, env=env, text=True, capture_output=True, timeout=450)
    if res.returncode:
        raise RuntimeError((res.stdout[-800:], res.stderr[-4000:]))
    return res.stdout


def display(record):
    print(json.dumps(record, sort_keys=True, allow_nan=False), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rust_sources', type=Path)
    parser.add_argument('--inputs', type=Path, default=BASE.parent.parent.parent/'research'/
                        'hcsn_field_binding_20261228'/'INPUT.json')
    parser.add_argument('--archive', type=Path)
    parser.add_argument('--python-only', action='store_true')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='field-check-') as td:
        root = Path(td).resolve()
        assemble(root, sources(args.rust_sources))
        runtime = dict(scope='offline', python=platform.python_version(), numpy=np.__version__,
                       abi=sys.byteorder, platform=platform.system(), pins=FILES,
                       adapter={k:digest((BASE/k).read_bytes()) for k in ['main.rs', 'sandbox.rs']})
        if not args.python_only:
            rustc = command(root, 'rustc', '--version').strip()
            command(root, 'cargo', 'build', '--offline', '--release', '-j', '2')
            runtime.update(rustc=rustc, lock=digest((root/'Cargo.lock').read_bytes()))
        display(runtime)
        facts = {}
        for row in trial.execute(root, args.inputs, args.archive, runtime):
            display(row)
            facts[row['size']] = row['manifests']
        if args.python_only:
            return
        binary = root/'target/release'/('offline-field-check.exe' if os.name == 'nt' else 'offline-field-check')
        rows = [json.loads(x) for x in command(root, str(binary), str(root)).splitlines()]
        observed = set()
        for row in rows:
            size, kind = row['size'], row['kind']
            require(row['manifest'] == facts[size][kind], 'Rust manifest')
            require(row['stream_rejections'] == (10 if kind == 'stem' else 9), 'Rust negatives')
            require(row['local_prepare_only'] == (kind == 'edit') and not row['published'], 'scope')
            require(row['candidate_rejections'] == (17 if kind == 'edit' else 0), 'Rust boundary')
            display(row)
            observed.add((size, kind))
        require(len(rows) == len(observed) == 9, 'coverage')


if __name__ == '__main__':
    main()

