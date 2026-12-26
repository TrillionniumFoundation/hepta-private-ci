"""Fixed saved-result comparison only. Never calls a JS/Python projection or an oracle."""
import json
import re
from byte_inputs import require

HEX64 = re.compile(r"^[0-9a-f]{16}$")
DEC = re.compile(r"^(0|[1-9][0-9]*)$")
CORE_BLOB = "7731c5f071d09e0790e736f38504d6e1ee09573b"
FIXTURE_SHA = "9dfd11fada3ae6a82262a954c7aa0e4d732704a4d657657b90f7518aa72bb266"
NATIVE_ERRORS = {"score_bound": "ScoreBound", "nonfinite_score": "NonFinite",
                 "work_budget": "WorkBudget"}
WORK_FIELDS = ("limb_visits", "limb_limit", "additions", "negations", "comparisons",
               "shifts", "small_divisions", "hamilton_increments", "decode_returns")


def decode(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            require(key not in out, "duplicate_JSON_key")
            out[key] = value
        return out
    def constant(value):
        raise ValueError("nonfinite_JSON:" + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)


def gate(record, ok, name):
    record["checks_attempted"] += 1
    require(ok, name)
    record["checks_passed"] += 1


def wire_words(value):
    if (type(value) is not list or len(value) != 4 or
            not all(type(x) is str and HEX64.fullmatch(x) for x in value)):
        raise ValueError("four_canonical_u64_words")
    return [int(x, 16) for x in value]


def render_cases(cases):
    rows = []
    for case in cases:
        inp = case["input"]
        data = []
        for word in inp["words"]:
            raw = bytes.fromhex(word)[::-1]
            data.append("[" + ", ".join("0x%02x" % b for b in raw) + "]")
        error = case["expected"]["error"]
        rust_error = "None" if error is None else "Some(Reject::%s)" % NATIVE_ERRORS[error]
        limit = 0 if case["id"] == "C26_budget_prefix" else 8192
        rows.append('    Case { id: "%s", source_case: %d, bytes: [%s], words: [%s], '
                    'limb_limit: %d, expected_error: %s },' % (
            case["id"], int(case["id"][1:3]), ", ".join(data),
            ", ".join('"' + w + '"' for w in inp["words"]), limit, rust_error))
    return ("// Exact frozen C01..C23,C26 inputs; C24/C25 are outer-only, not representable here.\n"
            "// Source bit words are serialized as eight original little-endian bytes without F64 conversion.\n"
            "const CASES: [Case; 24] = [\n" + "\n".join(rows) + "\n];\n").encode()


def prepare(fixtures, original_input, saved, case_source, record):
    record.update(schema="hepta.q52-native.adapter-admission.v1", complete=False,
                  checks_attempted=0, checks_passed=0, typed=[], wire_rejected=[],
                  native_calls=0, JS_calls=0, reference_calls=0, first_error=None)
    try:
        gate(record, fixtures["schema"] == "hepta.exact-f64-simplex-q52.fixtures.v1"
             and fixtures["case_count"] == len(fixtures["cases"]) == 26, "original_26_fixture_table")
        gate(record, original_input["fixtures"] == fixtures and
             original_input["binding"]["Rust_blob"] == CORE_BLOB and
             original_input["binding"]["fixtures_sha256"] == FIXTURE_SHA and
             saved["binding"] == original_input["binding"], "original_execution_input_join")
        gate(record, saved["passed"] is True and saved["first_error"] is None
             and saved["candidate_started"] == saved["candidate_returned"] == 26
             and saved["checks"] == 275 and len(saved["records"]) == 26,
             "accepted_original_single_JS_result_only_read")
        typed = []
        for case, old in zip(fixtures["cases"], saved["records"]):
            gate(record, case["id"] == old["id"], "fixed_case_order")
            words = case["input"]["words"]
            try:
                wire_words(words)
            except ValueError as exc:
                gate(record, case["id"] in ("C24_shape", "C25_word_format")
