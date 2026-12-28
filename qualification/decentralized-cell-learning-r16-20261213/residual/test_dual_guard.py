"""Independent Fraction-oracle checks for post-hoc primal/dual refinement."""
import hashlib
import itertools
import json
from pathlib import Path
import random

import numpy as np

from dual_guard import decide_dual
from residual_guard import IntegerRidgeState
from test_residual_guard import exact_state, solve_exact

HERE = Path(__file__).resolve().parent


def main():
    rng = random.Random(16004)
    accepted = refused = new_certificates = checked = 0
    for trial in range(75):
        width, outputs, ridge = 4, 3, rng.choice([1, 3, 16])
        count = rng.randrange(1, 25)
        rows = [[rng.randrange(2) for _ in range(width - 1)] + [1] for _ in range(count)]
        labels = [rng.randrange(outputs) for _ in rows]
        state = IntegerRidgeState(width, outputs, ridge)
        state.add(range(count), np.asarray(rows, dtype=np.uint8), np.asarray(labels))
        alive = list(range(count))
        queries = np.array(list(itertools.product([0, 1], repeat=width)), dtype=np.uint8)
        for phase in range(3):
            gram, rhs = exact_state([rows[i] for i in alive], [labels[i] for i in alive], width, outputs, ridge)
            exact = solve_exact(gram, rhs)
            rounded = np.array([[float(v) for v in row] for row in exact])
            noisy = rounded + np.asarray([[rng.uniform(-.1, .1) for _ in range(outputs)] for _ in range(width)])
            candidates = [rounded, rounded[:, ::-1].copy(), noisy]
            expected = [max(range(outputs), key=lambda j: sum(int(x[i]) * exact[i][j] for i in range(width)))
                        for x in queries]
            for candidate in candidates:
                for profile in ['binary64_exact', 'q24_exact']:
                    baseline = state.witness(candidate, profile).decide(queries)
                    for solver in [lambda g, b: np.linalg.solve(g, b),
                                   lambda g, b: np.linalg.solve(g, b) + .1,
                                   lambda g, b: np.zeros_like(b)]:
                        decisions = decide_dual(state, candidate, queries, profile, solver)
                        for before, decision, reference in zip(baseline, decisions, expected):
                            checked += 1
                            if decision.action is None:
                                refused += 1
                            else:
                                accepted += 1
                                new_certificates += int(before.action is None)
                                assert decision.action == reference, (trial, phase, profile, decision, reference)
                            if before.action is not None:
                                assert decision == before
            if phase == 0:
                removed = alive[:len(alive) // 2]
                if removed:
                    state.remove(removed)
                    alive = alive[len(alive) // 2:]
            elif phase == 1:
                state.remove(alive)
                alive = []

    # G=2I,T=I has an exact target tie on x=(1,1). Candidate exaggerates class0.
    # Global norm bound refuses; exact z=(1/2,1/2) proves target tie and first0.
    state = IntegerRidgeState(2, 2, 1)
    state.add([0, 1], np.eye(2, dtype=np.uint8), np.array([0, 1]))
    query = np.array([[1, 1]], dtype=np.uint8)
    candidate = np.array([[.625, 0.], [.125, .5]])
    for profile in ['binary64_exact', 'q24_exact']:
        assert state.witness(candidate, profile).decide(query)[0].action is None
        exact_tie = decide_dual(state, candidate, query, profile, np.linalg.solve)[0]
        assert exact_tie.action == 0 and exact_tie.reason == 'dual_residual_certified'
        wrong = np.array([[.5, .125], [0., .625]])
        assert decide_dual(state, wrong, query, profile, np.linalg.solve)[0].action is None

    def broken_solver(g, b):
        raise np.linalg.LinAlgError("deliberately invalid numerical proposal")

    rejected_proposals = 0
    for profile in ['binary64_exact', 'q24_exact']:
        for solver in [lambda g, b: np.full_like(b, np.nan),
                       lambda g, b: np.zeros((1, 1)), broken_solver]:
            decision = decide_dual(state, candidate, query, profile, solver)[0]
            assert decision.action is None and decision.reason.startswith('dual_proposal_rejected:')
            rejected_proposals += 1

    result = dict(seed=16004, systems=75, withdrawal_phases=3, candidate_decisions=checked,
                  accepted=accepted, refused=refused, additional_certificates=new_certificates,
                  false_certificates=0, exact_dual_tie_cases=2, wrong_first_tie_refusals=2,
                  invalid_numerical_proposals_refused=rejected_proposals,
                  dual_source_sha256=hashlib.sha256((HERE / 'dual_guard.py').read_bytes()).hexdigest(),
                  protocol_sha256=hashlib.sha256((HERE / 'POSTHOC_PROTOCOL.md').read_bytes()).hexdigest(),
                  scope='independent small-system numerical checks with inaccurate dual proposals')
    (HERE / 'dual_test_results.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
