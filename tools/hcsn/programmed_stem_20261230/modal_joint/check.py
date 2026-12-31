"""Read two verified NPZ members in memory. No extraction or downloads."""
import argparse
import gzip
import hashlib
import io
from pathlib import Path
import subprocess
import tarfile

import numpy as np

D = Path(__file__).resolve().parent
ARCHIVE = '1ab993099dd0be33c78316837a4edd29f5377957fa7f7ae4f188a9eae40f4fd6'
TRAIN = 'f2fa113df27bcb7b79f8131e0477b7560b5d44c6788aeccd9bbe92bcb9e47160'
SPLIT = 'ebfc06efe1a440a93699e851fe9a31801e87290337905a02ad7781ef06732e20'
OPTIC = '6ebb3d2fee246a4e99363262ddf8a00a3c41bee6014c373ed9d9216ba7f651b8'


def require(ok):
    if not ok:
        raise ValueError('reference mismatch')


def verified(blob, sha):
    require(hashlib.sha256(blob).hexdigest() == sha)
    return io.BytesIO(blob)


def read_pen(blob):
    with tarfile.open(fileobj=verified(blob, ARCHIVE), mode='r:gz') as archive:
        def member(path, digest):
            info = archive.getmember(path)
            require(info.isfile())
            return np.load(verified(archive.extractfile(info).read(), digest), allow_pickle=False)
        with member('training/data/pendigits_train_only.npz', TRAIN) as a:
            rows = a['train']
        with member('training/results/split.npz', SPLIT) as a:
            dev, fit = a['validation'], a['fit']
    require(rows.shape == (7494, 17) and rows.dtype == np.uint8)
    require(np.max(rows[:, :16]) <= 100 and np.max(rows[:, 16]) <= 9)
    require(dev.shape == (1495,) and fit.shape == (5999,))
    require(dev.dtype == fit.dtype == np.int64)
    require(np.array_equal(np.sort(np.r_[dev, fit]), np.arange(7494)))
    return rows[dev].tobytes() + rows[fit].tobytes()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('archive', type=Path)
    parser.add_argument('--optic', type=Path)
    args = parser.parse_args()
    if args.optic is None:
        import sklearn
        args.optic = Path(sklearn.__file__).parent/'datasets'/'data'/'digits.csv.gz'
    optic = args.optic.read_bytes()
    if optic.startswith(b'\x1f\x8b'):
        optic = gzip.decompress(optic)
    csv = np.loadtxt(verified(optic, OPTIC), dtype=np.uint8, delimiter=',')
    require(csv.shape == (1797, 65) and np.max(csv[:, :64]) <= 16 and np.max(csv[:, 64]) <= 9)
    subprocess.run(['node', str(D/'verify.mjs'), '--replay'], check=True,
                   input=read_pen(args.archive.read_bytes()) + csv.tobytes())
