"""Compare the local C and NumPy kernels on deterministic presentations of valid edges."""
from pathlib import Path
import json
import os
import sys
import numpy as np

if __package__ in (None, ''):
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
if os.environ.get('LOOP_FIELD_BACKEND') != 'c':
    raise RuntimeError('explicit LOOP_FIELD_BACKEND=c required')
from loop_field import Network, Interval
from loop_field.network import pack


def run():
    rows = []
    for n in (0,1,3,5,7,9,13,17):
        hits = [Interval(i,j,10+(i*17+j*3)%7) for j in reversed(range(1,n+1))
                for i in range(j) if (j-i <= 2 or i == 0)]
        rows.append((n,hits))
    x = pack(rows)
    block = Network().block
    c_pulses,c_state,c_steps = block.run(*x,trace=True)
    try:
        os.environ['LOOP_FIELD_BACKEND'] = 'numpy'
        n_pulses,n_state,n_steps = block.run(*x,trace=True)
    finally:
        os.environ['LOOP_FIELD_BACKEND'] = 'c'
    if (not np.array_equal(c_state,n_state) or not np.array_equal(c_pulses,n_pulses)
            or len(c_steps)!=len(n_steps) or not all(np.array_equal(a,b)
                    for a,b in zip(c_steps,n_steps))):
        raise ValueError('backend drift')
    return dict(backend_pair=['local C','NumPy'],csr_digest=block.info()['csr_digest'],
        batch=len(rows),steps_including_padding=len(c_steps),pulses=c_pulses.size,
        compared_registers=sum(s.size for s in c_steps),exact=True)


if __name__ == '__main__':
    print(json.dumps(run(),indent=1,sort_keys=True))
