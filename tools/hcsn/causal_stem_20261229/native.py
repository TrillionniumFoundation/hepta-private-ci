"""Compile the exact HIA v9 file at 1545bbdd, then verify every returned lane."""
import ctypes as ct
import hashlib
from pathlib import Path
import numpy as np
from stem import Q, check, step


class Native:
    def __init__(self, directory):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        src = Path(__file__).with_name('q24_renewal.hepta').read_bytes()
        path = Path(directory) / 'renewal.so'
        result = build_core(assemble_program(src), path, backend="native", kind="shared",
                            foreign_buffer_exports=(("q24_renewal", 1 << 20),))
        check(result['ok'] and result['artifact_sha256'] == hashlib.sha256(path.read_bytes()).hexdigest(),
              "bad native build")
        self.report = {key: result[key] for key in ('core_sha256', 'artifact_sha256',
                       'artifact_bytes', 'object_sha256', 'implementation_sha256')}
        self.report.update(source_sha256=hashlib.sha256(src).hexdigest(), calls=0, pairs=0)
        self.lib = ct.CDLL(str(path.resolve()))
        self.call = self.lib.q24_renewal
        self.call.argtypes = ct.c_void_p, ct.c_uint64, ct.c_void_p, ct.c_uint64
        self.call.restype = ct.c_uint64

    def __call__(self, q, b, a, layer, tick):
        data = np.stack((b,a,*q), axis=-1).astype('<u8').reshape(-1,7)
        check(data.flags.c_contiguous and data.max() <= Q and
              (data[:,2]+data[:,3]).max() <= Q*122//125 and
              data[:,5].max() <= Q*122//125 and
              data[:,2:5].sum(1).max() <= Q and data[:,5:].sum(1).max() <= Q,
              'native domain')
        out = np.empty((len(data), 2), '<u8')
        for i in range(0, len(data), 16384):
            x, y = data[i:i+16384], out[i:i+16384]
            status = self.call(x.ctypes.data, x.nbytes, y.ctypes.data, y.nbytes)
            check(status == 0, 'native status')
            self.report['calls'] += 1
            self.report['pairs'] += len(x)
        actual = out.astype(np.int64).T.reshape(2,*b.shape)
        check(np.array_equal(actual, step(q, b, a)), f'HIA mismatch at {layer}/{tick}')
        return tuple(actual)
