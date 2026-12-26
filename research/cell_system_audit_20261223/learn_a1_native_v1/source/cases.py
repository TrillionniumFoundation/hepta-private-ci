"""Fixed artificial qualification cases. No public task data or seed search."""
import copy
import hashlib
from wire import Q, N, D, X_MAX, PHI_MAX, identity, words, pack

ELIGIBILITY_IDS = (
    "zero", "positive_box", "negative_box", "alternating_columns",
    "alternating_rows", "checkerboard", "first_impulse", "last_impulse",
    "tie_positive_even", "tie_positive_odd", "tie_negative_even", "tie_negative_odd",
    "mixed_positive_odd", "mixed_negative_odd",
    "pattern_0", "pattern_1", "pattern_2", "pattern_3",
    "pattern_4", "pattern_5", "pattern_6", "pattern_7",
)
UPDATE_IDS = (
    "zero_gradient", "bias_clip_low", "bias_clip_high",
    "vector_clip_high", "vector_clip_low", "regularizer_positive", "regularizer_negative",
    "projection_pos_even", "projection_pos_odd",
    "projection_neg_even", "projection_neg_odd",
    "product_ties", "batch_ties", "regularizer_ties", "actual_chain",
)
HEADER_BAD_FIELDS = ("magic", "version", "role", "rows", "width", "parameters", "fraction_bits", "profile")

