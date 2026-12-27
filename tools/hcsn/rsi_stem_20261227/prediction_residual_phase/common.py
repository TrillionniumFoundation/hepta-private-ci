"""Pinned I/O and streamable, centered FP64 statistics for residual readouts."""
import hashlib
import json
import os
from pathlib import Path
import numpy as np

SCHEMA = 'hepta.hcsn.stem.prediction-residual.v1'
SOURCE_NAMES = ('common.py', 'collect.py', 'fit.py', 'runtime.py')
ALPHAS = (1e-6, 1e-4, 1e-2, 1., 100., 10000.)


def sha_file(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def json_digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def source_hashes():
    return {name: sha_file(Path(__file__).parent / name) for name in SOURCE_NAMES}


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError(str(path))
    temp = path.with_name(path.name + '.tmp.' + str(os.getpid()))
    with open(temp, 'w') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temp, path)


def tensor_hash(value):
    import torch
    value = value.detach().cpu().contiguous()
    prefix = json.dumps(dict(shape=list(value.shape), dtype=str(value.dtype)), sort_keys=True).encode()
    return hashlib.sha256(prefix + value.reshape(-1).view(torch.uint8).numpy().tobytes()).hexdigest()


def pinned_checkpoint(path, expected, archive=None):
    """Hash, optionally archive, and load through the same open file descriptor."""
    import torch
    destination = Path(archive) if archive is not None else None
    with open(path, 'rb') as stream:
        digest = hashlib.sha256()
        target = None
        if destination is not None and not destination.exists():
            destination.parent.mkdir(parents=True, exist_ok=True)
            target = open(destination.with_suffix('.tmp'), 'xb')
        try:
            for block in iter(lambda: stream.read(8 * 1024 * 1024), b''):
                digest.update(block)
                if target is not None:
                    target.write(block)
            size = stream.tell()
            if digest.hexdigest() != expected:
                raise ValueError('checkpoint SHA mismatch')
            if target is not None:
                target.flush()
                os.fsync(target.fileno())
                target.close()
                target = None
                os.replace(destination.with_suffix('.tmp'), destination)
            elif destination is not None and sha_file(destination) != expected:
                raise ValueError('existing immutable archive mismatch')
            stream.seek(0)
            checkpoint = torch.load(stream, map_location='cpu', weights_only=True)
        finally:
            if target is not None:
                target.close()
    return checkpoint, dict(path=str((destination or Path(path)).resolve()), sha256=expected, bytes=size)


def validate_plan(root):
    root = Path(root)
    plan = json.loads((root / 'plan.json').read_text())
    if plan['schema'] != SCHEMA or plan['external_test_included']:
        raise ValueError('wrong phase schema or forbidden test inclusion')
    if plan['phase_sources'] != source_hashes():
        raise ValueError('phase source changed after plan freeze')
    return plan


def decode_features(chunk):
    if 'hidden_bfloat16_bits' in chunk:
        return (chunk['hidden_bfloat16_bits'].astype(np.uint32) << 16).view(np.float32)
    return chunk['hidden_float32'].astype(np.float32, copy=False)


class Moments:
    """Centered merge statistics; no N-by-N dual matrix or unstable raw subtraction."""
    def __init__(self, width, outputs=4):
        self.n = 0
        self.mx = np.zeros(width, np.float64)
        self.my = np.zeros(outputs, np.float64)
        self.xx = np.zeros((width, width), np.float64)
        self.xy = np.zeros((width, outputs), np.float64)
        self.yy = np.zeros(outputs, np.float64)

    def update(self, x, y):
        x, y = np.asarray(x, np.float64), np.asarray(y, np.float64)
        if len(x) == 0:
            return
        if x.ndim != 2 or y.shape != (len(x), len(self.my)) or x.shape[1] != len(self.mx):
            raise ValueError('invalid moments dimensions')
        if not np.isfinite(x).all() or not np.isfinite(y).all():
            raise ValueError('nonfinite active fit data')
        m, mx, my = len(x), x.mean(0), y.mean(0)
        xc, yc = x - mx, y - my
        total = self.n + m
        dx, dy = mx - self.mx, my - self.my
        mix = self.n * m / total
        self.xx += xc.T @ xc + mix * np.outer(dx, dx)
        self.xy += xc.T @ yc + mix * np.outer(dx, dy)
        self.yy += np.square(yc).sum(0) + mix * np.square(dy)
        self.mx += dx * (m / total)
        self.my += dy * (m / total)
        self.n = total

    def merge(self, other):
        if other.n == 0:
            return
        total = self.n + other.n
        dx, dy = other.mx-self.mx, other.my-self.my
        mix = self.n*other.n/total
        self.xx += other.xx + mix*np.outer(dx,dx)
        self.xy += other.xy + mix*np.outer(dx,dy)
        self.yy += other.yy + mix*dy**2
        self.mx += dx*(other.n/total)
        self.my += dy*(other.n/total)
        self.n = total

    def heads(self, alphas=ALPHAS):
        if self.n < 2:
            raise ValueError('insufficient fitting transitions')
        width, outputs = self.xy.shape
        result = {'zero': (np.zeros((width, outputs)), np.zeros(outputs)),
                  'mean': (np.zeros((width, outputs)), self.my.copy())}
        scale = np.maximum(np.sqrt(np.maximum(np.diag(self.xx), 0) / self.n), 1e-6)
        gram = self.xx / np.outer(scale, scale) / self.n
        eigenvalues, vectors = np.linalg.eigh((gram + gram.T) * .5)
        if eigenvalues.min() < -1e-10 * max(float(eigenvalues.max()), 1.):
            raise ValueError('covariance is materially indefinite')
        eigenvalues = np.maximum(eigenvalues, 0)
        projected = vectors.T @ (self.xy / scale[:, None] / self.n)
        for alpha in alphas:
            if not np.isfinite(alpha) or alpha <= 0:
                raise ValueError('ridge penalty must be positive and finite')
            w = (vectors @ (projected / (eigenvalues[:, None] + alpha))) / scale[:, None]
            result['ridge:' + format(alpha, '.12g')] = (w, self.my - self.mx @ w)
        return {key: (w.astype(np.float32), b.astype(np.float32)) for key, (w, b) in result.items()}

    def score(self, head):
        w, b = (np.asarray(v, np.float64) for v in head)
        mean_error = self.mx @ w + b - self.my
        sse = np.sum(w * (self.xx @ w), axis=0) - 2 * np.sum(w * self.xy, axis=0) + self.yy + self.n * mean_error ** 2
        if np.min(sse) < -1e-8 * max(float(self.yy.max()), 1.):
            raise ValueError('invalid squared-error moment calculation')
        return np.maximum(sse, 0)
