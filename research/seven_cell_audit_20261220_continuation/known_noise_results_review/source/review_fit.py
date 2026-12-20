"""Re-fold every retained observation; no producer or native imports."""

import hashlib
import json
import struct
from fractions import Fraction

from review_io import compact, read
from review_math import (
    be_step,
    bounded,
    count,
    decode_output,
    iv_physical,
    nearest,
    ols,
    require,
)

ARMS = (
    "ordinary_native_ls",
    "known_noise_host_correction",
    "instrument_u_host",
    "old_source",
    "zero_output",
)


def check_descriptor(model, ratios, prior):
    if ratios is None:
        require(
            model["disposition"] == "HOLD"
            and model["coefficients_q8"] == prior
            and model["clipped_coordinates"] == [False, False],
            "reported HOLD semantics",
        )
        return
    raw = [nearest(value) for value in ratios]
    clipped = bounded(*ratios)
    require(
        [Fraction(int(x), int(model["denominator"])) for x in model["numerators"]]
        == ratios
        and int(model["denominator"]) > 0
        and model["unclipped_q8"] == [str(value) for value in raw]
        and model["clipped_coordinates"]
        == [a != b for a, b in zip(raw, clipped, strict=True)]
        and model["disposition"] == ("unchanged" if clipped == prior else "candidate"),
        "unclipped estimate, boundary and disposition",
    )


def word(protocol, seed, role, episode, step, coordinate, cost):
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
    count(cost, "offline_hash_words")
    return int.from_bytes(hashlib.sha256(raw).digest()[:8], "little")


def check_inputs(protocol, seed, row, signs, cost):
    index = row["index"]
    for axis in range(2):
        require(
            row["H"][axis]
            == -16777216
            + word(protocol, seed, "train-input-h", 0, index, axis, cost) % 33554433,
            "declared H mapping",
        )
        require(
            row["U"][axis]
            == -4096
            + word(protocol, seed, "train-input-drive", 0, index, axis, cost) % 8193,
            "declared U mapping",
        )
    require(
        row["T"]
        == 64 + word(protocol, seed, "train-input-time", 0, index, 0, cost) % 449,
        "declared T mapping",
    )
    for key, suffix in (("H", "h"), ("Z", "z")):
        for axis, label in enumerate(("x", "y")):
            bit = (
                word(
                    protocol,
                    seed,
                    "train-noise-" + suffix + label,
                    0,
                    index,
                    axis,
                    cost,
                )
                % 2
            )
            require(
                signs[key][axis] == (-1 if bit == 0 else 1),
                "declared independent sign namespace",
            )


