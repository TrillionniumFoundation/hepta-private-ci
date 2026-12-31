"""Fixed hand-declared source fixtures; no candidate or oracle imports."""

from fractions import Fraction as F

ZERO = F(0)


def _cube(n, y_count, entries):
    return tuple(tuple(tuple(entries.get((x, j, y), ZERO)
                             for y in range(y_count))
                       for j in range(n)) for x in range(n))


def _constant(n, value):
    return tuple(tuple(value for _ in range(n)) for _ in range(n))


def _case(name, b, db, kernel, dk, critics, radius=F(1), ids=None):
    return name, {
        "outcome_ids": ids or tuple("o" + str(y) for y in range(len(critics))),
        "belief": b, "kernel": kernel, "belief_direction": db,
        "kernel_direction": dk, "critics": critics,
        "feasible_radius": radius,
    }


def positive_fixtures():
    cases = []
    cases.append(_case(
        "P01_one_state_constant", (F(1),), (ZERO,),
        _cube(1, 1, {(0, 0, 0): F(1)}), _cube(1, 1, {}),
        (_constant(1, F(-1)),),
    ))
    identity = _cube(2, 1, {(0, 0, 0): F(1), (1, 1, 0): F(1)})
    cases.append(_case(
        "P02_nonsymmetric_critic", (F(1, 2), F(1, 2)),
        (F(-1, 4), F(1, 4)), identity, _cube(2, 1, {}),
        (((F(-1), F(-2)), (F(-3), F(-4))),),
    ))
    kernel = _cube(2, 2, {
        (0, 0, 0): F(1, 2), (0, 1, 1): F(1, 2),
        (1, 1, 0): F(1, 4), (1, 0, 1): F(3, 4),
    })
    direction = _cube(2, 2, {
        (0, 0, 0): F(-1, 16), (0, 1, 1): F(1, 16),
        (1, 1, 0): F(1, 16), (1, 0, 1): F(-1, 16),
    })
    critics = (
        ((F(-1), F(-1, 2)), (F(-2), F(-3))),
        ((ZERO, F(-4)), (F(-1), F(-1, 4))),
    )
    cases.append(_case(
        "P03_joint_b_and_kernel", (F(1, 2), F(1, 2)),
        (F(1, 8), F(-1, 8)), kernel, direction, critics,
    ))
    tiny = F(1, 1 << 63)
    cases.append(_case(
        "P04_tiny_positive_mass", (F(1),), (ZERO,),
        _cube(1, 2, {(0, 0, 0): tiny, (0, 0, 1): F(1) - tiny}),
        _cube(1, 2, {(0, 0, 0): tiny, (0, 0, 1): -tiny}),
        (_constant(1, F(-4)), _constant(1, F(-1))),
    ))
    initial = _cube(2, 2, {(0, 0, 0): F(1), (1, 1, 0): F(1)})
    birth = _cube(2, 2, {
        (0, 0, 0): F(-1, 4), (0, 0, 1): F(1, 4),
        (1, 1, 0): F(-3, 4), (1, 1, 1): F(3, 4),
    })
    cases.append(_case(
        "P05_first_order_support_birth", (F(1, 2), F(1, 2)),
        (ZERO, ZERO), initial, birth,
        (_constant(2, F(-1, 2)), ((F(-1), ZERO), (ZERO, ZERO))),
    ))
    second_order = _cube(2, 2, {(1, 1, 0): F(-1), (1, 1, 1): F(1)})
    cases.append(_case(
        "P06_second_order_support_birth", (F(1), ZERO),
        (F(-1), F(1)), initial, second_order,
        (_constant(2, F(-1, 2)), _constant(2, F(-1))), F(1, 2),
    ))
    cases.append(_case(
        "P07_duplicate_sensor_joint_law", (F(1),), (ZERO,),
        _cube(1, 2, {(0, 0, 0): F(1, 2), (0, 0, 1): F(1, 2)}),
        _cube(1, 2, {(0, 0, 0): F(-1, 8), (0, 0, 1): F(1, 8)}),
        (_constant(1, F(-1, 4)), _constant(1, F(-1))),
        ids=("sensor00", "sensor11"),
    ))
    full = _cube(4, 4, {
        (x, j, y): F(1, 16)
        for x in range(4) for j in range(4) for y in range(4)
    })
    full_direction = _cube(4, 4, {
        (x, j, y): (F(1, 64) if (j, y) == (0, 0) else F(-1, 64))
        for x in range(4) for j, y in ((0, 0), (3, 3))
    })
    full_critics = tuple(
        tuple(tuple(F(-((i + 2 * j + y) % 5)) for j in range(4))
              for i in range(4)) for y in range(4))
    cases.append(_case(
        "P08_full_shape", (F(1, 4),) * 4,
        (F(1, 16), F(-1, 16), F(1, 16), F(-1, 16)),
        full, full_direction, full_critics,
    ))
    return tuple(cases)


