"""Fixed algebraic diagnostic; no observations are constructed on import."""

import itertools
import struct


def rows(cost):
    """Generate all six-sign combinations after external source release."""
    for index, signs in enumerate(itertools.product((-1, 1), repeat=6)):
        eta, zeta, probe = signs[:2], signs[2:4], signs[4:]
        combined = [eta[k] + probe[k] for k in range(2)]
        true_z = [
            4096 * (6 * combined[0] - 8 * combined[1]),
            4096 * (8 * combined[0] + 6 * combined[1]),
        ]
        row = {
            "index": index,
            "H": [102400 * value for value in eta],
            "Z": [true_z[k] + 102400 * zeta[k] for k in range(2)],
            "T": 512,
            "U": [25 * value for value in combined],
            "probe_W": [25 * value for value in probe],
            "true_H": [0, 0],
            "true_Z": true_z,
            "eta_signs": list(eta),
            "zeta_signs": list(zeta),
            "probe_signs": list(probe),
        }
        cost["constructed_diagnostic_rows"] += 1
        cost["constructed_true_state_vectors"] += 1
        yield row


def check_true_relation(row, cost):
    """Check the noiseless grid relation without running a simulator."""
    zx, zy = row["true_Z"]
    ux, uy = row["U"]
    rx, ry = zx - 8192 * ux, zy - 8192 * uy
    if 65536 * rx != -512 * 256 * zx - 512 * 512 * zy:
        raise ValueError("true BE x relation")
    if 65536 * ry != -512 * 256 * zy + 512 * 512 * zx:
        raise ValueError("true BE y relation")
    cost["true_relation_rows_checked"] += 1


def pack_observations(saved_rows, instrument, cost):
    """Only observed H/Z and actual U enter either instrumented frame."""
    if instrument not in ("actual_U", "independent_probe"):
        raise ValueError("fixed two-instrument comparison")
    if len(saved_rows) != 64:
        raise ValueError("all 64 fixed rows required")
    output = bytearray()
    for index, row in enumerate(saved_rows):
        if row["index"] != index:
            raise ValueError("fixed row order")
        w = row["U"] if instrument == "actual_U" else row["probe_W"]
        output.extend(
            struct.pack("<iiiiHhhhh", *row["H"], *row["Z"], row["T"], *row["U"], *w)
        )
        cost["packed_native_rows"] += 1
    return bytes(output)


def expected_statistics(instrument):
    """Closed-form constants from the proof; no data-derived moment or fit."""
    if instrument == "independent_probe":
        values = (300, 400, 281600, 51200, 1250, 250000, 64000000, 128000000)
        coefficients = [256, 512]
    elif instrument == "actual_U":
        values = (600, 800, 723200, 102400, 2500, 1000000, 352000000, 640000000)
        coefficients = [352, 640]
    else:
        raise ValueError("fixed two-instrument comparison")
    a, b, c, e, q, d, nl, no = values
    return {
        "A": a * 2**36,
        "B": b * 2**36,
        "C": c * 2**36,
        "E": e * 2**36,
        "Q": q * 2**24,
        "D": d * 2**72,
        "N_lambda": nl * 2**72,
        "N_omega": no * 2**72,
    }, coefficients


def workspace():
    return struct.pack("<QHhI", 64, 64, 0, 1)
