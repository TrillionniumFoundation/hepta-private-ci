"""Read-only fixed F32 cell. Evaluation operations match frozen Residual.evaluate."""
import hashlib
import json
from pathlib import Path
import time
import numpy as np


def sha(path):
    value = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            value.update(block)
    return value.hexdigest()


class FixedCell:
    def __init__(self, directory, provenance):
        directory = Path(directory)
        if sha(directory/'MANIFEST.json') != provenance['saved_f32_manifest_sha256']:
            raise ValueError('fixed actual saved manifest')
        manifest = json.loads((directory/'MANIFEST.json').read_text())
        if (manifest['binding'] != provenance['saved_binding'] or manifest['dtype'] != '<f4'
                or manifest['anchors'] != 40 or manifest['dimension'] != 128 or manifest['columns'] != 16):
            raise ValueError('fixed first F32 candidate contract')
        arrays = {}
        for item in manifest['files']:
            path = directory/item['file']
            if (Path(item['file']).name != item['file'] or item['file'] in arrays or path.is_symlink()
                    or path.stat().st_size != item['bytes'] or path.stat().st_size > 3*1024*1024
                    or sha(path) != item['sha256']):
                raise ValueError('bound saved file')
            array = np.load(path, allow_pickle=False)
            if list(array.shape) != item['shape'] or array.dtype.str != item['dtype'] or not np.isfinite(array).all():
                raise ValueError('saved shape/dtype/finite')
            arrays[item['file']] = array
        if manifest['blocks'] != [{'file':'coefficients_000000.npy','start':0,'end':16}]:
            raise ValueError('fixed coefficient block coverage')
        self.centers, self.columns = arrays['centers.npy'], arrays['columns.npy']
        self.variance, self.coefficients = float(arrays['variance.npy'][0]), arrays['coefficients_000000.npy']
        if (self.centers.shape != (40,128) or self.columns.shape != (16,)
                or self.coefficients.shape != (40,16) or self.variance <= 0
                or np.any(np.diff(self.columns) <= 0) or np.any(self.columns < 0) or np.any(self.columns >= 50304)):
            raise ValueError('fixed dimensions/column domain')
        for value in arrays.values():
            value.flags.writeable = False

    def evaluate(self, x):
        dt = np.float32
        x = np.asarray(x, dtype=dt)
        centers = np.asarray(self.centers, dtype=dt)
        if x.ndim != 2 or centers.ndim != 2 or x.shape[1] != centers.shape[1]:
            raise ValueError('Gaussian input dimensions')
        start = time.perf_counter()
        diff = x[:, None, :] - centers[None, :, :]
        squared = np.sum(diff*diff, axis=2, dtype=dt)
        kernel = np.exp(-squared/(dt(2)*dt(self.variance)))
        kernel_wall = time.perf_counter()-start
        start = time.perf_counter()
        result = kernel @ np.asarray(self.coefficients, dtype=dt)
        matmul_wall = time.perf_counter()-start
        if kernel.dtype != np.dtype(dt) or result.dtype != np.dtype(dt) or not np.isfinite(result).all():
            raise ValueError('finite declared-dtype Gaussian replay')
        return result, {'kernel_wall_seconds':kernel_wall,'residual_matmul_wall_seconds':matmul_wall}
