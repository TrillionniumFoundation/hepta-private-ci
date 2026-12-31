"""Deterministic full typed numeric API cases; expected results come only from Rust."""

import random

MIN, MAX = -(1 << 63), (1 << 63) - 1
SCALES = (1_000_000, 1 << 24, 1 << 32)


def consumer_cases():
    cases = []

    def add(name, values, source_profile=0, target_profile=2, **options):
        value = {"name": name, "values": values, "source_profile": source_profile,
                 "target_profile": target_profile}
        value.update(options)
        cases.append(value)

    boundaries = [MIN, MIN+1, -4_294_967_296, -1_000_001, -897, -896, -895,
                  -641, -640, -639, -257, -256, -255, -129, -128, -127,
                  -3, -2, -1, 0, 1, 2, 3, 127, 128, 129, 255, 256, 257,
                  639, 640, 641, 895, 896, 897, 1_000_001, 4_294_967_296, MAX-1, MAX]
    for source in range(3):
        for target in range(3):
            for raw in boundaries:
                add(f"scalar-{source}-{target}-{raw}", [raw], source, target,
                    source_shape=[], target_shape=[])
            add(f"vector-{source}-{target}", boundaries, source, target)
            add(f"registered-vector-{source}-{target}", boundaries, source, target, registered=True)
            for negative, limit in ((False, MAX), (True, 1 << 63)):
                edge = limit*SCALES[source]//SCALES[target]
                for delta in range(-4, 5):
                    magnitude = edge+delta
                    raw = -magnitude if negative else magnitude
                    if MIN <= raw <= MAX:
                        add(f"overflow-edge-{source}-{target}-{negative}-{delta}",
                            [raw], source, target)
            add(f"last-error-{source}-{target}", [0]*31+[MAX], source, target,
                target_min=-1, target_max=1)
            add(f"maximum-shape-{source}-{target}", [0]*4096, source, target,
                source_shape=[4, 4, 16, 16], target_shape=[4, 4, 16, 16])
    for count in (1, 2, 7, 32, 4096):
        add(f"maximum-width-identity-{count}", [MIN, MAX]*(count//2)+([MIN] if count%2 else []),
            2, 2)
    for unit in range(5):
        for label in ("known", "other", "unknown"):
            add(f"digest-unit-normalization-{unit}-{label}", [-3, 0, 3], 0, 1,
                source_unit=unit, target_unit=unit,
                source_normalization=label, target_normalization=label)
    for source_shape, target_shape in (([], []), ([1], [1]), ([1, 1], [1, 1]),
                                       ([1, 1, 1, 1], [1, 1, 1, 1])):
        add(f"digest-shape-{len(source_shape)}", [1], 0, 0,
            source_shape=source_shape, target_shape=target_shape)
    for lower, upper in ((MIN, MAX), (-1, 1), (0, 1), (1, 1)):
        add(f"digest-range-{lower}-{upper}", [1], 0, 0,
            source_min=lower, source_max=upper, target_min=lower, target_max=upper)
    invalid = [
        ("missing-source-normalization", {"source_normalization": "zero"}),
        ("missing-target-normalization", {"target_normalization": "zero"}),
        ("source-invalid-range", {"source_min": 2, "source_max": 1}),
        ("target-invalid-range", {"target_min": 2, "target_max": 1}),
        ("source-shape-zero", {"source_shape": [0]}),
        ("source-shape-count", {"source_shape": [4097]}),
        ("source-shape-rank", {"source_shape": [1]*5}),
        ("source-shape-product", {"source_shape": [(1 << 64)-1, 2]}),
        ("target-shape-zero", {"target_shape": [0]}),
        ("target-shape-rank", {"target_shape": [1]*5}),
        ("wrong-values-count", {"source_shape": [2]}),
        ("equal-product-distinct-shape", {"source_shape": [], "target_shape": [1]}),
        ("unit-mismatch", {"target_unit": 1}),
        ("normalization-mismatch", {"target_normalization": "other"}),
        ("source-range", {"source_min": 2}),
        ("target-range", {"target_min": -1, "target_max": 1}),
        ("registry-no-normalizations", {"registered": True, "registry_normalizations": []}),
        ("registry-no-source-profile", {"registered": True, "registry_profiles": [1, 2]}),
        ("registry-no-target-profile", {"registered": True, "registry_profiles": [0, 1]}),
        ("registry-source-unknown-normalization", {"registered": True,
                                                "source_normalization": "unknown"}),
        ("registry-target-unknown-normalization", {"registered": True,
                                                "target_normalization": "unknown"}),
    ]
    for name, options in invalid:
        add(name, [1], **options)
    collisions = [
        ("source-normalization-before-range", {"source_normalization": "zero",
                                              "source_min": 2, "source_max": 1}),
        ("source-range-before-shape", {"source_min": 2, "source_max": 1, "source_shape": [0]}),
        ("source-shape-before-target", {"source_shape": [0], "target_normalization": "zero"}),
        ("target-schema-before-values", {"source_shape": [2], "target_normalization": "zero"}),
        ("shape-before-unit", {"source_shape": [], "target_shape": [1], "target_unit": 1}),
        ("unit-before-normalization", {"target_unit": 1, "target_normalization": "other"}),
        ("normalization-before-source-range", {"target_normalization": "other", "source_min": 2}),
        ("registry-source-before-target-schema", {"registered": True, "registry_profiles": [1, 2],
                                                "target_normalization": "zero"}),
        ("registry-normalization-before-profile", {"registered": True, "registry_profiles": [],
                                                  "source_normalization": "unknown"}),
        ("registry-target-profile-before-mismatch", {"registered": True,
                                                    "registry_profiles": [0],
                                                    "target_normalization": "other"}),
        ("registry-target-normalization-before-profile", {"registered": True,
                                                         "registry_profiles": [0],
                                                         "target_normalization": "unknown"}),
    ]
    for name, options in collisions:
        add(name, [1], **options)
    add("first-target-range-before-later-overflow", [1, MAX], target_min=-1, target_max=1)
    add("first-overflow-before-later-target-range", [MAX, 1], target_min=-1, target_max=1)
    add("all-source-range-before-earlier-overflow", [MAX, -101], source_min=-100)
    add("empty-values-invalid-shape", [])
    add("empty-values-scalar-count-mismatch", [], source_shape=[], target_shape=[])
    rng = random.Random(0x4E554D455249435F5631)
    for source in range(3):
        for target in range(3):
            for index in range(160):
                count = rng.choice((1, 2, 3, 7, 16, 32))
                values = [rng.choice((rng.randint(MIN, MAX), rng.randint(-4096, 4096),
                                      rng.choice(boundaries))) for _ in range(count)]
                lower, upper = rng.choice(((MIN, MAX), (MIN, MAX), (-1, 1),
                                           (0, MAX), (MIN, -1), (-1_000_000, 1_000_000)))
                add(f"random-{source}-{target}-{index}", values, source, target,
                    target_min=lower, target_max=upper, registered=bool(index % 2))
    return cases