def eligibility_cases():
    result = []
    for name in ELIGIBILITY_IDS:
        x = [[0] * D for _ in range(N)]
        query = [Q // 2 if j % 2 == 0 else -Q // 2 for j in range(D)]
        key = [-a for a in query]
        theta = [0] * 24 + [Q // 2]
        if name in ("positive_box", "negative_box"):
            sign = 1 if name == "positive_box" else -1
            x = [[sign * X_MAX] * D for _ in range(N)]
            query, key = [Q] * D, [Q] * D
            theta = [Q] * 24 + [3 * Q // 4 if sign > 0 else Q // 4]
        elif name in ("alternating_columns", "alternating_rows", "checkerboard"):
            x = [[X_MAX * (1 if
                  ((j if name == "alternating_columns" else i if name == "alternating_rows" else i + j) % 2 == 0)
                  else -1) for j in range(D)] for i in range(N)]
            theta = [Q if j % 2 else -Q for j in range(24)] + [Q // 2]
        elif name in ("first_impulse", "last_impulse"):
            x[0 if name == "first_impulse" else 15][0] = X_MAX
            theta = [Q] + [0] * 23 + [Q // 2]
        elif name.startswith("tie_"):
            value = {"tie_positive_even": 1, "tie_positive_odd": 3,
                     "tie_negative_even": -1, "tie_negative_odd": -3}[name]
            x = [[value] + [0] * 11 for _ in range(N)]
            query, key = [Q // 2] + [0] * 11, [Q // 2] + [0] * 11
        elif name.startswith("mixed_"):
            value = 3 if name == "mixed_positive_odd" else -3
            x = [[value] + [0] * 11 for _ in range(N)]
            query, key = [0] * D, [0] * D
            theta = [Q] + [0] * 23 + [Q // 2]
        elif name.startswith("pattern_"):
            number = int(name.rsplit("_", 1)[1])
            x = [[((i + 1) * (j + 3) * 7919 + number * 104729) % (2 * X_MAX + 1) - X_MAX
                  for j in range(D)] for i in range(N)]
            theta = [((j + 1) * 104729 + number * 524287) % (2 * Q + 1) - Q
                     for j in range(24)] + [Q // 2]
        result.append({"id": name, "x": x, "query": query, "key": key, "theta": theta})
    return result

def update_cases(chain):
    """chain contains the actual Reader score and actual native eligibility."""
    source_cases = {case["id"]: case for case in eligibility_cases()}
    result = []
    for name in UPDATE_IDS:
        theta = [0] * 24 + [Q // 2]
        phi = [0] * 24 + [Q]
        score, label = 0, 0
        source_case = copy.deepcopy(source_cases["pattern_0"])
        parent = None
        if name == "bias_clip_low":
            theta[-1], score = Q // 4, Q
        elif name == "bias_clip_high":
            theta[-1], label = 3 * Q // 4, Q
        elif name == "vector_clip_high":
            theta[:24], phi[:24], score = [Q] * 24, [-PHI_MAX] * 24, Q
        elif name == "vector_clip_low":
            theta[:24], phi[:24], score = [-Q] * 24, [PHI_MAX] * 24, Q
        elif name in ("regularizer_positive", "regularizer_negative"):
            sign = 1 if name == "regularizer_positive" else -1
            theta = [sign * Q] * 24 + [3 * Q // 4 if sign > 0 else Q // 4]
            parent = [-sign * Q] * 24 + [Q // 4 if sign > 0 else 3 * Q // 4]
        elif name.startswith("projection_"):
            theta[-1] += int(name.endswith("_odd"))
            if "_pos_" in name:
                score = 1
            else:
                score, label = Q - 1, Q
        elif name == "product_ties":
            phi[:24], score = [1, 3, -1, -3] * 6, Q // 2
        elif name == "batch_ties":
            phi[:24], score = [1, 3, -1, -3] * 6, Q
        elif name == "regularizer_ties":
            parent = [-512, -1536, 512, 1536] * 6 + [Q // 2]
        elif name == "actual_chain":
            source_case = copy.deepcopy(source_cases["mixed_positive_odd"])
            theta = list(source_case["theta"])
            phi = list(chain["eligibility"]["phi"])
            score, label = chain["score"], Q
        parent = list(theta) if parent is None else parent
        records = [{"score": score, "label": label, "phi": list(phi)} for _ in range(N)]
        if name == "batch_ties":
            for record in records[8:]:
                record["score"] = 0
        provenance = "ABI_SYNTHETIC_RECORDS"
        if name == "actual_chain":
            provenance = "ACTUAL_READER_AND_NATIVE_ELIGIBILITY"
            raw_words = words(chain["input"])
            actual_head = hashlib.sha256(pack(source_case["query"] + source_case["key"] + theta)).digest()
            if pack(raw_words[16:20]) != actual_head:
                raise ValueError("chain head identity")
            for record in records:
                record["source_id"] = pack(raw_words[20:24])
                record["eligibility_id"] = hashlib.sha256(chain["output"]).digest()
        source_case["theta"] = list(theta)
        source_case["id"] = name + ":reader"
        result.append({
            "id": name, "theta": theta, "parent": parent,
            "query": list(source_case["query"]), "key": list(source_case["key"]),
            "records": records, "reader_case": source_case, "provenance": provenance,
        })
    return result

def rejection_cases(role, base):
    """Direct ABI rejection tests deliberately bypass host binding preflight."""
    from wire import ELIG_OUTPUT_WORDS, UPDATE_OUTPUT_WORDS, INVALID, CAPACITY
    output_bytes = (ELIG_OUTPUT_WORDS if role == 1 else UPDATE_OUTPUT_WORDS) * 8
    result = []
    def add(name, raw=base, output_length=output_bytes, work_length=0, expected=INVALID):
        result.append({"id": name, "input": raw, "output_length": output_length,
                       "work_length": work_length, "expected_status": expected})
    def mutate(name, index, value, count=1):
        values = words(base)
        values[index:index + count] = [value] * count
        add(name, pack(values))
    add("source_short", base[:-1])
    add("source_long", base + b"\0")
    add("source_empty", b"")
    add("output_short", output_length=output_bytes - 1, expected=CAPACITY)
    add("output_empty", output_length=0, expected=CAPACITY)
    add("workspace_nonempty", work_length=1)
    for index, (name, value) in enumerate(zip(
        HEADER_BAD_FIELDS, (0, 2, 3, 15, 11, 24, 23, 0), strict=True
    )):
        mutate("header_" + name, index, value)
    for first in (8, 12, 16, 20):
        mutate("zero_identity_" + str(first), first, 0, 4)
    if role == 1:
        for name, first in (("query", 24), ("key", 36), ("value", 48), ("local", 60)):
            mutate(name + "_high", first, Q + 1)
            mutate(name + "_low", first, -Q - 1)
        mutate("bias_low", 72, Q // 4 - 1)
        mutate("bias_high", 72, 3 * Q // 4 + 1)
        for name, first in (("source_first", 73), ("source_last", 264)):
            mutate(name + "_high", first, X_MAX + 1)
            mutate(name + "_low", first, -X_MAX - 1)
    elif role == 2:
        for name, first in (("theta", 24), ("parent", 49)):
            mutate(name + "_high", first, Q + 1)
            mutate(name + "_low", first, -Q - 1)
            mutate(name + "_bias_low", first + 24, Q // 4 - 1)
            mutate(name + "_bias_high", first + 24, 3 * Q // 4 + 1)
        mutate("score_low", 74 + 12, -1)
        mutate("score_high", 74 + 12, Q + 1)
        mutate("label_nongrid", 74 + 13, 1)
        mutate("phi_high", 74 + 14, PHI_MAX + 1)
        mutate("phi_low", 74 + 14, -PHI_MAX - 1)
        mutate("phi_bias", 74 + 38, Q - 1)
        mutate("last_score", 74 + 15 * 39 + 12, Q + 1)
        mutate("record_head_mismatch", 74 + 8, words(base)[16] ^ 1)
        mutate("record_zero_source", 74, 0, 4)
        mutate("record_zero_eligibility", 74 + 4, 0, 4)
    else:
        raise ValueError("unknown role")
    return result

def planned_rejection_ids(role):
    common = [
        "source_short", "source_long", "source_empty", "output_short", "output_empty",
        "workspace_nonempty",
        *("header_" + item for item in HEADER_BAD_FIELDS),
        *("zero_identity_" + str(item) for item in (8, 12, 16, 20)),
    ]
    if role == 1:
        return common + [
            *(name + suffix for name in ("query", "key", "value", "local")
              for suffix in ("_high", "_low")),
            "bias_low", "bias_high", "source_first_high", "source_first_low",
            "source_last_high", "source_last_low",
        ]
    if role == 2:
        return common + [
            *(name + suffix for name in ("theta", "parent")
              for suffix in ("_high", "_low", "_bias_low", "_bias_high")),
            "score_low", "score_high", "label_nongrid", "phi_high", "phi_low",
            "phi_bias", "last_score", "record_head_mismatch", "record_zero_source",
            "record_zero_eligibility",
        ]
    raise ValueError("unknown role")
