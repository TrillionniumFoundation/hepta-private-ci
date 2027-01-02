"""Exact boundary checks on authored values and already exposed diagnostic inputs."""
from fractions import Fraction as F
import json
import math
from pathlib import Path
import numpy as np
import belief
import belief_reference
import local_memory
from projection import BUDGET_MARGIN, RADIUS, TAU, project_margin


def run_checks():
    root = Path(__file__).resolve().parent
    rows = json.loads((root / "DEVELOPMENT_DIAGNOSTIC.json").read_text())["records"]
    filters = 0
    for row in rows:
        weights = belief.INITIAL
        for cursor, observation in enumerate(row["observations"]):
            weights = belief.update(weights, int(observation), cursor)
        assert [str(v) for v in weights] == row["belief"]["weights"]
        assert belief_reference.compare_posterior(weights, row["observations"])
        filters += 1
    points = (-1., -.125, math.nextafter(-.125, 0.), -0., 0.,
              math.nextafter(0., 1.), math.nextafter(.125, 0.), .125,
              math.nextafter(.125, 1.), 1.)
    enclosures = 0
    for x in points:
        for center in points:
            lower, upper = local_memory.squared_difference_interval(x, center)
            exact = (F(x) - F(center))**2
            assert F(lower) <= exact <= F(upper)
            enclosures += 1
    memory = local_memory.Parameters.load(root / "MEMORY_PARAMETERS.npz")
    for i, trajectory in enumerate(memory.observations):
        bounds = local_memory.INITIAL
        for cursor, x in enumerate(trajectory):
            bounds, _, _ = local_memory.update(bounds, x, cursor, memory)
        assert local_memory.certified_response(bounds) == i
        assert belief_reference.local_matches(trajectory, memory.observations) == [i]
    assert F(BUDGET_MARGIN) == F(RADIUS) - F(TAU)
    margins = (-.25, -BUDGET_MARGIN, math.nextafter(-BUDGET_MARGIN, -1.),
               -0., 0., BUDGET_MARGIN, math.nextafter(BUDGET_MARGIN, 1.), .25)
    projections = 0
    for m in margins:
        for q in (-1., 0., 1.):
            for posterior in (-1, 0, 1):
                for response in (-1, 0, 1):
                    z, reason = project_margin(m, q, posterior, response)
                    assert abs(F(z) - F(m)) <= F(RADIUS)
                    if not response and z != m:
                        assert posterior != 0 and (1 if z > 0 else -1) == posterior
                    if abs(m) > BUDGET_MARGIN:
                        assert z == m
                    projections += 1
    return dict(passed=True, exposed_filter_trajectories=filters, squared_distance_enclosures=enclosures,
                exact_prototype_hits=2, bounded_projection_cases=projections,
                HCSN_Stem_step_calls=0, new512_panel_evaluations=0,
                independent_reference_counts=dict(belief_reference.CALLS))


if __name__ == "__main__":
    print(json.dumps(run_checks(), sort_keys=True))
