"""Mechanically encode old host-IV fields; never refit or recompute moments."""

import struct

from .migration_io import require


def integer(text):
    require(type(text) is str, "stored decimal string")
    value = int(text)
    require(str(value) == text, "canonical stored integer")
    return value


def candidate_bytes(model, coefficient_bytes, count, prior):
    coefficients = model["coefficients_q8"]
    require(
        type(coefficients) is list
        and len(coefficients) == 2
        and all(type(value) is int for value in coefficients)
        and 64 <= coefficients[0] <= 512
        and -768 <= coefficients[1] <= 768,
        "stored bounded coefficient pair",
    )
    require(
        struct.pack("<Hh", *coefficients) == coefficient_bytes,
        "old model JSON/bin agreement",
    )
    moments = model["moments"]
    statistics = {name: integer(moments[name]) for name in ("A", "B", "C", "E")}
    statistics.update(
        Q=integer(moments["instrument_energy"]), D=integer(moments["determinant"])
    )
    if model["disposition"] == "HOLD":
        require(statistics["D"] == 0 and coefficients == prior, "old HOLD keeps prior")
        return None, {
            "statistics": {name: str(value) for name, value in statistics.items()},
            "coefficients": coefficients,
            "return_status": 0,
        }
    require(
        model["disposition"] in ("candidate", "unchanged"), "old numeric disposition"
    )
    require(
        integer(model["denominator"]) == statistics["D"] > 0,
        "old determinant fields agree",
    )
    require(
        type(model["numerators"]) is list and len(model["numerators"]) == 2,
        "old numerators",
    )
    statistics.update(
        N_lambda=integer(model["numerators"][0]),
        N_omega=integer(model["numerators"][1]),
    )
    require(
        0 < statistics["Q"] <= 1 << 52 and statistics["D"] <= 1 << 133,
        "old unsigned bounds",
    )
    output = bytearray(240)
    struct.pack_into("<IIHhI", output, 0, 1, 1, *coefficients, count)
    for name, offset, bits in (
        ("A", 16, 67),
        ("B", 48, 67),
        ("C", 80, 75),
        ("E", 112, 75),
        ("N_lambda", 176, 142),
        ("N_omega", 208, 142),
    ):
        value = statistics[name]
        require(abs(value) < 1 << bits, "old signed bound: " + name)
        struct.pack_into("<q", output, offset, (value > 0) - (value < 0))
        output[offset + 8 : offset + 32] = abs(value).to_bytes(24, "little")
    struct.pack_into("<Q", output, 144, statistics["Q"])
    output[152:176] = statistics["D"].to_bytes(24, "little")
    return bytes(output), {
        "statistics": {name: str(value) for name, value in statistics.items()},
        "coefficients": coefficients,
        "return_status": 240,
    }


def observations_bytes(rows, count, cost):
    require(
        type(rows) is list and len(rows) == count, "complete original observation count"
    )
    output = bytearray()
    for index, row in enumerate(rows):
        require(
            type(row) is dict and set(row) == {"H", "Z", "T", "U", "index"},
            "observation fields",
        )
        require(
            type(row["index"]) is int and row["index"] == index, "original row order"
        )
        require(type(row["T"]) is int and 0 <= row["T"] <= 512, "original time range")
        for key, limit in (("H", 1 << 27), ("Z", 1 << 27), ("U", 4096)):
            values = row[key]
            require(
                type(values) is list
                and len(values) == 2
                and all(
                    type(value) is int and -limit <= value <= limit for value in values
                ),
                "original coordinate range",
            )
            if key != "U":
                require(
                    values[0] * values[0] + values[1] * values[1] <= 1 << 54,
                    "original state ball",
                )
        # W=U is the original study's fixed external-drive instrument specialization.
        output.extend(
            struct.pack(
                "<iiiiHhhhh", *row["H"], *row["Z"], row["T"], *row["U"], *row["U"]
            )
        )
        cost["observation_rows_packed"] += 1
    return bytes(output)
