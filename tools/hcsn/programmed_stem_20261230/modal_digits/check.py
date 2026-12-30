"""Reproduce the published author-weight and optical seed controls locally."""
import argparse
import ast
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import numpy as np

D = Path(__file__).resolve().parent
AUTHORED = '1c68146b88b7c74aeeaadbd748d7790931ec7621445e87da296abd2026021557'
PEN = 'ea7433fb6da645255eabed3b2ef3540fdb44fcc0e01ddad47335bb6cbd8430d6'
OPTIC = '6ebb3d2fee246a4e99363262ddf8a00a3c41bee6014c373ed9d9216ba7f651b8'


def need(x):
    if not x:
        raise ValueError('reference data mismatch')


def check_paths(source):
    need(hashlib.sha256(source).hexdigest() == '733767c63eb9a0ac8db1eebf4396cae1e3a4d8772417b251e69cb39e58a7425d')
    table = {n.targets[0].id: ast.literal_eval(n.value)
             for n in ast.parse(source).body
             if isinstance(n, ast.Assign) and n.targets[0].id in ('STROKES', 'EXTRA')}
    rows = [list(row) + list(table['EXTRA'].get(i, ())) for i, row in enumerate(table['STROKES'])]
    line = next(x for x in (D/'digits.mjs').read_text().splitlines() if x.startswith('const paths='))
    need(json.loads(line.partition('=')[2]) == rows)


def payload(file):
    result = []
    digest = hashlib.sha256()
    with np.load(file, allow_pickle=False) as image:
        for name in ('w', 'b', 'labels'):
            x = image[name]
            result.append(x.tobytes())
            digest.update(str((x.shape, x.dtype.str)).encode('ascii') + result[-1])
        need(digest.hexdigest() == str(image['digest']) == AUTHORED)
    return b''.join(result)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('development', type=Path)
    parser.add_argument('--pen-source', type=Path, default=D.parent/'pen_cell.py')
    parser.add_argument('--weights', type=Path, default=D.parent/'weights'/'paired_literal.npz')
    parser.add_argument('--optic', type=Path)
    args = parser.parse_args()
    if args.optic is None:
        import sklearn
        args.optic = Path(sklearn.__file__).parent/'datasets'/'data'/'digits.csv.gz'
    check_paths(args.pen_source.read_bytes())
    pen = args.development.read_bytes()
    optic = args.optic.read_bytes()
    if optic.startswith(b'\x1f\x8b'):
        optic = gzip.decompress(optic)
    need(hashlib.sha256(pen).hexdigest() == PEN and hashlib.sha256(optic).hexdigest() == OPTIC)
    subprocess.run(['node', str(D/'verify.mjs'), '--replay'], check=True,
                   input=payload(args.weights) + pen + optic)


if __name__ == '__main__':
    main()
