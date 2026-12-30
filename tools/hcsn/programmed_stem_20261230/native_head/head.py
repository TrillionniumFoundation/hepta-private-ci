"""Linux x86-64 batch readout. Only the frozen HIA library is used for products."""
import ctypes
from dataclasses import dataclass
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from hia_feedback.native import _load

HERE = Path(__file__).resolve().parent
Q = 1 << 24
WIDTH, HEADS = 192, 810
COUNTERS = ('bias_calls','low_calls','cross_calls','high_calls','carries',
            'negative_bank_terms','prototype_tie_rows','class_tie_rows')
MAC = ctypes.CFUNCTYPE(ctypes.c_uint64,*([ctypes.c_uint64]*3))


def data(values, shape, bound, unsigned=False):
    a = np.asarray(values)
    if a.shape != shape or a.dtype.kind not in 'iu':
        raise ValueError('wrong shape or non-integer data')
    if int(a.min()) < (0 if unsigned else -bound) or int(a.max()) > bound:
        raise ValueError('outside fixed point profile')
    return np.array(a, dtype=np.uint8 if unsigned else np.int64, order='C', copy=True)


def _batch():
    with TemporaryDirectory(prefix='paired-hia-') as folder:
        library = Path(folder)/'batch.so'
        subprocess.run(['cc','-std=c11','-O3','-Wall','-Wextra','-Werror','-fPIC','-shared',
                        '-Wl,-z,now,-z,relro',str(HERE/'batch.c'),'-o',str(library)],
                       cwd=folder,check=True)
        fn = ctypes.CDLL(str(library)).paired_batch
        fn.restype = ctypes.c_int
        def ptr(kind, rank):
            return np.ctypeslib.ndpointer(dtype=kind,ndim=rank,flags=('C_CONTIGUOUS','ALIGNED'))
        i64, u8 = np.int64, np.uint8
        fn.argtypes = [MAC,ctypes.c_size_t,ptr(i64,2),ptr(i64,2),ptr(i64,1),ptr(u8,1),
                       ptr(i64,2),ptr(i64,2),ptr(np.uint16,1),ptr(u8,1),ptr(np.uint64,1)]
        return fn


@dataclass(frozen=True)
class Readout:
    scores: np.ndarray
    class_scores: np.ndarray
    prototypes: np.ndarray
    predictions: np.ndarray
    counters: dict


class NativeHead:
    """All inputs are already quantized. Output rows are signed Q48 integers."""
    @classmethod
    def from_checkpoint(cls, path):
        from check_paired import PenHead, HEAD, nearest
        model = PenHead.load(path)
        if model.arm != 'paired' or model.digest() != HEAD:
            raise ValueError('unexpected paired checkpoint')
        return cls(nearest(model.w), nearest(model.b), model.labels)

    def predict_xy(self, xy):
        """Normalized pen traces -> HIA high-limb encoder -> native signed head."""
        from check_paired import nearest, paired_hia
        a = np.asarray(xy)
        if (a.ndim != 3 or not 1 <= len(a) <= 4096 or a.shape[1:] != (8,2)
                or a.dtype.kind not in 'fiu' or not np.isfinite(a).all()
                or a.min() < -1 or a.max() > 1):
            raise ValueError('expected finite normalized 8-point pen traces')
        raw = nearest(a.astype(np.float64))
        encoded = []
        calls = 0
        for start in range(0,len(a),112):
            h, n = paired_hia(raw[start:start+112]/Q)
            encoded.append(nearest(h))
            calls += n
        features = np.vstack(encoded)
        return self(features), features, calls

    def __init__(self, weights, biases, labels):
        self._weights = data(weights,(HEADS,WIDTH),4*Q)
        self._biases = data(biases,(HEADS,),64*Q)
        self._labels = data(labels,(HEADS,),9,True)
        if set(self._labels) != set(range(10)):
            raise ValueError('all ten classes required')
        for source in (self._weights,self._biases,self._labels):
            source.flags.writeable = False
        self._library_fn = _load('mass_q24', 3)
        self._mass = ctypes.cast(self._library_fn,MAC)
        self._infer = _batch()

    def __call__(self, features):
        h = np.asarray(features)
        if h.ndim != 2 or not 1 <= len(h) <= 4096:
            raise ValueError('invalid batch')
        if (self._weights.shape != (HEADS,WIDTH) or self._biases.shape != (HEADS,)
                or self._labels.shape != (HEADS,)):
            raise ValueError('changed readout layout')
        n = len(h)
        x = data(h,(n,WIDTH),8*Q)
        scores = np.empty((n,HEADS),np.int64)
        classes = np.empty((n,10),np.int64)
        prototypes = np.empty(n,np.uint16)
        predictions = np.empty(n,np.uint8)
        counters = np.empty(len(COUNTERS),np.uint64)
        rc = self._infer(self._mass,n,x,self._weights,self._biases,self._labels,
                         scores,classes,prototypes,predictions,counters)
        if rc != 0:
            raise ValueError(f'fixed profile rejected by native batch ({rc})')
        return Readout(scores,classes,prototypes,predictions,dict(zip(COUNTERS,map(int,counters))))
