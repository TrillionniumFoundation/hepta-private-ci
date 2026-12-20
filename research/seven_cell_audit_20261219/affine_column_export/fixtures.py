"""Fixed algebraic cases and the original label-free checkpoint; no RNG."""

import itertools
import math

Q = 4096


def cases(LocalHead, np, inputs, require):
    def head(a, bias):
        return LocalHead(
            np.array(a, dtype=np.float64), np.array(bias, dtype=np.float64)
        )

    yield (
        "zero_columns",
        head([[0.0, 0.0], [0.0, 0.0]], [0.0, -0.0]),
        [1.0, 2.0],
        [(0.0, 0.0), (-1.0, -2.0), (-1.0, 2.0), (1.0, -2.0), (1.0, 2.0)],
    )
    yield (
        "scale_thresholds",
        head(
            [
                [
                    0.0,
                    1.0 / Q,
                    math.nextafter(1.0 / Q, math.inf),
                    0.5,
                    math.nextafter(0.5, math.inf),
                    4.0,
                ]
            ],
            [0.0] * 6,
        ),
        [1.0],
        [(-1.0,), (-0.5,), (0.0,), (0.5,), (1.0,)],
    )
    yield (
        "mixed_radii",
        head(
            [[0.1, -0.2, 0.3], [0.7, 0.4, -0.5], [-0.25, 0.125, 0.0625]],
            [0.1, -0.1, 0.01],
        ),
        [0.5, 3.0, 2.0],
        [
            (0.0, 0.0, 0.0),
            (-0.5, -3.0, -2.0),
            (0.5, 3.0, 2.0),
            (0.25, 1.0, -1.0),
            (-0.125, -2.0, 0.5),
        ],
    )
    positive = [1365.5 / Q, 1365.5 / Q, 1365.0 / Q]
    rows = list(itertools.product((-1.0, 1.0), repeat=3))
    rows += [(0.0,) * 3, (0.5 / Q,) * 3, (-0.5 / Q,) * 3]
    yield (
        "clip_ties_mirror",
        head([[a, -a] for a in positive], [0.0, 0.0]),
        [1.0] * 3,
        rows,
    )
    yield (
        "bias_ties_extremes",
        head([[0.0] * 4], [32767.25 / Q, -32768.5 / Q, 0.5 / Q, -0.5 / Q]),
        [1.0],
        [(-1.0,), (0.0,), (1.0,)],
    )
    tiny = float.fromhex("0x0.0000000000001p-1022")
    yield (
        "subnormal_radius",
        head([[1.0, -1.0]], [tiny, -tiny]),
        [tiny],
        [(-tiny,), (0.0,), (tiny,)],
    )
    small = float.fromhex("0x1.0p-1022")
    large = float.fromhex("0x1.fffffffffffffp+1023")
    yield (
        "small_radius_large_coefficient",
        head([[large]], [0.0]),
        [small],
        [(-small,), (-small / 2,), (0.0,), (small / 2,), (small,)],
    )
    yield (
        "many_outputs_narrow",
        head(
            [[(-1.0 if k % 2 else 1.0) / 8 for k in range(32)]],
            [(k % 3 - 1) / 2 for k in range(32)],
        ),
        [1.0],
        [(-1.0,), (-0.5,), (0.0,), (0.5,), (1.0,)],
    )
    a = [
        [(-1.0 if (i // 8 + k) % 2 else 1.0) / 128 for k in range(32)]
        for i in range(512)
    ]
    alignment = tuple(-1.0 if (i // 8) % 2 else 1.0 for i in range(512))
    yield (
        "maximum_supported",
        head(a, [(-1.0 if k % 2 else 1.0) / 4 for k in range(32)]),
        [1.0] * 512,
        [
            (1.0,) * 512,
            (-1.0,) * 512,
            alignment,
            tuple(-x for x in alignment),
            tuple((i % 5 - 2) / (2 * Q) for i in range(512)),
        ],
    )
    with np.load(
        inputs / "initial-mem-2026121941-rho0.npz", allow_pickle=False
    ) as data:
        require(
            set(data.files) == {"first", "bias"}, "original direct checkpoint fields"
        )
        require(
            data["first"].shape == (11, 2)
            and data["bias"].shape == (2,)
            and data["first"].dtype == np.dtype("float64")
            and data["bias"].dtype == np.dtype("float64"),
            "original checkpoint shape/dtype",
        )
        original = LocalHead(data["first"], data["bias"])
    rows = list(itertools.product((-1.0, 1.0), repeat=11)) + [(0.0,) * 11]
    for axis in range(11):
        for value in (-1.0, -0.5, 0.5, 1.0):
            row = [0.0] * 11
            row[axis] = value
            rows.append(tuple(row))
    yield "original_postwarmup", original, [1.0] * 11, rows
