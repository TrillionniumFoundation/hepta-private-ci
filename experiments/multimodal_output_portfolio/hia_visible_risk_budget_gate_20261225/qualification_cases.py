"""Fixed future matrices. Defining these functions performs no qualification."""
from gate_reference import (
    GENERAL_PROFILE, HALF_PROFILE, U32_MAX, exact_reference,
    fraction_verdict,
)

BAD_PROBABILITY_HALF = (
    0, 1, 511, 514, 1023, 1027, 1536, 1537,
    1538, 1539, 131072, 131328, 131329, 262144, 1 << 31, U32_MAX,
)
BAD_FEE_HALF = (0, 1, 2, 65535, 65536, 131072, 131074, U32_MAX)
BAD_PROBABILITY_GENERAL = (
    0, 1, 256, 511, 1023, 514, 1027, 131329,
    131585, 261632, 262143, 262144, 524800, 1 << 31, U32_MAX, 131372,
)
BAD_FEE_GENERAL = (0, 1, 2, 65535, 65536, 131072, 4294901760, 2147483648)


def fixed_arguments(profile):
    records = []
    if profile == HALF_PROFILE:
        for packed in (512, 513, 1024, 1025, 1026):
            for fee in (65537, 65538):
                for q0 in (0, 1, 1 << 31, U32_MAX):
                    for q1 in (0, 1, 1 << 31, U32_MAX):
                        for qp in (0, 1 << 31, U32_MAX):
                            records.append([packed, fee, q0, q1, qp])
        bad_p, bad_f = BAD_PROBABILITY_HALF, BAD_FEE_HALF
    elif profile == GENERAL_PROFILE:
        pairs = ((0, 1), (1, 1), (1, 2), (0, 256),
                 (256, 256), (1, 256), (255, 256), (127, 255))
        fees = ((1, 1), (2, 1), (1, 2), (65535, 65535), (65535, 1))
        budgets = (
            (0, 0, 0), (0, 1, 0), (1, 0, 0), (U32_MAX, U32_MAX, U32_MAX),
            (U32_MAX, 0, U32_MAX), (0, U32_MAX, U32_MAX), (U32_MAX, U32_MAX, 0),
            (1, 1, 1), (0, 0, U32_MAX), (1 << 31, 1 << 31, 1 << 31),
            (U32_MAX, 1, U32_MAX - 1), (1, U32_MAX, U32_MAX - 1),
        )
        for n, d in pairs:
            for fnum, fden in fees:
                for q0, q1, qp in budgets:
                    records.append([n + 512 * d, fnum + 65536 * fden, q0, q1, qp])
        bad_p, bad_f = BAD_PROBABILITY_GENERAL, BAD_FEE_GENERAL
    else:
        raise ValueError("Unknown profile")
    records.extend([packed, 65537, 0, 1, 1] for packed in bad_p)
    records.extend([1025, fee, 0, 1, 1] for fee in bad_f)
    if len(records) != 504 or len({tuple(x) for x in records}) != 504:
        raise ValueError("Frozen count or uniqueness differs")
    return tuple(records)


def host_refusals():
    good = [1025, 65537, 0, 1, 1]
    rows = []
    for index in range(5):
        for invalid in (-1, 1 << 32, True, 1.0):
            row = list(good)
            row[index] = invalid
            rows.append(row)
    rows.extend((tuple(good), good[:4], good + [0], "1025,65537,0,1,1"))
    if len(rows) != 24:
        raise ValueError("Frozen host refusal count differs")
    return tuple(rows)


def minimum_workload(emit):
    """Caller must persist each intent/return; no general executable workload."""
    if not callable(emit):
        raise TypeError("A retained event sink is required")
    cases = []
    for index, arguments in enumerate(fixed_arguments(HALF_PROFILE)):
        emit("reference_intent", index=index, arguments=arguments)
        expected = exact_reference(arguments, profile=HALF_PROFILE)
        emit("integer_reference_returned", index=index, record=expected)
        independent = fraction_verdict(arguments, profile=HALF_PROFILE)
        emit("fraction_reference_returned", index=index, return_word=independent)
        if (expected["return_word"] != 2 and
                not expected["products_below_2_to_56"]):
            raise ValueError("The proved integer bound failed")
        if independent != expected["return_word"]:
            raise ValueError("Integer and independent rational specifications disagree")
        cases.append({"function": "risk_budget_half", "arguments": arguments,
                      "expected": {"status": "returned",
                                   "values": [expected["return_word"]]}})
    return {"schema": "hepta.hia.agent.workload.v1", "warmup_iterations": 0,
            "repetitions": 1, "cases": cases}