def review(root, protocol, seal, cost):
    models, native_ns, folded = {}, 0, 0
    for seed in protocol["seed_indices"]:
        folder = root / "fit" / ("seed-" + str(seed))
        clean = read(folder / "CLEAN_AND_SIGNS.json")
        require(
            clean["seed"] == seed and clean["namespace"] == protocol["namespace"],
            "saved shared training identity",
        )
        require(
            len(clean["clean_rows"]) == len(clean["signs"]) == 128,
            "shared training panel size",
        )
        for row_index, (row, signs) in enumerate(
            zip(clean["clean_rows"], clean["signs"], strict=True)
        ):
            require(row["index"] == row_index, "complete ordered training rows")
            check_inputs(protocol, seed, row, signs, cost)
            expected = be_step(
                row["H"],
                row["T"],
                row["U"],
                protocol["teacher_q8"],
                cost,
                "training_teacher_checks",
            )
            require(row["Z"] == expected, "saved training target physical oracle")
        journal = [
            json.loads(line)
            for line in (folder / "NATIVE_TRACE.jsonl").read_text().splitlines()
        ]
        require(len(journal) == 8, "four actual fit calls per seed")
        for index, amplitude in enumerate(protocol["amplitudes_q24"]):
            case = folder / ("A-" + str(amplitude))
            observations = read(case / "OBSERVATIONS.json")
            require(len(observations) == 128, "fixed fit rows")
            for raw, observed, signs in zip(
                clean["clean_rows"], observations, clean["signs"], strict=True
            ):
                require(
                    observed["T"] == raw["T"]
                    and observed["U"] == raw["U"]
                    and observed["index"] == raw["index"],
                    "same exact public drive, time and index",
                )
                for key in ("H", "Z"):
                    require(
                        all(s in (-1, 1) for s in signs[key])
                        and observed[key]
                        == [
                            x + amplitude * s
                            for x, s in zip(raw[key], signs[key], strict=True)
                        ],
                        "paired noise",
                    )
            denominator, nlam, nomega = ols(observations, cost)
            result = read(case / "NATIVE_RESULT.json")
            require(
                result["before"] == journal[2 * index]
                and result["after"] == journal[2 * index + 1],
                "original call journal",
            )
            before, after = result["before"], result["after"]
            require(before["guards_hex"] == after["guards_hex"], "raw LS canaries")
            require(
                before["call"] == after["call"] == index + 1
                and before["label"] == after["label"],
                "actual call identity",
            )
            before_raw = [bytes.fromhex(x) for x in before["buffers_hex"]]
            after_raw = [bytes.fromhex(x) for x in after["buffers_hex"]]
            packed = b"".join(
                struct.pack("<iiiiHhh", *x["H"], *x["Z"], x["T"], *x["U"])
                for x in observations
            )
            require(
                before_raw[0] == after_raw[0] == packed
                and before_raw[2]
                == after_raw[2]
                == struct.pack("<QHhI", 128, *protocol["source_q8"], 1),
                "native receives observations and fixed prior",
            )
            native_ns += after["native_ns"]
            if denominator == 0:
                require(
                    result["status"] == 0 and before_raw == after_raw,
                    "zero-write native HOLD",
                )
                ordinary = list(protocol["source_q8"])
            else:
                require(result["status"] == 80, "ordinary native success")
                ordinary, row_count, stats = decode_output(after_raw[1])
                require(
                    row_count == 128
                    and stats == (denominator, nlam, nomega)
                    and ordinary
                    == bounded(
                        Fraction(nlam, denominator), Fraction(nomega, denominator)
                    ),
                    "independent native wide output",
                )
                folded += 128
            values = read(case / "MODELS.json")
            require(set(values) == set(ARMS), "all five arms")
            sum_t = sum(x["T"] for x in observations)
            sum_t2 = sum(x["T"] ** 2 for x in observations)
            dc = denominator - 2 * amplitude**2 * sum_t2
            nlc = nlam + 131072 * amplitude**2 * sum_t
            corrected = (
                list(protocol["source_q8"])
                if denominator == 0 or dc <= 0
                else bounded(Fraction(nlc, dc), Fraction(nomega, dc))
            )
            terms = values["known_noise_host_correction"]["correction"]
            require(
                int(terms["sum_T"]) == sum_t
                and int(terms["sum_T2"]) == sum_t2
                and terms["amplitude_q24"] == amplitude,
                "known-noise terms",
            )
            if denominator:
                require(
                    int(terms["D_corrected"]) == dc
                    and int(terms["N_lambda_corrected"]) == nlc
                    and int(terms["N_omega_corrected"]) == nomega,
                    "corrected native statistics",
                )
            physical, moments = iv_physical(observations, cost)
            iv = (
                list(protocol["source_q8"])
                if physical is None
                else bounded(physical[0] * 256, physical[1] * 256)
            )
            expected = [ordinary, corrected, iv, protocol["source_q8"], None]
            for arm, theta in zip(ARMS, expected, strict=True):
                require(
                    values[arm]["coefficients_q8"] == theta,
                    "independent fixed arm coefficients",
                )
                if theta is not None:
                    require(
                        (case / (arm + ".bin")).read_bytes()
                        == struct.pack("<Hh", *theta),
                        "whole restored parameter bytes",
                    )
            require(
                all(
                    int(values["instrument_u_host"]["moments"][key]) == value
                    for key, value in moments.items()
                ),
                "IV physical-unit moments",
            )
            reported_moments = values["instrument_u_host"]["moments"]
            a, b, c, e = (moments[key] for key in ("A", "B", "C", "E"))
            energy = moments["instrument_energy"]
            expected_gain = (
                None
                if energy == 0
                else {
                    "numerator": str(moments["determinant"]),
                    "denominator": str(energy * energy),
                }
            )
            require(
                reported_moments["normalized_squared_gain"] == expected_gain
                and reported_moments["bit_lengths"]
                == {
                    key: abs(value).bit_length()
                    for key, value in {
                        **{k: moments[k] for k in ("A", "B", "C", "E", "determinant")},
                        "N_lambda": a * c - b * e,
                        "N_omega": b * c + a * e,
                    }.items()
                },
                "all weak-moment magnitudes and raw-unit gain",
            )
            if amplitude == 0:
                require(ordinary == corrected, "zero-noise identity")
            ratio_sets = [
                None
                if denominator == 0
                else [Fraction(nlam, denominator), Fraction(nomega, denominator)],
                None
                if denominator == 0 or dc <= 0
                else [Fraction(nlc, dc), Fraction(nomega, dc)],
                None if physical is None else [value * 256 for value in physical],
            ]
            for arm, ratios in zip(ARMS[:3], ratio_sets, strict=True):
                check_descriptor(values[arm], ratios, protocol["source_q8"])
            if denominator:
                require(
                    values["ordinary_native_ls"]["native_statistics"]
                    == result["candidate"],
                    "ordinary model uses actual native result",
                )
            models[(seed, amplitude)] = values
    require(len(models) == 32, "all cases")
    require(
        seal["fit_cost"]["native_fit_call_attempts"] == 32
        and seal["fit_cost"]["native_fit_returns"] == 32
        and seal["fit_cost"].get("native_fit_rows_accumulated", 0) == folded
        and seal["fit_cost"]["native_fit_ns"] == native_ns,
        "fit actual cost",
    )
    return models
