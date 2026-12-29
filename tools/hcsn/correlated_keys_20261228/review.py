"""Independent check of all stored decisions and their error counts against targets."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np


def review(folder,size):
    file = folder/(size+'.npz')
    meta = json.loads((folder/(size+'.json')).read_bytes())
    with np.load(file,allow_pickle=False) as z:
        levels = np.array([-.4,-.2,0,.1,.2,.3,.4],np.float32)
        def labels(k):
            q = z[k]
            indices = np.argmin(abs(q[...,None]-levels),axis=-1)
            if not np.array_equal(levels[indices],q):
                raise ValueError('unknown level')
            return indices
        orig,rev = labels('source'),labels('revised')
        touched = (orig!=rev).any(1)
        if int(touched.sum())!=64 or int(np.sum(~touched))!=669:
            raise ValueError('schedule coverage')
        x,d = z['x'].astype(float),z['dual_directions'].astype(float)
        off = x@d.T-np.eye(len(x))
        if np.max(abs(off))>=1e-6:
            raise ValueError('wrong dual')
        if sha256(z['first'].tobytes()).hexdigest()!=meta['first_sha256']:
            raise ValueError('initial identity')
        np.testing.assert_array_equal(z['initial'],orig)
        stats = {}
        for name in ('coupled','old_value','dual'):
            a = z[name]
            if a.shape!=(16,len(x),4):
                raise ValueError('missing readout')
            errors = []
            for i,(state,row) in enumerate(zip(a,meta['arms'][name],strict=True)):
                wrong = (state!=(orig if i%2 else rev)).any(axis=1)
                hot,cold = int(np.sum(wrong & touched)),int(np.sum(wrong & ~touched))
                if (hot,cold)!=(row['hot_wrong'],row['cold_wrong']):
                    raise ValueError('bad error count')
                errors.append((hot,cold))
            matrix = z[name+'_final'].astype(float)
            residual = float(abs(x@matrix.T-z['source']).max())
            if abs(residual-meta['arms'][name][-1]['max_target_error'])>=1.e-5:
                raise ValueError('final response mismatch')
            stats[name] = dict(overwrite_error_counts=errors[::2],restoration_error_counts=errors[1::2],
                               peak_hot=max(h for h,c in errors),peak_cold=max(c for h,c in errors),
                               mean_proposal_energy=float(np.mean([d['proposal_energy'] for d in meta['arms'][name]])),
                               final_error_f32_keys=residual)
    return dict(size=size,decision_file_sha256=sha256(file.read_bytes()).hexdigest(),
                dual_error_f32=float(abs(off).max()),arms=stats)


if __name__=='__main__':
    print(json.dumps([review(Path(sys.argv[1]),s) for s in sys.argv[2:]],indent=2,allow_nan=False))
