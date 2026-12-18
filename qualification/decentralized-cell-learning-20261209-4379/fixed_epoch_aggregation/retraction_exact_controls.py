"""Three fixed rational controls for deletion and feature-state dependence."""

from fractions import Fraction as F
import json


def add(a, b):
    return [[x + y for x, y in zip(ar, br)] for ar, br in zip(a, b)]


def scale(a, c):
    return [[c * x for x in row] for row in a]


def mm(a, b):
    return [
        [sum((a[i][k] * b[k][j] for k in range(len(b))), F(0))
         for j in range(len(b[0]))]
        for i in range(len(a))
    ]


def inv2(a):
    determinant = a[0][0] * a[1][1] - a[0][1] * a[1][0]
    if determinant == 0:
        raise ValueError("singular exact matrix")
    return scale([[a[1][1], -a[0][1]], [-a[1][0], a[0][0]]], 1 / determinant)


def stats(rows):
    a = [[F(1), F(0)], [F(0), F(0)]]
    h = [[F(0)], [F(0)]]
    for x, y in rows:
        z = [[F(x)], [F(1)]]
        a = add(a, mm(z, [[F(x), F(1)]]))
        h = add(h, scale(z, F(y)))
    return a, h


def encode(value):
    if isinstance(value, F):
        return f"{value.numerator}/{value.denominator}"
    if isinstance(value, list):
        return [encode(v) for v in value]
    if isinstance(value, dict):
        return {k: encode(v) for k, v in value.items()}
    return value


def main():
    rows = [(F(-1), F(-1)), (F(0), F(0)), (F(1), F(1))]
    a, h = stats(rows)
    theta = mm(inv2(a), h)
    keep_a, keep_h = stats(rows[:2])
    direct = mm(inv2(keep_a), keep_h)
    z = [[F(1)], [F(1)]]
    az = mm(inv2(a), z)
    denominator = 1 - mm([[F(1), F(1)]], az)[0][0]
    old_error = mm([[F(1), F(1)]], theta)[0][0] - 1
    downdate = add(theta, scale(az, old_error / denominator))
    assert theta == [[F(2, 3)], [F(0)]]
    assert denominator == F(1, 3)
    assert direct == downdate == [[F(1, 3)], [F(-1, 3)]]

    empty_a, empty_h = stats([])
    determinant = empty_a[0][0] * empty_a[1][1] - empty_a[0][1] * empty_a[1][0]
    assert determinant == 0 and empty_h == [[F(0)], [F(0)]]
    singular_rejected = False
    try:
        inv2(empty_a)
    except ValueError:
        singular_rejected = True
    assert singular_rejected

    state = F(0)
    states = []
    for value in [F(1), F(0), F(0)]:
        state = state / 2 + value
        states.append(state)
    assert states == [F(1), F(1, 2), F(1, 4)]
    stale_a, stale_h = stats([(states[1], F(0)), (states[2], F(1))])
    replayed_a, replayed_h = stats([(F(0), F(0)), (F(0), F(1))])
    stale_theta = mm(inv2(stale_a), stale_h)
    replayed_theta = mm(inv2(replayed_a), replayed_h)
    assert stale_theta == [[F(-4, 33)], [F(6, 11)]]
    assert replayed_theta == [[F(0)], [F(1, 2)]]
    assert stale_theta != replayed_theta and stale_a != replayed_a
    result = {
        "schema": "hepta.retraction.exact-analytic-controls.v1",
        "passed": True,
        "predeclared_cases": 3,
        "model_forwards": 0,
        "new_task_rows": 0,
        "floating_training_calls": 0,
        "exact_2_by_2_inverse_calls": 5,
        "expected_singular_inverse_rejections": 1,
        "single_row": {
            "old_theta": theta,
            "downdate_denominator": denominator,
            "direct_theta": direct,
            "downdate_theta": downdate,
        },
        "empty": {"a": empty_a, "h": empty_h, "singular_rejected": singular_rejected},
        "state_dependency": {
            "original_states": states,
            "stale_remaining_theta": stale_theta,
            "replayed_remaining_theta": replayed_theta,
            "stale_a": stale_a,
            "replayed_a": replayed_a,
        },
    }
    print(json.dumps(encode(result), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
