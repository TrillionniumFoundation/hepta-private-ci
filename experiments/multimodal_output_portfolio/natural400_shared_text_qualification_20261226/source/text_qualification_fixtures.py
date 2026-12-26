"""Eight fixed synthetic groups. No bank, model, codec or target reader."""
from fractions import Fraction as Q

ROW_ORDER = (3, 0, 7, 2, 5, 1, 6, 4)
LABELS = (33, 126, 48, 65, 90, 97, 123, 64)
GROUP_NAMES = (
    "P01_full_rank_distinct_labels_and_layout",
    "P02_original_box_requires_common_scaling",
    "P03_non_dyadic_parameter_conversion",
    "P04_rank_deficient_but_labels_feasible",
    "P05_positive_real_margin_rounds_to_zero",
    "R06_arithmetic_and_result_bit_limits",
    "R07_retainer_exception_keeps_original_prefix",
    "R08_forged_witness_and_boolean_label",
)

def sign(row, column):
    return -1 if (row & column).bit_count() % 2 else 1

def words(scale_word):
    """Seven contrast features, nine zeros and the separately appended bias."""
    scale = float.fromhex(scale_word)
    if scale.hex() != scale_word:
        raise ValueError("Literal canonical fixture scale")
    zero = "0x0.0p+0"
    return tuple(tuple((scale if sign(row, k) > 0 else -scale).hex()
                       for k in range(1, 8)) + (zero,) * 9
                 for row in ROW_ORDER)

def regular_cases():
    return (
        {"name": GROUP_NAMES[0], "words": words("0x1.0000000000000p+0"),
         "labels": LABELS, "position": 0, "epsilon": Q(1), "alpha": Q(1)},
        {"name": GROUP_NAMES[1], "words": words("0x1.0000000000000p-6"),
         "labels": LABELS, "position": 62, "epsilon": Q(1, 64), "alpha": Q(1, 2)},
        {"name": GROUP_NAMES[2], "words": words("0x1.8000000000000p-1"),
         "labels": LABELS, "position": 17, "epsilon": Q(3, 4), "alpha": Q(1)},
    )

def singular_case():
    # Rank one, yet a shared constant-bias classifier for these labels exists.
    return {"words": tuple(("0x0.0p+0",) * 16 for _ in range(8)),
            "labels": (33,) * 8, "position": 4,
            "simple_feasible_bias_for_class33": Q(1)}

def underflow_witness():
    """Declared valid exact witness, not alleged output of exact_plan."""
    alpha = Q(1, 1 << 1074)
    columns = {label - 33: i for i, label in enumerate(LABELS)}
    matrix = []
    for k in range(17):
        row = []
        for c in range(94):
            if c not in columns or 7 <= k < 16:
                value = Q()
            elif k == 16:
                value = alpha / 8
            else:
                value = alpha * sign(ROW_ORDER[columns[c]], k + 1) / 8
            row.append(value)
        matrix.append(tuple(row))
    return {"status": "EXACT_REAL_PROPOSAL", "feature_words": words("0x1.0000000000000p+0"),
            "labels": LABELS, "position": 9, "matrix17x94": tuple(matrix), "alpha": alpha,
            "synthetic_manually_supplied_consumer_witness": True}
