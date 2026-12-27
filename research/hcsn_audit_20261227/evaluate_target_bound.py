"""Evaluate a declared geometry-bound formula from retained diagnostics only."""
import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
DIAGNOSTIC = HERE / 'FIXED_TARGET_DIAGNOSTICS.json'
PARENT = REPO / 'tools/hcsn/forward_tangent_edit_20261227/results/final_verified/QUALIFICATION.json'


def main():
    diagnostic, parent = [json.loads(path.read_text()) for path in (DIAGNOSTIC, PARENT)]
    for name, expected in diagnostic['source_sha256'].items():
        if hashlib.sha256((REPO / name).read_bytes()).hexdigest() != expected:
            raise ValueError('retained diagnostic source mismatch: ' + name)
    slope = float(parent['operator']['constants']['risk_spatial_max'])
    gaps = [max(row['below_lower_gap'], row['above_upper_gap'])
            for row in diagnostic['pointwise']['rows']]
    values = [gap**2 / (1 + slope**2) for gap in gaps]
    paths = [DIAGNOSTIC, PARENT, HERE / 'TARGET_GEOMETRY_BOUND.md', Path(__file__).resolve()]
    result = dict(schema='hepta.hcsn.joint-output-lower-bound.v1',
        source_sha256={str(path.relative_to(REPO)): hashlib.sha256(path.read_bytes()).hexdigest()
                       for path in paths},
        formula='sum_t delta_t**2 / (1 + S**2)', margin_lipschitz_bound=slope,
        risk_gaps=gaps, per_time_bound_values=values,
        summed_bound_value=sum(values), parent_actual_final_loss=parent['actual']['loss_after'],
        numerical_scope='Binary64 evaluation of a proved exact-real inequality; no new interval enclosure.',
        work=dict(model_steps=0, optimization_updates=0),
        scope='Unweighted margin/Risk identity head and the declared geometry box; not a proof of optimal trained weights or shared-control reachability.')
    destination = HERE / 'TARGET_LOWER_BOUND.json'
    with destination.open('x', encoding='utf-8') as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write('\n')
    print(json.dumps(dict(margin_lipschitz_bound=slope, summed_bound_value=sum(values),
                          minimum_gap=min(gaps), maximum_gap=max(gaps))))


if __name__ == '__main__':
    main()
