"""Synthetic target-realization qualification; no real-data fitting."""
import os
for _name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[_name] = '1'
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import time
import numpy as np
import scipy
from edit import BASE, realize, verify_realization
from closed_loop import ClosedLoop

HERE = Path(__file__).resolve().parent


def identity(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def qualify():
    begin, cpu = time.perf_counter(), time.process_time()
    names = ['fixed_upper_cost_20261222/fixed_upper.py', 'fixed_upper_cost_20261222/coupled.py',
             'fixed_upper_temporal_20261222/temporal.py', 'fixed_upper_closed_loop_20261222/closed_loop.py',
             'fixed_upper_controller_edit_20261222/edit.py',
             'fixed_upper_controller_edit_20261222/qualify.py']
    source = {p: identity(BASE/p) for p in names}
    network = ClosedLoop(input_size=5)
    layer = network.controller
    original = network.default_parameters()
    old_bytes = {k: v.tobytes() for k, v in original.items()}
    rng = np.random.Generator(np.random.PCG64(2161))
    teacher = {k: v.copy() for k, v in original.items()}
    teacher['U'] += .25*rng.standard_normal(teacher['U'].shape)
    teacher['bias'] += .15*rng.standard_normal(teacher['bias'].shape)
    _, teacher_actual = network.parameters(teacher)
    inputs = .7*rng.standard_normal((48, 5))
    summaries = rng.uniform(.15, .75, (48, 3))
    target_solutions = [layer.solve(s, u, teacher_actual) for u, s in zip(inputs, summaries)]
    targets = np.array([solution.cost for solution in target_solutions])
    adjoint_calls = []
    def forbidden_adjoint(*args, **kwargs):
        adjoint_calls.append(True)
        raise RuntimeError('target-realization qualification must not call a neural adjoint')
    network.vjp = forbidden_adjoint
    layer.vjp = forbidden_adjoint
    phase = time.perf_counter()
    edit = realize(network, original, inputs, summaries, targets, strength=1e-4)
    solve_seconds = time.perf_counter()-phase
    checked = verify_realization(network, edit)
    teacher_matrix = np.vstack((teacher['U'].T, teacher['bias'][None, :]))
    inverse_drive_error = float(np.max(np.abs(edit.target_drives-edit.design@teacher_matrix)))
    assert inverse_drive_error < 1e-12
    normal_solution = np.linalg.solve(edit.design.T@edit.design+1e-4*np.eye(6),
                                      edit.design.T@edit.target_drives+1e-4*edit.prior)
    independent_error = float(np.max(np.abs(edit.edited-normal_solution)))
    assert independent_error < 1e-12
    singular = np.linalg.svd(edit.design, compute_uv=False)
    shrink_bound = 1e-4/(singular[-1]**2+1e-4)*np.linalg.norm(teacher_matrix-edit.prior)
    recovered_error = float(np.linalg.norm(edit.edited-teacher_matrix))
    assert recovered_error <= shrink_bound+2e-12
    assert edit.diagnostics['objective_after'] <= edit.diagnostics['objective_before']+1e-12
    for row in checked['anchors']:
        assert np.all(np.array(row['absolute_cost_error']) <= np.array(row['cost_error_bound'])+1e-12)
        assert np.all(np.array(row['absolute_boundary_error']) <= np.array(row['boundary_error_bound'])+1e-12)
    single = realize(network, original, inputs[:1], summaries[:1], targets[:1], strength=.1)
    a = single.design[0]
    rank_one = single.prior+np.outer(a, single.target_drives[0]-a@single.prior)/(.1+a@a)
    rank_one_error = float(np.max(np.abs(single.edited-rank_one)))
    assert rank_one_error < 1e-12
    contradictory_u, contradictory_s = np.repeat(inputs[:1], 2, axis=0), np.repeat(summaries[:1], 2, axis=0)
    contradictory_targets = np.array([[.15, .3, .2], [.7, .6, .65]])
    incompatible = realize(network, original, contradictory_u, contradictory_s, contradictory_targets, strength=.1)
    incompatible_checked = verify_realization(network, incompatible)
    assert np.max(np.abs(incompatible.drive_residual)) > 1
    for row in incompatible_checked['anchors']:
        assert np.all(np.array(row['absolute_cost_error']) <= np.array(row['cost_error_bound'])+1e-12)
        assert np.all(np.array(row['absolute_boundary_error']) <= np.array(row['boundary_error_bound'])+1e-12)
    held_u = .7*rng.standard_normal((32, 5))
    held_s = rng.uniform(.15, .75, (32, 3))
    _, edited_actual = network.parameters(edit.parameters)
    held = []
    for u, s in zip(held_u, held_s):
        truth, proposed = layer.solve(s, u, teacher_actual), layer.solve(s, u, edited_actual)
        held.append(dict(cost_error=float(np.max(np.abs(proposed.cost-truth.cost))),
                         boundary_error=float(np.max(np.abs(proposed.fields.boundary-truth.fields.boundary)))))
    rejected = []
    for name, target, strength in [('lower_endpoint', np.broadcast_to(layer.lower, targets.shape), 1e-4),
                                   ('upper_endpoint', np.broadcast_to(layer.upper, targets.shape), 1e-4),
                                   ('zero_penalty', targets, 0.0)]:
        try:
            realize(network, original, inputs, summaries, target, strength=strength)
        except ValueError:
            rejected.append(name)
        else:
            raise AssertionError('invalid request accepted: '+name)
    assert all(original[k].tobytes() == old_bytes[k] for k in original)
    assert all(edit.parameters[k].tobytes() == old_bytes[k] for k in edit.diagnostics['frozen_keys'])
    assert not adjoint_calls
    assert source == {p: identity(BASE/p) for p in names}
    report = dict(schema='hepta.hcsn.fixed-H.affine-target-edit.qualification.v1', status='passed',
        source_sha256=source, configuration=network.configuration(),
        environment=dict(utc_finished=datetime.now(timezone.utc).isoformat(), python=platform.python_version(),
            numpy=np.__version__, scipy=scipy.__version__, platform=platform.platform(),
            git_head=subprocess.check_output(['git','rev-parse','HEAD'],text=True,cwd=BASE).strip()),
        anchors=48, synthetic_teacher='same controller family; only U and bias differ',
        edit=edit.diagnostics, realization=checked, inverse_drive_error=inverse_drive_error,
        independent_normal_solution_error=independent_error, teacher_parameter_error=recovered_error,
        teacher_parameter_error_bound=float(shrink_bound), rank_one_closed_form_error=rank_one_error,
        contradictory_anchor=dict(edit=incompatible.diagnostics, realization=incompatible_checked,
            maximum_drive_residual=float(np.max(np.abs(incompatible.drive_residual)))),
        held_out_synthetic_contexts=held, held_out_synthetic_maximum_cost_error=max(r['cost_error'] for r in held),
        held_out_synthetic_maximum_boundary_error=max(r['boundary_error'] for r in held),
        rejected=rejected, frozen_parameters_byte_identical=True, original_parameters_byte_identical=True,
        neural_adjoint_calls=len(adjoint_calls), work=dict(total_scalar_inverse_calls=layer.scalar_solves_total,
            edit_lstsq_solves=3, independent_normal_solves=1),
        timing=dict(main_edit_window_seconds=solve_seconds, total_wall_seconds=time.perf_counter()-begin,
                    process_cpu_seconds=time.process_time()-cpu),
        interpretation=['synthetic inverse realization, not task training or multimodal evaluation',
            'targets are supplied by a known synthetic controller, not discovered from labels',
            'fixed anchors do not imply unchanged future free-running state occupancy',
            'runtime window includes target-field construction and lstsq, excludes target generation',
            'no BP, but scalar inverse/field and validation computation remain'])
    tensors = dict(inputs=inputs, summaries=summaries, target_costs=targets,
        target_drives=edit.target_drives, design=edit.design, prior=edit.prior, edited=edit.edited,
        teacher=teacher_matrix, held_inputs=held_u, held_summaries=held_s,
        incompatible_inputs=contradictory_u, incompatible_summaries=contradictory_s,
        incompatible_target_costs=contradictory_targets, incompatible_edited=incompatible.edited)
    return report, tensors


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    tensors_path = args.output.with_suffix('.npz')
    if args.output.exists() or tensors_path.exists():
        raise FileExistsError('use fresh output paths')
    report, tensors = qualify()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(tensors_path, **tensors)
    report['tensors'] = dict(filename=tensors_path.name, sha256=identity(tensors_path))
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    print(json.dumps({k:report[k] for k in ['status','inverse_drive_error',
        'independent_normal_solution_error','teacher_parameter_error',
        'held_out_synthetic_maximum_cost_error','timing']}))
