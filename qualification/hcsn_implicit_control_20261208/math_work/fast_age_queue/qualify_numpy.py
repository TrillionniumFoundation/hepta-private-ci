"""Synthetic queue checks runnable without PyTorch or a GPU."""
import hashlib
import json
from pathlib import Path
import time
import numpy as np
from queue_numpy import compare

HERE = Path(__file__).resolve().parent


def main():
    began = time.perf_counter()
    protocol = json.loads((HERE/'PROTOCOL.json').read_text())['numpy_queue_qualification']
    rng = np.random.default_rng(protocol['seed'])
    short = []
    jacobian = []
    for ages in protocol['age_counts']:
        for steps in sorted(set(x for x in (ages-1,ages,ages+1,3*ages+2) if x > 0)):
            hit = rng.uniform(0,1/(2*ages),(steps,2,3))
            for dtype in (np.float64,np.float32):
                short.append(compare(hit.astype(dtype),ages))
        steps = 3*ages+2
        # Each batch coordinate is one impulse basis vector. Since the queue
        # map is linear, this tests its complete derivative with respect to
        # every hit, including releases and partial final periods.
        jacobian.append(compare(np.eye(steps,dtype=np.float64)/(2*ages),ages,
                                include_negative_control=False))
    long = []
    for ages in protocol['long_fp32_age_counts']:
        hit = rng.uniform(0,1/(2*ages),(protocol['long_steps'],2,3)).astype(np.float32)
        long.append(compare(hit,ages))
    all_rows = short+jacobian+long
    gates = {
        'release_and_fifo_exact': all(x['maximum_release_error']==0 and x['final_fifo_exact_error']==0 for x in all_rows),
        'float64_moments': all(max(x['maximum_mass_error'],x['maximum_weighted_error'])
            <protocol['float64_maximum_moment_error_gate'] for x in all_rows if x['dtype']=='float64'),
        'float32_moments': all(max(x['maximum_mass_error'],x['maximum_weighted_error'])
            <protocol['float32_maximum_moment_error_gate'] for x in all_rows if x['dtype']=='float32'),
        'negative_control_detected': all(x['unrebased_first_error_above_1e_minus3_step'] is not None for x in long)}
    result = {'status': 'PASS' if all(gates.values()) else 'FAILED', 'qualification_gates': gates,
              'short_checks': short, 'linear_hit_jacobian_checks': jacobian, 'long_fp32_checks': long,
              'elapsed_seconds_context_only': time.perf_counter()-began,
              'scope': 'Queue algebra only; Torch all-network forward/gradient and GPU performance are pending cloud execution.',
              'source_sha256': {name: hashlib.sha256((HERE/name).read_bytes()).hexdigest()
                               for name in ('PROTOCOL.json','queue_numpy.py','qualify_numpy.py','neuron_fast.py')}}
    destination = HERE/('NUMPY_RESULTS.json' if result['status']=='PASS' else 'NUMPY_RESULTS_INITIAL.json')
    if destination.exists():
        raise RuntimeError('Refusing to overwrite '+str(destination))
    destination.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps({'status':result['status'],'gates':gates,'long_fp32_checks':long,
                      'elapsed_seconds':result['elapsed_seconds_context_only']},indent=2))
    if result['status']!='PASS':
        raise SystemExit(1)


if __name__=='__main__':
    main()
