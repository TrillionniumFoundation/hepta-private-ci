"""Small independent oracles for the new implementation, not model efficacy."""

import json
from pathlib import Path

import numpy as np

from field import ConditionalField, FrozenQ24, trunc_div


def main():
    hidden = np.array([[1., 0., 1.], [0., 1., 2.], [2., 2., 4.]])
    nuisance = np.array([[0., 0., 1.], [0., 0., -2.]])
    negative = np.array([[-3., -3., 1.]])
    field = ConditionalField(hidden, [1, 2, 3], [2., 3., 1.], negative, nuisance, 1)
    expected = np.diag([2., 3., 1.])
    np.testing.assert_allclose(field.corrections(hidden), expected, atol=1e-12)
    np.testing.assert_allclose(field.corrections(hidden + [0., 0., 17.]), expected, atol=1e-12)
    np.testing.assert_allclose(field.corrections(np.zeros((1, 3))), 0, atol=1e-12)
    np.testing.assert_allclose(np.vstack([field.corrections(h[None]) for h in hidden]), expected)
    try:
        ConditionalField(np.array([[1., 0., 0.], [1., 0., 2.]]), [1, 2], [1., 1.],
                         negative, nuisance, 1)
    except ValueError as e:
        assert "Conflicting" in str(e)
    else:
        raise AssertionError("A contradictory quotient was admitted")
    np.testing.assert_array_equal(trunc_div(np.array([-9, -8, -7, 0, 7, 8, 9]), 8),
                                  [-1, -1, 0, 0, 0, 1, 1])
    directory = Path(__file__).parent / "fixtures"
    fixtures = {p.stem: json.loads(p.read_text()) for p in directory.glob("*.json")}
    native = FrozenQ24(fixtures)
    counts = 0
    for name, (w, bias, _) in native.heads.items():
        for case in fixtures[name]["cases"]:
            raw = np.asarray(case["features"], dtype=np.int64) @ w.T + bias * (1 << 24)
            got = trunc_div(raw, 1 << 24)
            np.testing.assert_array_equal(got, case["expected"])
            counts += len(got)
    # A negative label is an abstention, never Python's final-array index.
    sentinel = object.__new__(FrozenQ24)
    for forbidden in [-1, 4]:
        def controlled_scores(name, hidden, center=None):
            if name == "gate":
                return np.array([[0, 1]]), np.array([-1, 1])
            if name == "next0":
                return np.array([[10, 0]]), np.array([forbidden, 0])
            return np.array([[1]]), np.array([3])
        sentinel.scores = controlled_scores
        original = np.array([[1., 2., 3., 4.]])
        got, changed = sentinel.apply(np.zeros((1, 3)), original, first=False)
        np.testing.assert_array_equal(got, original)
        assert not changed.any()
    print(json.dumps({"new_field_invariants": 6, "abstention_boundary_cases": 2,
                      "archived_score_oracles": counts,
                      "model_forward_executed": False}))


if __name__ == "__main__":
    main()
