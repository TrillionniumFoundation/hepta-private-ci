"""Fixed synthetic integer fixtures; no model, RNG, old data or codec calls."""
from fractions import Fraction as F

MU = 1.0 / 8.0
SIGMA = 3.0 / 8.0
H = (2.0 ** -12, 2.0 ** -13)
ATOL, RTOL = 2e-8, 2e-5
MASS_TOLERANCE = 2e-13


def numeric(reference, label, mode, values, target, missing, index, codes, other):
    q = reference.numeric(mode, values, target, label + ":baseline", baseline=True)
    qualities = list(other)
    qualities.insert(mode, q)
    return {"qualities": tuple(qualities), "mode": mode, "values": tuple(values),
            "target": tuple(target), "missing": tuple(missing),
            "index": index, "codes": tuple(codes)}


def text(reference, label, values, target, missing, index, codes):
    q = reference.text(tuple(values), tuple(target), label + ":baseline")
    return {"qualities": (q, F(1), F(1), F(1)), "values": tuple(values),
            "target": tuple(target), "missing": tuple(missing),
            "index": index, "codes": tuple(codes)}


def build(reference):
    result = {}
    target = tuple((19 * i + 7) % 256 for i in range(3072))
    values = list(target)
    values[17], values[18], values[41] = 128, 99, 0
    result["P01"] = numeric(reference, "P01", 1, tuple(values), target,
        (17, 18, 41), 17, (0, 1, 127, 254, 255), (F(3, 4), F(1, 2), F(7, 8)))

    target = [0] * 16000
    target[3], target[7] = -32768, 1234
    values = list(target)
    values[3], values[7] = -32767, -2345
    result["P02"] = numeric(reference, "P02", 2, tuple(values), tuple(target),
        (3, 7), 3, (-32767, -32766, 32766, 32767), (F(1), F(1), F(1)))

    target = tuple((13 * i + 5) % 256 for i in range(12288))
    values = list(target)
    values[0], values[-1] = 200, 17
    result["P03"] = numeric(reference, "P03", 3, tuple(values), target,
        (0, 12287), 12287, (0, 1, 127, 254, 255), (F(3, 4), F(7, 8), F(1)))

    target = (0,) * 3072
    result["P04"] = numeric(reference, "P04", 1, (2,) + target[1:], target,
        (0,), 0, (0, 1, 2), (1 - F(1, 3072 * 255**2), F(1), F(1)))
    result["P05"] = text(reference, "P05", (97, 98, 99), (98, 99, 97),
                         (0, 1, 2), 1, (97, 98, 99))
    result["P06"] = text(reference, "P06", (195, 169, 97), (195, 169, 98),
                         (2,), 2, (33, 97, 98))
    result["P07"] = numeric(reference, "P07", 1, target, target,
        (0,), 0, (0, 1, 127, 128, 254, 255), (F(1), F(1), F(1)))
    audio_zero = (0,) * 16000
    result["P08"] = numeric(reference, "P08", 2, audio_zero, audio_zero,
        (0,), 0, (-32767, -32766, -1, 0, 1, 32766, 32767), (F(1), F(1), F(1)))
    result["P09"] = text(reference, "P09", (65, 65, 65), (65, 65, 65),
                         (1,), 1, (33, 70, 71))

    values = (128,) + target[1:]
    atom_b = (255,) + target[1:]
    result["P10_A"] = numeric(reference, "P10_A", 1, values, target,
        (0,), 0, (0, 1, 255), (F(1), F(1), F(1)))
    result["P10_B"] = numeric(reference, "P10_B", 1, values, atom_b,
        (0,), 0, (0, 1, 255), (F(1, 2), F(3, 4), F(1)))

    result["G_IMAGE_A"] = numeric(reference, "G_IMAGE_A", 1, values, target,
        (0,), 0, tuple(range(256)), (F(1), F(1), F(1)))
    result["G_IMAGE_B"] = numeric(reference, "G_IMAGE_B", 1, values, atom_b,
        (0,), 0, tuple(range(256)), (F(1, 2), F(3, 4), F(1)))
    result["G_TEXT_A"] = text(reference, "G_TEXT_A", (65, 65, 65), (65, 70, 65),
        (1,), 1, (33, 70, 71))
    result["G_TEXT_B"] = text(reference, "G_TEXT_B", (65, 65, 65), (65, 71, 65),
        (1,), 1, (33, 70, 71))
    return result


def antithetic_other_logits():
    means, offsets = [F(-1)] * 94, [F()] * 94
    means[0] = F(1, 8)  # Selected char33; excluded from the other-logit maximum.
    means[70 - 33], offsets[70 - 33] = F(1, 4), F(1, 2)
    means[71 - 33], offsets[71 - 33] = F(), F(-1, 2)
    rows = []
    for sign in (1, -1):
        logits = tuple(mean + sign * offset for mean, offset in zip(means, offsets))
        other = max(range(1, 94), key=lambda index: logits[index])
        rows.append({"sign": sign, "logits_exact": logits, "winner": 33 + other,
                     "threshold": logits[other]})
    return tuple(rows)