def _set_cube(cube, index, value):
    return tuple(tuple(tuple(value if (x, j, y) == index else old
                             for y, old in enumerate(column))
                       for j, column in enumerate(row))
                 for x, row in enumerate(cube))


def rejection_fixtures():
    positives = dict(positive_fixtures())
    base = positives["P03_joint_b_and_kernel"]
    cases = []

    def add(name, field, value, error):
        spec = dict(base)
        spec[field] = value
        cases.append((name, spec, error, 4096, False))

    add("R01_bool_not_fraction", "belief",
        (True, F(1, 2)), "FRACTION_TYPE")
    add("R02_mutable_belief", "belief",
        list(base["belief"]), "BELIEF_TUPLE")
    add("R03_state_count", "belief",
        (F(1, 5),) * 5, "STATE_COUNT")
    add("R04_duplicate_joint_id", "outcome_ids",
        ("same", "same"), "DUPLICATE_OUTCOME")
    add("R05_negative_belief", "belief",
        (F(-1, 4), F(5, 4)), "BELIEF_RANGE")
    add("R06_belief_mass", "belief",
        (F(1, 4), F(1, 4)), "BELIEF_NORMALIZATION")
    add("R07_negative_kernel", "kernel",
        _set_cube(base["kernel"], (0, 0, 0), F(-1, 4)), "KERNEL_RANGE")
    add("R08_kernel_mass", "kernel",
        _set_cube(base["kernel"], (0, 0, 0), F(1, 4)),
        "KERNEL_NORMALIZATION")
    add("R09_belief_tangent", "belief_direction",
        (F(1, 8), F(1, 8)), "BELIEF_TANGENT")
    add("R10_kernel_tangent", "kernel_direction",
        _set_cube(base["kernel_direction"], (0, 0, 0), ZERO),
        "KERNEL_TANGENT")
    add("R11_zero_radius", "feasible_radius", ZERO, "FEASIBLE_RADIUS")
    add("R12_belief_endpoint", "belief_direction",
        (F(-1), F(1)), "BELIEF_ENDPOINT")
    invalid_kernel_direction = _set_cube(
        base["kernel_direction"], (0, 0, 0), F(-1))
    invalid_kernel_direction = _set_cube(
        invalid_kernel_direction, (0, 1, 1), F(1))
    add("R13_kernel_endpoint", "kernel_direction",
        invalid_kernel_direction, "KERNEL_ENDPOINT")
    add("R14_critic_box", "critics",
        _set_cube(base["critics"], (0, 0, 0), F(1, 4)), "CRITIC_RANGE")
    add("R15_denominator_bits", "belief",
        (F(1, 1 << 64), F((1 << 64) - 1, 1 << 64)),
        "INPUT_BITS_OR_DENOMINATOR")
    malformed = list(base["kernel"])
    malformed[0] = (list(malformed[0][0]), malformed[0][1])
    add("R16_kernel_tuple_shape", "kernel",
        tuple(malformed), "KERNEL_SHAPE")
    cases.append((
        "R17_mid_second_branch_budget", dict(positives["P08_full_shape"]),
        "WORK_LIMIT", 1500, False,
    ))
    cases.append((
        "R18_preexpired_deadline", dict(base), "DEADLINE", 4096, True,
    ))
    return tuple(cases)
