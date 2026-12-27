"""Exact post-analysis of one saved nonzero fit. No teacher or policy execution.

Every Bellman check uses saved child values. Forward weights transport saved
local differences; they do not create a new rollout or a replacement teacher.
The caller supplies fully pinned JSON objects and owns every read/write/clock.
"""
from fractions import Fraction

Q24, Q32 = 1 << 24, 1 << 32
HISTORIES = ((), (0,), (1,), (0, 1), (1, 0))
OBJECTIVE = "hepta.english-pair.refine-y-recursive.v1"
NAMES = ("RECURSIVE_FIT_PROBLEM.json", "RECURSIVE_TEACHER.json",
         "RECURSIVE_ACTOR_AUDIT.json", "QUANTIZED_FIT_SCORES.json",
         "RECURSIVE_WORK.json", "RECURSIVE_TRAINED_BUNDLE.json", "SUMMARY.json")
INPUT_PINS = {
    "RECURSIVE_FIT_PROBLEM.json": {
        "bytes": 2262322,
        "sha256": "d22492089998922d03c0c198398e253a847e6b6787b129df46021b5f2a720379"
    },
    "RECURSIVE_TEACHER.json": {
        "bytes": 221069,
        "sha256": "0b5a6c61aa6cb05a7cc310066333afff10a17ccc550c592483e990b2b2b260c2"
    },
    "RECURSIVE_ACTOR_AUDIT.json": {
        "bytes": 92279,
        "sha256": "a8f6f4379d8a6e56b972bac152ca68413110b9c098d3b1bd49f46e51e4cc9fd7"
    },
    "QUANTIZED_FIT_SCORES.json": {
        "bytes": 112727,
        "sha256": "4d52b6770fc3a4c095d386a0ca25cadf330277b678a5ef1e40d2f38ef2d4ae4d"
    },
    "RECURSIVE_WORK.json": {
        "bytes": 18664,
        "sha256": "a3a7b73b5cb0f4fefb4ac9cee722c75fce1007a55c5b2fdf3b62007ae2429803"
    },
    "RECURSIVE_TRAINED_BUNDLE.json": {
        "bytes": 6699,
        "sha256": "8a66caaad87b9b1498f02de6d746c7d2c79618835146a0355b92a2f816af6565"
    },
    "SUMMARY.json": {
        "bytes": 1954,
        "sha256": "a17b4b8b173555070a0ab163ee6c22c5b8f6c45a209b71a06c7a44e5648bc311"
    }
}
CAPS = {"guards": 1000000, "rational_results": 250000, "rational_adds": 100000,
        "rational_subtracts": 100000, "rational_multiplies": 100000,
        "rational_divides": 10000, "rational_parses": 20000,
        "feature_words": 256000, "score_words": 1280, "target_slots": 896,
        "nodes": 320, "kernel_edges": 256, "saved_backup_checks": 4096,
        "selected_edges": 256, "transport_updates": 1536,
        "representation_classes": 320, "representation_action_slots": 1280,
        "clock_callbacks": 10000, "phi_checks": 10000, "secant_checks": 1024,
        "integer_string_parses": 40000}
BITS = 8192


def analyze_saved(records, state, tick):
    """One bounded deterministic analysis; no alternate data or policy argument."""
    if type(state) is not dict or state:
        raise ValueError("fresh caller-owned analysis state")
    state.update(schema="hepta.english384.saved-secant-analysis.v1",
        complete=False, first_error=None, phases={}, input_admission={},
        nodes={}, transports={}, representation={}, root=None,
        work={**{key: 0 for key in CAPS}, "max_bits": 0, "max_pre_reduction_bit_upper": 0, "phase": "admission",
              "completed_node_prefix": []},
        new_teacher_calls=0, new_fit_calls=0, new_actor_rollouts=0,
        new_encoder_forwards=0, new_head_calls=0, new_preference_steps=0,
        calibration_rows_read=0, test_rows_read=0, production_adopted=False,
        population_or_failure_law_claim=False, beats_original_cheap_baseline=None)
    w = state["work"]

    def charge(key, amount=1):
        if type(amount) is not int or amount < 0 or w[key] + amount > CAPS[key]:
            raise ValueError("cap:" + key)
        w[key] += amount

    def check(ok, rule):
        charge("guards")
        if not ok:
            raise ValueError(rule)

    def clock():
        charge("clock_callbacks")
        tick()

    def checked(x):
        charge("rational_results")
        check(type(x) is Fraction, "exact Fraction result")
        bits = max(abs(x.numerator).bit_length(), x.denominator.bit_length(), 1)
        w["max_bits"] = max(w["max_bits"], bits)
        check(bits <= BITS, "rational8192")
        if w["rational_results"] % 256 == 0:
            clock()
        return x

    def prebound(x, y, kind):
        xn, xd = abs(x.numerator).bit_length(), x.denominator.bit_length()
        yn, yd = abs(y.numerator).bit_length(), y.denominator.bit_length()
        if kind == "sum":
            bound = max(xn + yd, yn + xd) + 1
            bound = max(bound, xd + yd)
        elif kind == "product":
            bound = max(xn + yn, xd + yd)
        else:
            bound = max(xn + yd, xd + yn)
        w["max_pre_reduction_bit_upper"] = max(w["max_pre_reduction_bit_upper"], bound)
        check(bound <= 2 * BITS + 1, "bounded pre-reduction operands")

    def add(x, y):
        charge("rational_adds")
        prebound(x, y, "sum")
        return checked(x + y)

    def sub(x, y):
        charge("rational_subtracts")
        prebound(x, y, "sum")
        return checked(x - y)

    def mul(x, y):
        charge("rational_multiplies")
        prebound(x, y, "product")
        return checked(x * y)

    def div(x, y):
        charge("rational_divides")
        check(y != 0, "nonzero exact denominator")
        prebound(x, y, "quotient")
        return checked(x / y)

