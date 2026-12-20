"""Fixed input namespaces and independent physical Fraction teacher.

No calls, labels or formal samples are generated on import.
"""

import hashlib
from fractions import Fraction

from .study_io import bump, compact, require

SCALE = 1 << 24


def check_row(row):
    require(set(row) == {"H", "Z", "T", "U", "index"}, "observation schema")
    require(type(row["index"]) is int and 0 <= row["index"] < 512, "row index")
    require(type(row["T"]) is int and 0 <= row["T"] <= 512, "Q8 time")
    for key in ("H", "Z", "U"):
        value = row[key]
        require(
            type(value) is list
            and len(value) == 2
            and all(type(x) is int for x in value),
            "integer pair",
        )
        if key == "U":
            require(all(-4096 <= x <= 4096 for x in value), "Q12 drive")
        else:
            require(sum(x * x for x in value) <= (8 * SCALE) ** 2, "Q24 state ball")


def teacher_step(state, ticks, drive, coefficients, cost):
    bump(cost, "teacher_step_attempts")
    dt = Fraction(ticks, 256)
    lam, omega = (Fraction(x, 256) for x in coefficients)
    a, b = 1 + dt * lam, dt * omega
    rhs = [
        Fraction(h, SCALE) + dt * Fraction(u, 4096)
        for h, u in zip(state, drive, strict=True)
    ]
    denominator = a * a + b * b
    exact = (
        (a * rhs[0] - b * rhs[1]) / denominator,
        (b * rhs[0] + a * rhs[1]) / denominator,
    )
    rounded = [x * SCALE + Fraction(1, 2) for x in exact]
    result = [x.numerator // x.denominator for x in rounded]
    bump(cost, "teacher_step_completed")
    return result


def word(protocol, seed, role, episode, step, coordinate, cost):
    require(seed in protocol["seed_indices"], "fixed seed")
    allowed = (
        protocol["mapping"]["training_roles"] + protocol["mapping"]["evaluation_roles"]
    )
    require(role in allowed, "fixed role")
    raw = compact(
        {
            "namespace": protocol["namespace"],
            "seed": seed,
            "role": role,
            "episode": episode,
            "step": step,
            "coordinate": coordinate,
        }
    )
    bump(cost, "input_hash_words")
    return int.from_bytes(hashlib.sha256(raw).digest()[:8], "little")


def integer(protocol, seed, role, episode, step, coordinate, bounds, cost):
    low, high = bounds
    return low + word(protocol, seed, role, episode, step, coordinate, cost) % (
        high - low + 1
    )


def training(protocol, seed, cost):
    config, rows, signs = protocol["training"], [], []
    for index in range(config["triples_per_seed"]):

        def draw(role, coordinate, bounds, current_index=index):
            return integer(
                protocol, seed, role, 0, current_index, coordinate, bounds, cost
            )

        state = [
            draw("train-input-h", axis, config["h_coordinate_q24"]) for axis in range(2)
        ]
        ticks = draw("train-input-time", 0, config["time_q8"])
        drive = [
            draw("train-input-drive", axis, config["drive_coordinate_q12"])
            for axis in range(2)
        ]
        target = teacher_step(state, ticks, drive, protocol["teacher_q8"], cost)
        row = {"index": index, "H": state, "Z": target, "T": ticks, "U": drive}
        check_row(row)
        rows.append(row)
        noise = {}
        for key, suffix in (("H", "h"), ("Z", "z")):
            noise[key] = [
                -1
                if word(
                    protocol,
                    seed,
                    "train-noise-" + suffix + label,
                    0,
                    index,
                    axis,
                    cost,
                )
                % 2
                == 0
                else 1
                for axis, label in enumerate(("x", "y"))
            ]
        signs.append(noise)
    return {
        "seed": seed,
        "namespace": protocol["namespace"],
        "clean_rows": rows,
        "signs": signs,
    }


def noisy(clean, amplitude, cost):
    require(type(amplitude) is int and amplitude >= 0, "nonnegative amplitude")
    rows = []
    for row, signs in zip(clean["clean_rows"], clean["signs"], strict=True):
        observed = {"index": row["index"], "T": row["T"], "U": list(row["U"])}
        for key in ("H", "Z"):
            observed[key] = [
                x + amplitude * s for x, s in zip(row[key], signs[key], strict=True)
            ]
        check_row(observed)
        rows.append(observed)
        bump(cost, "noisy_observation_rows")
    return rows


def evaluation(protocol, seed, cost):
    config, observations, inputs = protocol["evaluation"], [], []
    for episode in range(config["episodes_per_seed"]):
        state = list(config["initial_q24"])
        for step in range(config["steps_per_episode"]):
            ticks = integer(
                protocol,
                seed,
                "evaluation-time",
                episode,
                step,
                0,
                protocol["training"]["time_q8"],
                cost,
            )
            drive = [
                integer(
                    protocol,
                    seed,
                    "evaluation-drive",
                    episode,
                    step,
                    axis,
                    protocol["training"]["drive_coordinate_q12"],
                    cost,
                )
                for axis in range(2)
            ]
            public = {"episode": episode, "step": step, "T": ticks, "U": drive}
            state = teacher_step(state, ticks, drive, protocol["teacher_q8"], cost)
            inputs.append(public)
            observations.append(dict(public, Z=list(state)))
    return {
        "seed": seed,
        "namespace": protocol["namespace"],
        "inputs": inputs,
        "observations": observations,
        "initial_q24": list(config["initial_q24"]),
    }
