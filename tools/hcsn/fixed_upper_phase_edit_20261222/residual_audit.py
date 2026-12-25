"""Inventory both actual and inverse-target residuals without refitting."""
import os
for _name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[_name] = '1'
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time
from unittest.mock import patch
import numpy as np
from implicit import BASE, ImplicitLayer, PhaseCell, checked, frozen
from phase import FixedUpperModel


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def complete_bounds(layer, before, actual, target, actual_drive, target_drive):
    before = np.asarray(before, dtype=float)
    if before.ndim != 3 or len(before) == 0:
        raise ValueError('nonempty old-state batch required')
    before = checked(before, (len(before), layer.width, 2), 'old states')
    actual = checked(actual, before.shape, 'actual states')
    target = checked(target, before.shape, 'desired states')
    shape = (len(before), layer.width)
    actual_drive = checked(actual_drive, shape, 'actual drives')
    target_drive = checked(target_drive, shape, 'target drives')
    def residuals(state, drive):
        scalar, recovery = np.empty(shape), np.empty(shape)
        for i in range(len(before)):
            for j, (cell, weight) in enumerate(zip(layer.cells, layer.risk_weights)):
                z, vnew = state[i, j]
                c, p, _, _ = cell.channels(float(z))
                rhs = before[i, j, 0]+layer.h*drive[i, j]-layer.h*before[i, j, 1]/layer.denominator[j]
                scalar[i, j] = layer.d[j]*z+layer.h*cell.restoring*c+layer.h*weight*p-rhs
                recovery[i, j] = layer.denominator[j]*vnew-before[i, j, 1]-layer.h*cell.epsilon*z
        return scalar, recovery
    actual_scalar, actual_recovery = residuals(actual, actual_drive)
    target_scalar, target_recovery = residuals(target, target_drive)
    bound_x = (layer.h*np.abs(actual_drive-target_drive)+np.abs(actual_scalar)+
               np.abs(target_scalar))/layer.margin
    eps = np.array([c.epsilon for c in layer.cells])
    bound_v = (layer.h*eps*bound_x+np.abs(actual_recovery)+np.abs(target_recovery))/layer.denominator
    return dict(bounds=frozen(np.stack((bound_x, bound_v), axis=-1)),
        errors=frozen(np.abs(actual-target)), actual_scalar=frozen(actual_scalar),
        target_scalar=frozen(target_scalar), actual_recovery=frozen(actual_recovery),
        target_recovery=frozen(target_recovery), actual_drive=actual_drive, target_drive=target_drive)


def run(path):
    start = time.perf_counter()
    report = json.loads(path.read_text())
    for name, digest in report['sources_sha256'].items():
        assert sha((BASE/name).read_bytes()) == digest
    tensor_path = path.with_name(report['tensor_artifact']['filename'])
    assert sha(tensor_path.read_bytes()) == report['tensor_artifact']['sha256']
    with np.load(tensor_path, allow_pickle=False) as loaded:
        arrays = {name: loaded[name] for name in loaded.files}
    for name, descriptor in report['tensor_artifact']['arrays'].items():
        assert list(arrays[name].shape) == descriptor['shape']
        assert str(arrays[name].dtype) == descriptor['dtype']
        assert sha(arrays[name].tobytes()) == descriptor['sha256']
    config = report['configuration']
    cells = tuple(PhaseCell(model=FixedUpperModel(**c['physics']), **{k:c[k] for k in
                  ('boundary', 'restoring', 'damping', 'epsilon', 'gamma')}) for c in config['cells'])
    layer = ImplicitLayer(cells, tuple(config['risk_weights']), config['h'])
    features = np.column_stack((arrays['inputs'], np.ones(len(arrays['inputs']))))
    actual_drive = features@arrays['edited_theta']
    with patch.object(ImplicitLayer, 'step', side_effect=AssertionError('no root solves in audit')), \
         patch.object(ImplicitLayer, 'pullback', side_effect=AssertionError('no neural VJP in audit')):
        result = complete_bounds(layer, arrays['old_states'], arrays['actual_states'],
            arrays['desired_states'], actual_drive, arrays['target_drives'])
    assert np.max(result['errors']-result['bounds']) <= 2e-12
    summary = dict(schema='hepta.hcsn.phase-edit.complete-residual-audit.v1',status='passed',
        input_qualification=dict(filename=path.name,sha256=sha(path.read_bytes())),
        input_tensors=dict(filename=tensor_path.name,sha256=sha(tensor_path.read_bytes())),
        script_sha256=sha(Path(__file__).read_bytes()), sources_sha256=report['sources_sha256'],
        verified_input_arrays=len(arrays), anchors=len(arrays['inputs']),
        maxima={k:float(np.max(np.abs(v))) for k,v in result.items()
                if k not in ('actual_drive','target_drive')},
        maximum_error_minus_complete_bound=float(np.max(result['errors']-result['bounds'])),
        declared_binary64_comparison_slack=2e-12,
        work=dict(root_solver_calls=0,neural_vjp_calls=0,parameter_updates=0,
                  channel_evaluations=2*len(arrays['inputs'])*layer.width),
        wall_seconds=time.perf_counter()-start,utc_finished=datetime.now(timezone.utc).isoformat(),
        interpretation=['includes actual and target scalar/recovery residuals',
            'additive audit of retained numerical anchors; original evidence unchanged',
            'binary64 residual and lower-bound arithmetic is not an outward interval certificate'])
    return summary, result

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--qualification', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    tensor_path = args.output.with_suffix('.npz')
    if args.output.exists() or tensor_path.exists():
        raise FileExistsError('fresh audit outputs required')
    report, arrays = run(args.qualification)
    np.savez_compressed(tensor_path, **arrays)
    report['tensor_artifact'] = dict(filename=tensor_path.name,sha256=sha(tensor_path.read_bytes()))
    args.output.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps(report))
