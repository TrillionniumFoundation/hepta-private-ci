"""Qualify reachable next-actual-boundary edits on fixed old population states."""
import os
for _name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[_name] = '1'
import argparse
import ast
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import time
import numpy as np
import scipy
from edit import BASE, costs_for_next_boundaries, realize, verify_realization
from closed_loop import ClosedLoop

HERE = Path(__file__).resolve().parent
ORIGINAL_COMMIT = '4307050c1f77e61b3a24312d446b7212f2ce0a62'
ORIGINAL_EDIT_SHA = '684bf51f4eb7ad7c522baf0f37fe3832ce83c30efa5013390e480e3e8b81f6f1'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def original_ast_check():
    path = 'tools/hcsn/fixed_upper_controller_edit_20261222/edit.py'
    original = subprocess.check_output(['git', 'show', ORIGINAL_COMMIT+':'+path], cwd=BASE)
    assert digest(original) == ORIGINAL_EDIT_SHA
    current = (HERE/'edit.py').read_bytes()
    wanted = {'Edit', 'realize', 'verify_realization'}
    def definitions(raw):
        return {node.name: ast.dump(node, include_attributes=False)
                for node in ast.parse(raw).body
                if isinstance(node, (ast.ClassDef, ast.FunctionDef)) and node.name in wanted}
    before, after = definitions(original), definitions(current)
    assert set(before) == wanted and before == after
    return dict(reference_commit=ORIGINAL_COMMIT, original_edit_sha256=ORIGINAL_EDIT_SHA,
                preserved_ast={name: digest(value.encode()) for name, value in sorted(before.items())},
                target_only_qualification_rerun=False)


