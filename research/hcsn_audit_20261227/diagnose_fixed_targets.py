"""Inspect saved channel errors and pointwise target geometry, without training."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
HCSN = REPO / 'tools/hcsn'
PARENT = HCSN / 'forward_tangent_edit_20261227/results/final_verified'


def diagnose():
    receipt_path, arrays_path = PARENT / 'QUALIFICATION.json', PARENT / 'TRAJECTORIES.npz'
    receipt = json.loads(receipt_path.read_text())
    if receipt['passed'] is not True:
        raise ValueError('passing frozen parent required')
    for name, expected in receipt['source_identities'].items():
        if hashlib.sha256((HCSN / name).read_bytes()).hexdigest() != expected:
            raise ValueError('parent source identity mismatch: ' + name)
    sys.path.insert(0, str(HCSN / 'forward_tangent_edit_20261227'))
    from tangent import MovingImplicit
    from fixed_upper import FixedUpperModel
    setup = dict(cost_inverse_calls=0, cost_excess_evaluations=0)
    old_cost, old_excess = FixedUpperModel.solve_cost, FixedUpperModel.cost_excess_from_gap
    def counted_cost(self, *args, **kwargs):
        setup['cost_inverse_calls'] += 1
        return old_cost(self, *args, **kwargs)
    def counted_excess(self, *args, **kwargs):
        setup['cost_excess_evaluations'] += 1
        return old_excess(self, *args, **kwargs)
    FixedUpperModel.solve_cost, FixedUpperModel.cost_excess_from_gap = counted_cost, counted_excess
    try:
        operator = MovingImplicit()
    finally:
        FixedUpperModel.solve_cost, FixedUpperModel.cost_excess_from_gap = old_cost, old_excess
    if json.loads(json.dumps(operator.configuration())) != receipt['operator']:
        raise ValueError('diagnostic geometry differs from qualified operator')
    if receipt['protocol']['head_rows'] != [[1., 0.], [0., 1.], [0., 0.]]:
        raise ValueError('this diagnostic requires direct margin/Risk outputs')
    with np.load(arrays_path, allow_pickle=False) as arrays:
        goals = arrays['goals'].copy()
        before = arrays['initial_predictions'].copy()
        after = arrays['final_predictions'].copy()
    if any(value.shape != (64, 2) or not np.isfinite(value).all()
           for value in (goals, before, after)):
        raise ValueError('finite saved 64-by-2 outputs required')
    before_sse = np.sum((before-goals)**2, axis=0)
    after_sse = np.sum((after-goals)**2, axis=0)
    geometry = operator.geometry
    rows = []
    for index, (margin, risk) in enumerate(goals, 1):
        lower = geometry.at_margin(float(margin), geometry.lower).risk
        upper = geometry.at_margin(float(margin), geometry.upper).risk
        if not np.isfinite([lower, upper]).all() or not lower < upper:
            raise ArithmeticError('finite ordered geometry range required')
        rows.append(dict(step=index, target_margin=float(margin), target_risk=float(risk),
            risk_lower=float(lower), risk_upper=float(upper),
            inside_pointwise_boundary_image=bool(lower <= risk <= upper),
            below_lower_gap=max(0., float(lower-risk)),
            above_upper_gap=max(0., float(risk-upper))))
    paths = [receipt_path, arrays_path, Path(__file__).resolve()]
    return dict(schema='hepta.hcsn.fixed-target-diagnostic.v1',
        source_sha256={str(path.relative_to(REPO)): hashlib.sha256(path.read_bytes()).hexdigest()
                       for path in paths},
        parent_sources_verified=len(receipt['source_identities']),
        channel_order=['margin', 'Risk'], channel_sse_before=before_sse.tolist(),
        channel_sse_after=after_sse.tolist(),
        channel_relative_change_percent=((after_sse/before_sse-1)*100).tolist(),
        actual_total_sse_before=float(sum(before_sse)), actual_total_sse_after=float(sum(after_sse)),
        pointwise=dict(boundary_box=[geometry.lower, geometry.upper], rows=rows,
            outside_count=sum(not row['inside_pointwise_boundary_image'] for row in rows),
            below_count=sum(row['below_lower_gap'] > 0 for row in rows),
            above_count=sum(row['above_upper_gap'] > 0 for row in rows)),
        work=dict(model_setup=setup, endpoint_geometry_evaluations=2*len(rows),
                  model_step_calls=0, optimization_updates=0, training_reexecutions=0),
        scope='Post-training analysis of the unchanged frozen task; scalar SSE can trade one channel against another. Endpoint image checks are numerical diagnostics under the existing positive boundary derivative, not new interval enclosures or a full shared-trajectory feasibility proof. No goals, weights or optimization settings are changed.')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    destination = parser.parse_args().output
    if destination.exists():
        raise FileExistsError(destination)
    result = diagnose()
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open('x', encoding='utf-8') as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write('\n')
    print(json.dumps(dict(channel_sse_before=result['channel_sse_before'],
                          channel_sse_after=result['channel_sse_after'],
                          outside_pointwise_image=result['pointwise']['outside_count'])))


if __name__ == '__main__':
    main()
