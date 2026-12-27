"""Integer word assembly and explicit rational parsing of294 original Q literals."""
import hashlib
from fractions import Fraction
from io_support import need, parse_unique, bounded_gzip, NumberToken
from provenance_binding import bind_family_reference_model, bind_R3_hidden_fields


def u64(raw):
    need(type(raw) is bytes and len(raw) == 8, "one original64-bit word")
    return int.from_bytes(raw, "little")


def finite(word):
    return type(word) is int and 0 <= word < 1 << 64 and ((word >> 52) & 2047) != 2047


def lift32(word):
    need(type(word) is int and 0 <= word < 1 << 32, "one32-bit word")
    sign, e, f = (word >> 31) << 63, (word >> 23) & 255, word & ((1 << 23)-1)
    need(e != 255, "finite original F32")
    if e == 0:
        if f == 0:
            return sign
        k = f.bit_length()-1
        return sign | ((k+874) << 52) | ((f-(1 << k)) << (52-k))
    return sign | ((e+896) << 52) | (f << 29)


def shape(model):
    need(type(model) is dict and model.get("schema") == "joint-policy-v1"
         and model.get("head_dimensions") == [85,48,4] and model.get("public_dimensions") == 43
         and model.get("n_grid") == 31 and model.get("family") != "gru", "complete original Actor model schema")
    n = model["network"]
    need(set(n) == {"w1","b1","w2","b2"} and len(n["w1"]) == 48
         and all(type(r) is list and len(r) == 85 for r in n["w1"]) and len(n["b1"]) == 48
         and len(n["w2"]) == len(n["b2"]) == 4 and all(type(r) is list and len(r) == 48 for r in n["w2"]),
         "fixed4324-model shape")
    values = [v for r in n["w1"] for v in r] + n["b1"]
    values += [v for a in range(4) for v in n["w2"][a]+[n["b2"][a]]]
    need(len(values) == 4324 and all(type(v) in (int,NumberToken) for v in values),
         "all original model numbers retained as integer or original decimal lexeme")
    return n


def original_number(value, arithmetic, counters):
    need(type(value) in (int, NumberToken), "original JSON numeric token")
    text = str(value)
    need(len(text) <= 128, "bounded original decimal token")
    if "e" in text.lower():
        exponent = int(text.lower().split("e")[1])
        need(abs(exponent) <= 1024, "bounded original decimal exponent")
    exact = arithmetic.bounded(Fraction(text))
    counters["original_Q_decimal_rational_parses"] += 1
    counters["original_Q_decimal_token_characters"] += len(text)
    zero_sign = (1 << 63) if text.startswith("-") and exact == 0 else 0
    word = arithmetic.rounded(exact, zero_sign, "original_Q_decimal_to_RN64")
    counters["original_Q_literal_RN64_bindings"] += 1
    return word


def prepare_words(blobs, masks, arithmetic, counters):
    model = parse_unique(bounded_gzip(blobs["checkpoint"]))
    family = parse_unique(bounded_gzip(blobs["family_base_checkpoint"]))
    reference = parse_unique(bounded_gzip(blobs["reference_r3_checkpoint"]))
    for m in (model, family, reference):
        shape(m)
    base = {"model": model, "model_lexemes": parse_unique(bounded_gzip(blobs["checkpoint"]),
            preserve_all_number_lexemes=True), "gzip_sha256": hashlib.sha256(blobs["checkpoint"]).hexdigest()}
    family_binding = bind_family_reference_model(base, blobs["family_base_checkpoint"], counters)
    R3_binding = bind_R3_hidden_fields(base, blobs["reference_r3_checkpoint"], counters)
    q = tuple(u64(blobs["q147_lift"][j:j+8]) for j in range(0,1176,8))
    need(len(q) == 147 and all(finite(w) for w in q), "147 finite literal Q words")
    counters["raw_Q147_u64_reads"] += 147
    for role, m in (("q147_f32", model), ("family_base_q147_f32", family)):
        projected = []
        for a in range(3):
            for v in m["network"]["w2"][a] + [m["network"]["b2"][a]]:
                projected.append(original_number(v, arithmetic, counters))
        lifted = []
        for offset in range(0,588,4):
            word = int.from_bytes(blobs[role][offset:offset+4], "little")
            lifted.append(lift32(word))
            counters["original_F32_exact_lifts"] += 1
        need(projected == lifted, "all147 original JSON Q words equal fixed F32 lifts: " + role)
        if role == "q147_f32":
            need(tuple(lifted) == q, "all147 Q words equal preexisting complete lift artifact")
    need(counters["original_Q_literal_RN64_bindings"] == 294
         and counters["original_F32_exact_lifts"] == 294 and arithmetic.total == 294,
         "exact source-numeric binding count")
    rows = []
    need(len(masks) == 319, "full319 masks")
    for s in range(319):
        hidden = tuple(u64(blobs["H48"][s*384+j*8:s*384+(j+1)*8]) for j in range(48))
        fixed = tuple(u64(blobs["forward50"][s*400+a*8:s*400+(a+1)*8]) for a in (0,4,5))
        need(all(finite(w) for w in hidden+fixed) and fixed[0] == 0,
             "original finite H, frozen terminals, and positive-zero STOP")
        rows.append((hidden, fixed, masks[s]))
        counters["saved_H_u64_reads"] += 48
        counters["saved_fixed_score_u64_reads"] += 3
    return tuple(rows), q, {"family_binding": family_binding, "R3_binding": R3_binding,
        "Q147_F64_source_sha256": hashlib.sha256(blobs["q147_lift"]).hexdigest(),
        "H48_source_sha256": hashlib.sha256(blobs["H48"]).hexdigest(),
        "forward50_source_sha256": hashlib.sha256(blobs["forward50"]).hexdigest(),
        "unchanged_nonQ_comparison": "parsed structural equality with original numeric lexemes retained",
        "complete_raw_JSON_spelling_identity_claimed": False,
        "source_numeric_roundings": 294, "source_F32_integer_lifts": 294,
        "full4324_model_numeric_projection_repeated": False,
        "new_body_or_Belief_or_parameter_query": 0}
