"""Bind the existing action system, without fitting or accessing an LP head."""
import hashlib
import json
from fractions import Fraction as F
from pathlib import Path
import struct
import time

import numpy as np

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT.parent / 'fit53_b49_safety_20261204'

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def qr(x):
    return f'{x.numerator}/{x.denominator}'

def main():
    start = time.perf_counter()
    assert not (ROOT / 'TRAINING_INPUT.npz').exists()
    source_bytes = (SOURCE / 'LINEAR_SYSTEM.json').read_bytes()
    matrix_bytes = (SOURCE / 'LP_FLOAT_MATRICES.npz').read_bytes()
    system = json.loads(source_bytes)
    matrix = np.load(SOURCE / 'LP_FLOAT_MATRICES.npz', allow_pickle=False)
    assert system['equality_count'] == 0 and not system['geometric_rejections']
    assert len(system['domains']) == 792 and len(system['inequality_rows']) == 1117
    original = np.array(struct.unpack('<49d', bytes.fromhex(system['original_head_f64_le_hex'])))
    A = matrix['A_ub'][:1018,:49].copy()
    b = matrix['b_ub'][:1018].copy()
    assert np.count_nonzero(matrix['A_ub'][:1018,49:]) == 0
    final_rhs = []
    for i, entry in enumerate(system['inequality_rows'][:1018]):
        assert entry['kind'] in ('action_lower','action_upper')
        domain = system['domains'][entry['domain_index']]
        hidden = struct.unpack('<49d', bytes.fromhex(domain['hidden_f64_le_hex']))
        old = sum((F(h)*F(float(w)) for h,w in zip(hidden,original)),F(0))
        if entry['kind'] == 'action_lower':
            expected_A = [-h for h in hidden]
            rhs = old - F(domain['lower'])
            solver_rhs = old - F(domain['solver_lower'])
        else:
            expected_A = list(hidden)
            rhs = F(domain['upper']) - old
            solver_rhs = F(domain['solver_upper']) - old
        assert struct.pack('<49d',*A[i]) == struct.pack('<49d',*expected_A)
        assert F(entry['exact_rhs']) == solver_rhs
        assert F(float(b[i])) <= solver_rhs <= rhs
        final_rhs.append(qr(rhs))
    assert all(not e['kind'].startswith('action_') for e in system['inequality_rows'][1018:])
    assert len(final_rhs) == 1018
    np.savez_compressed(ROOT/'TRAINING_INPUT.npz', A=A, b=b,
                        original_head=original, final_rhs=np.array(final_rhs))
    raw = (ROOT/'TRAINING_INPUT.npz').read_bytes()
    report = {'schema':'hepta.fit53-b49-gradient-input-binding.v1',
        'input_sha256':sha(raw),'input_bytes':len(raw),
        'source_linear_system_sha256':sha(source_bytes),
        'source_lp_float_matrices_sha256':sha(matrix_bytes),
        'action_rows':1018,'domains':792,'coordinates':49,
        'no_training_updates':True,'lp_candidate_head_read':False,
        'preparation_seconds':time.perf_counter()-start}
    (ROOT/'INPUT_BINDING.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    print(json.dumps(report,sort_keys=True))

if __name__ == '__main__':
    main()
