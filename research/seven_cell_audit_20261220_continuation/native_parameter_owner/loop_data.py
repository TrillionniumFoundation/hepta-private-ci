"""Independent physical-unit teacher and fixed, disjoint input namespaces.

No data is generated on import. These targets are external host observations,
never the source component's predictions. Hash mapping is reproducible bounded
excitation for functional cases, without an ideal IID or generalization claim.
"""

import hashlib
from fractions import Fraction


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_row(row):
    require(
        type(row) is dict and set(row) == {"index", "H", "Z", "T", "U"},
        "teacher row schema",
    )
    require(type(row["index"]) is int and 0 <= row["index"] < 512, "row index")
    require(type(row["T"]) is int and 0 <= row["T"] <= 512, "Q8 time")
    for name in ("H", "Z", "U"):
        value = row[name]
        require(
            type(value) is list
            and len(value) == 2
            and all(type(x) is int for x in value),
            "two integer coordinates required",
        )
        if name == "U":
            require(all(-4096 <= x <= 4096 for x in value), "Q12 drive range")
        else:
            require(sum(x * x for x in value) <= (8 * 2**24) ** 2, "Q24 state ball")


def teacher_step(state, ticks, drive, coefficients):
    """Solve (I - dt*F)z=h+dt*u as Fractions, then round ties upward."""
    dt = Fraction(ticks, 256)
    damping, rotation = (Fraction(value, 256) for value in coefficients)
    a, b = 1 + dt * damping, dt * rotation
    rhs = [
        Fraction(h, 2**24) + dt * Fraction(u, 4096)
        for h, u in zip(state, drive, strict=True)
    ]
    determinant = a * a + b * b
    exact = (
        (a * rhs[0] - b * rhs[1]) / determinant,
        (b * rhs[0] + a * rhs[1]) / determinant,
    )
    rounded = [value * 2**24 + Fraction(1, 2) for value in exact]
    return [value.numerator // value.denominator for value in rounded]


def inputs(protocol, case, role, episode=0):
    """Inputs alone; serving does not generate unused state targets."""
    require(
        case in protocol["cases"] and role in protocol["data"]["roles"],
        "unknown data namespace",
    )
    require(type(episode) is int and episode >= 0, "episode index")
    count = {"train": 64, "evaluation": 16, "serve": 2}[role]
    require(episode < (8 if role == "evaluation" else 1), "fixed episode count")
    namespace = f"{protocol['namespace']}/{case}/{role}/{episode}"
    result = []
    for index in range(count):
        raw = hashlib.sha256(f"{namespace}/{index}".encode()).digest()
        ticks = 64 + int.from_bytes(raw[0:8], "little") % 449
        drive = [
            int.from_bytes(raw[offset : offset + 8], "little") % 8193 - 4096
            for offset in (8, 16)
        ]
        if role == "train" and protocol["cases"][case]["zero_training_time"]:
            ticks = 0
        result.append({"index": index, "T": ticks, "U": drive})
    return {"namespace": namespace, "rows": result}


def rows(protocol, case, role, episode=0):
    """One predeclared trajectory; never retry or select on generated outcomes."""
    require(role in ("train", "evaluation"), "no teacher labels for serving")
    sequence = inputs(protocol, case, role, episode)
    coefficients = protocol["cases"][case][
        "training_teacher" if role == "train" else "evaluation_teacher"
    ]
    result, state = [], [0, 0]
    for entry in sequence["rows"]:
        target = teacher_step(state, entry["T"], entry["U"], coefficients)
        row = dict(entry, H=state, Z=target)
        check_row(row)
        result.append(row)
        state = target
    return {
        "namespace": sequence["namespace"],
        "teacher_coefficients_q8": list(coefficients),
        "initial_state_q24": [0, 0],
        "rows": result,
    }


def events(trajectory, binding):
    """Native time-unit 256000 us makes one Q8 tick exactly 1000 us."""
    current = binding["start_us"]
    contract = binding["contract"]
    clock = [contract[key] for key in ("owner_id", "clock_domain", "boot_id")]
    result = []
    for index, row in enumerate(trajectory["rows"]):
        require(
            type(row) is dict
            and set(row) in ({"index", "T", "U"}, {"index", "H", "Z", "T", "U"}),
            "event input schema",
        )
        check_row(dict(row, H=row.get("H", [0, 0]), Z=row.get("Z", [0, 0])))
        require(row["index"] == index, "teacher row order")
        current += row["T"] * 1000
        result.append(
            {
                "operation": "observe",
                "event": {
                    "cursor": index,
                    "available_us": current,
                    "clock_identity": clock,
                    "values": [value / 4096 for value in row["U"]],
                },
            }
        )
    return result


def score(predictions, targets):
    require(len(predictions) == len(targets) and len(targets) > 0, "score dimensions")
    errors = [
        predicted - actual
        for prediction, target in zip(predictions, targets, strict=True)
        for predicted, actual in zip(prediction, target, strict=True)
    ]
    require(
        len(errors) == 2 * len(targets) and all(type(error) is int for error in errors),
        "integer two-coordinate score required",
    )
    total = sum(error * error for error in errors)
    return {
        "sse_q48": str(total),
        "coordinates": len(errors),
        "mse": float(Fraction(total, len(errors) * 2**48)),
        "max_abs_error_q24": max(map(abs, errors)),
    }


def decision(source_score, candidate_score, zero_score):
    if candidate_score is None:
        return {
            "accepted": False,
            "reason": "NoUpdate: no changed native coefficient candidate",
        }
    source, candidate, zero = (
        int(value["sse_q48"]) for value in (source_score, candidate_score, zero_score)
    )
    tests = {
        "strict_source_improvement": candidate < source,
        "quarter_sse_reduction": 4 * candidate <= 3 * source,
        "strict_zero_baseline_improvement": candidate < zero,
    }
    return {"accepted": all(tests.values()), "tests": tests}