def qualify():
    begin, cpu = time.perf_counter(), time.process_time()
    names = ['fixed_upper_cost_20261222/fixed_upper.py', 'fixed_upper_cost_20261222/coupled.py',
             'fixed_upper_temporal_20261222/temporal.py', 'fixed_upper_closed_loop_20261222/closed_loop.py',
             'fixed_upper_controller_edit_20261222/edit.py',
             'fixed_upper_controller_edit_20261222/qualify_next_boundary.py']
    source = {name: digest((BASE/name).read_bytes()) for name in names}
    preserved = original_ast_check()
    network = ClosedLoop(input_size=5)
    layer = network.controller
    original = network.default_parameters()
    original_bytes = {key: value.tobytes() for key, value in original.items()}
    adjoint_calls = []
    def forbidden_adjoint(*args, **kwargs):
        adjoint_calls.append(True)
        raise AssertionError('next-boundary realization must not call a neural VJP')
    network.vjp = forbidden_adjoint
    layer.vjp = forbidden_adjoint

    count, n = 16, network.n
    row = np.arange(count)[:, None]
    column = np.arange(network.input_size)[None, :]
    inputs = .65*np.sin(.37*(row+1)*(column+1))+.25*np.cos(.19*(row+2)*(column+2))
    design = np.column_stack((inputs, np.ones(count)))
    assert np.linalg.matrix_rank(design) == network.input_size+1
    low = np.array([layer.inverse(m, k).boundary for m, k in zip(layer.models, layer.upper)])
    high = np.array([layer.inverse(m, k).boundary for m, k in zip(layer.models, layer.lower)])
    fraction = .25+.5*((3*row+5*np.arange(n)[None, :]) % 17)/16
    current = low+(high-low)*fraction
    old_states = [tuple(cell.initial(float(b)) for cell, b in zip(network.cells, boundaries))
                  for boundaries in current]
    summaries = np.array([[cell.y@state.active for cell, state in zip(network.cells, states)]
                          for states in old_states])
    alpha = np.array([cell.alpha for cell in network.cells])
    q = 1-alpha
    teacher = {key: value.copy() for key, value in original.items()}
    teacher['U'] += .17*np.sin(.23+np.arange(teacher['U'].size).reshape(teacher['U'].shape))
    teacher['bias'] += .12*np.cos(.4+np.arange(n))
    _, teacher_actual = network.parameters(teacher)
    solutions = [layer.solve(s, u, teacher_actual) for s, u in zip(summaries, inputs)]
    teacher_costs = np.array([solution.cost for solution in solutions])
    teacher_targets = np.array([solution.fields.boundary for solution in solutions])
    desired = q*current+alpha*teacher_targets

    recovered_costs = costs_for_next_boundaries(network, current, desired)
    assert not recovered_costs.flags.writeable
    inverse_cost_error = float(np.max(np.abs(recovered_costs-teacher_costs)))
    assert inverse_cost_error < 2e-12
    edit = realize(network, original, inputs, summaries, recovered_costs, strength=1e-4)
    checked = verify_realization(network, edit)
    target_bounds = np.array([record['boundary_error_bound'] for record in checked['anchors']])
    next_bounds = alpha*target_bounds
    actual, event_masses, forward_records, baseline_costs = [], [], [], []
    for u, states in zip(inputs, old_states):
        sequence = network.run(u[None, :], edit.parameters, initial=states)
        actual.append([step.after.boundary for step in sequence.steps[0]])
        event_masses.append(sequence.events[0])
        baseline_costs.append(sequence.equilibria[0].cost)
        forward_records.append(sequence.work)
    actual = np.array(actual)
    actual_error = np.abs(actual-desired)
    numerical_slack = 2e-12
    assert np.all(actual_error <= next_bounds+numerical_slack)

    # The same mass coordinates give the same controller summary, even when
    # the old physical boundary differs. This deliberately tests conditionally
    # different initial states, not a new reset deposit or a new fitted edit.
    displacement = .01*(high-low)*np.where(np.arange(n) % 2 == 0, 1, -1)
    shifted_actual, shifted_costs, shifted_summary_error = [], [], 0.0
    for u, states, s in zip(inputs, old_states, summaries):
        changed = tuple(cell.state(state.boundary+delta, state.active, state.refractory)
                        for cell, state, delta in zip(network.cells, states, displacement))
        changed_summary = np.array([cell.y@state.active for cell, state in zip(network.cells, changed)])
        shifted_summary_error = max(shifted_summary_error, float(np.max(np.abs(changed_summary-s))))
        sequence = network.run(u[None, :], edit.parameters, initial=changed)
        shifted_actual.append([step.after.boundary for step in sequence.steps[0]])
        shifted_costs.append(sequence.equilibria[0].cost)
        forward_records.append(sequence.work)
    shifted_actual = np.array(shifted_actual)
    shifted_target_error = float(np.max(np.abs(np.array(shifted_costs)-np.array(baseline_costs))))
    shift_law_error = float(np.max(np.abs(shifted_actual-actual-q*displacement)))
    assert shifted_summary_error == 0 and shifted_target_error == 0
    assert shift_law_error < 2e-14

    beyond = desired.copy()
    beyond[0, 0] = q[0]*current[0, 0]+alpha[0]*(high[0]+.1*(high[0]-low[0]))
    invalid_current = current.copy()
    invalid_current[0, 0] = low[0]-.01*(high[0]-low[0])
    rejection_cases = [('unreachable_next', current, beyond),
        ('current_outside_box', invalid_current, desired),
        ('wrong_current_rank', current[0], desired[0]),
        ('wrong_desired_shape', current, desired[:, :-1]),
        ('next_lower_endpoint', current, q*current+alpha*low),
        ('next_upper_endpoint', current, q*current+alpha*high)]
    rejected = []
    for name, old, wanted in rejection_cases:
        try:
            costs_for_next_boundaries(network, old, wanted)
        except ValueError:
            rejected.append(name)
        else:
            raise AssertionError('invalid next-boundary request accepted: '+name)
    assert all(original[key].tobytes() == original_bytes[key] for key in original)
    assert all(edit.parameters[key].tobytes() == original_bytes[key]
               for key in edit.diagnostics['frozen_keys'])
    assert not adjoint_calls and sum(cell.adjoint_solves for cell in network.cells) == 0
    assert source == {name: digest((BASE/name).read_bytes()) for name in names}

    report = dict(schema='hepta.hcsn.fixed-H.next-actual-boundary-edit.qualification.v1',
        status='passed', source_sha256=source, original_target_only_code=preserved,
        configuration=network.configuration(), anchors=count, neural_adjoint_calls=0,
        environment=dict(utc_finished=datetime.now(timezone.utc).isoformat(),
            python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
            platform=platform.platform(),
            git_head=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=BASE, text=True).strip(),
            blas_threads={key: os.environ[key] for key in
                          ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS')}),
        construction=dict(inputs='fixed trigonometric design, no random selection',
            current_boundaries='different per cell and anchor; interior quarter-to-three-quarter box',
            old_population='cell.initial at that current boundary',
            teacher='same family, only U and bias differ', desired='q*current+alpha*teacher_target',
            design_rank=int(np.linalg.matrix_rank(design))),
        inverse_cost_error=inverse_cost_error, edit=edit.diagnostics, realization=checked,
        next_actual_boundary=dict(maximum_absolute_error=float(actual_error.max()),
            maximum_bound=float(next_bounds.max()), numerical_slack=numerical_slack,
            maximum_error_minus_bound=float(np.max(actual_error-next_bounds)),
            errors=actual_error.tolist(), bounds=next_bounds.tolist(),
            maximum_forward_mass_error=max(record['maximum_mass_error'] for record in forward_records)),
        changed_old_boundary_control=dict(displacement=displacement.tolist(),
            identical_mass_coordinates=True, maximum_summary_difference=shifted_summary_error,
            maximum_target_cost_difference=shifted_target_error, maximum_shift_law_error=shift_law_error,
            predicted_output_shift=(q*displacement).tolist(),
            maximum_error_against_original_desired=float(np.max(np.abs(shifted_actual-desired)))),
        rejected=rejected, immutable_return=True, original_parameters_byte_identical=True,
        frozen_parameters_byte_identical=True,
        work=dict(total_scalar_inverse_calls=layer.scalar_solves_total, edit_lstsq_solves=1,
            population_forward_solves=sum(cell.forward_solves for cell in network.cells),
            population_adjoint_solves=sum(cell.adjoint_solves for cell in network.cells),
            one_step_forward_runs=len(forward_records)),
        timing=dict(wall_seconds=time.perf_counter()-begin, cpu_seconds=time.process_time()-cpu),
        interpretation=['synthetic anchor realization; no real-data training',
            'only the newly added next-boundary contract is qualified here',
            'original target-only AST identity is checked instead of rerunning unrelated qualification',
            'boundary bound is conditional on the same old state and input',
            'changed-old-state control deliberately demonstrates failure of an unconditional target claim',
            'regularization leaves a measurable realization residual',
            'numeric bounds are not outward interval certificates'])
    tensors = dict(inputs=inputs, summaries=summaries, current_boundaries=current,
        old_active=np.array([[state.active for state in states] for states in old_states]),
        old_refractory=np.array([[state.refractory for state in states] for states in old_states]),
        desired_next_boundaries=desired, teacher_costs=teacher_costs, teacher_targets=teacher_targets,
        recovered_costs=recovered_costs, actual_next_boundaries=actual,
        next_boundary_error=actual_error, next_boundary_bound=next_bounds,
        event_masses=np.array(event_masses), displacement=displacement,
        changed_old_actual_next=shifted_actual)
    for label, parameters in [('original', original), ('teacher', teacher), ('edited', edit.parameters)]:
        tensors.update({label+'_'+key: value for key, value in parameters.items()})
    return report, tensors


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    tensor_path = args.output.with_suffix('.npz')
    if args.output.exists() or tensor_path.exists():
        raise FileExistsError('use fresh output paths')
    report, tensors = qualify()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(tensor_path, **tensors)
    report['tensor_artifact'] = dict(filename=tensor_path.name, sha256=digest(tensor_path.read_bytes()),
        arrays={name: dict(shape=list(value.shape), dtype=str(value.dtype), sha256=digest(value.tobytes()))
                for name, value in tensors.items()})
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    print(json.dumps(dict(status=report['status'], inverse_cost_error=report['inverse_cost_error'],
        maximum_next_error=report['next_actual_boundary']['maximum_absolute_error'],
        maximum_error_minus_bound=report['next_actual_boundary']['maximum_error_minus_bound'],
        changed_old_boundary_shift_error=report['changed_old_boundary_control']['maximum_shift_law_error'],
        rejected=report['rejected'], wall_seconds=report['timing']['wall_seconds'])))
