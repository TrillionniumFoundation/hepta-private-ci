"""Fixed saved-byte decoding for the proposed signed12 LP.

No model, NumPy, optimizer, field materialization, or filesystem access.
Calling these functions is a new counted calculation; importing is not admission.
"""
import ast
import hashlib
import json
import time
from fractions import Fraction

INPUTS = {
    "domain": (771029, "3b075bc9b6d7465d97627c7b191fadef89410ae53649c31b41890a38df74c22e"),
    "truth": (189963, "d1a8c70a8602d5ca262b63b427494da912d712a6489dda40513ee9072948de66"),
    "joint": (73856, "d3cd33ec3d5aeb726b67a1b59d3289c70b98925156cb44878460880c31949358"),
}
JOINT_PAYLOAD_SHA256 = "e6807c20d377c5b8417056df2a90205b1be6e2219e8d7146f6c83d89b59c3b2d"
WRONG_IDS = (24220006,24220007,24220046,24220047,24220064,24220065,
             24220076,24220077,24220090,24220091,24220104,24220105,
             24220112,24220113,24220120,24220121,
             24420020,24420021,24420042,24420043,24420104,24420105)
TRUTH_INDICES = (26,27,42,43,56,57,64,65,68,69,70,71,84,85,88,89,
                 92,93,102,103,108,109,110,111,114,115,116,117,118,119)

def need(ok, code):
    if not ok:
        raise ValueError(code)

def _pairs(items):
    out = {}
    for k, v in items:
        need(k not in out, "DUPLICATE_JSON_KEY")
        out[k] = v
    return out

def _no_float(value):
    raise ValueError("NO_JSON_FLOAT_OR_NONFINITE")

def _meta_int(text):
    need(type(text) is str and 0 < len(text) <= 20, "JSON_METADATA_INT_BOUND")
    value = int(text)
    need(abs(value).bit_length() <= 64, "JSON_METADATA_INT64")
    return value

class Decoder:
    def __init__(self, deadline, guard):
        need(type(deadline) is float and callable(guard), "DECODER_CONTROL")
        self.deadline, self.guard, self.counts = deadline, guard, {}

    def mark(self, key, count=1):
        self.counts[key] = self.counts.get(key, 0) + count

    def due(self):
        self.guard()
        if time.monotonic() >= self.deadline:
            raise TimeoutError("SIGNED_INPUT_DEADLINE")

    def integer(self, text, positive=False):
        self.due()
        need(type(text) is str and 0 < len(text) <= 10000, "RATIONAL_INTEGER_TEXT_BOUND")
        negative = text.startswith("-")
        digits = text[1:] if negative else text
        need(digits and digits.isascii() and digits.isdecimal()
             and (len(digits) == 1 or digits[0] != "0")
             and not (negative and digits == "0"), "CANONICAL_ASCII_INTEGER")
        value = 0
        for begin in range(0, len(digits), 9):
            self.due()
            part = digits[begin:begin+9]
            value = value * 10**len(part) + int(part)
            need(value.bit_length() <= 32768, "INPUT_INTEGER_BIT_LIMIT")
        if negative:
            value = -value
        need(not positive or value > 0, "POSITIVE_DENOMINATOR")
        return value

    def q(self, obj):
        self.due()
        need(type(obj) is dict and set(obj) == {"numerator", "denominator"}, "RATIONAL_SCHEMA")
        n = self.integer(obj["numerator"])
        d = self.integer(obj["denominator"], True)
        value = Fraction(n, d)
        need(value.numerator == n and value.denominator == d, "REDUCED_RATIONAL_INPUT")
        self.mark("saved_rational_cells_decoded")
        return value

    def ieee64(self, word):
        self.due()
        need(type(word) is int and 0 <= word < 2**64, "F64_WORD")
        sign, exponent, fraction = word >> 63, (word >> 52) & 2047, word & ((1 << 52)-1)
        need(exponent != 2047, "FINITE_SAVED_JOINT_WORD")
        mantissa = fraction if exponent == 0 else (1 << 52) + fraction
        power = -1074 if exponent == 0 else exponent - 1075
        numerator = mantissa << power if power >= 0 else mantissa
        denominator = 1 if power >= 0 else 1 << (-power)
        value = Fraction(-numerator if sign else numerator, denominator)
        self.mark("saved_joint_F64_words_decoded")
        return value

def _joint(raw, decoder):
    need(raw[:6] == b"\x93NUMPY" and len(raw) >= 10, "NPY_MAGIC")
    version = tuple(raw[6:8])
    need(version in ((1,0), (2,0), (3,0)), "NPY_VERSION")
    nlen = 2 if version == (1,0) else 4
    hlen = int.from_bytes(raw[8:8+nlen], "little")
    off = 8+nlen+hlen
    need(0 < hlen <= 16384 and off <= len(raw) and off % 16 == 0, "NPY_HEADER_BOUND")
    header = raw[8+nlen:off]
    need(header.endswith(b"\n"), "NPY_HEADER_TERMINATOR")
    tree = ast.parse(header.decode("utf8" if version == (3,0) else "latin1").strip(), mode="eval")
    need(sum(1 for _ in ast.walk(tree)) <= 64 and type(tree.body) is ast.Dict, "SMALL_LITERAL_HEADER")
    keys = [ast.literal_eval(k) for k in tree.body.keys]
    need(len(keys) == 3 and len(set(keys)) == 3
         and set(keys) == {"descr", "fortran_order", "shape"}, "EXACT_NPY_KEYS")
    meta = ast.literal_eval(tree.body)
    need(meta["descr"] == "<f8" and meta["fortran_order"] is False
         and type(meta["shape"]) is tuple and meta["shape"] == (384,24)
         and all(type(x) is int for x in meta["shape"]), "JOINT_384_BY24_F64")
    payload = raw[off:]
    need(len(payload) == 73728 and hashlib.sha256(payload).hexdigest() == JOINT_PAYLOAD_SHA256,
         "ORIGINAL_JOINT_PAYLOAD_IDENTITY")
    decoder.mark("NPY_headers_checked")
    bound = Fraction(1) + Fraction(2, 10**12)
    values = []
    for row in range(384):
        words = tuple(int.from_bytes(payload[8*(24*row+j):8*(24*row+j+1)], "little")
                      for j in range(24))
        fields = tuple(decoder.ieee64(w) for w in words)
        need(all(0 < x <= bound for x in fields), "ORIGINAL_JOINT_POSITIVE_FEATURE_BOUND")
        values.append(fields)
    return tuple(values)

def decode(raw_inputs, deadline, guard):
    need(type(raw_inputs) is dict and set(raw_inputs) == set(INPUTS), "EXACT_THREE_SAVED_INPUTS")
    dec = Decoder(deadline, guard)
    for key, (size, digest) in INPUTS.items():
        dec.due()
        raw = raw_inputs[key]
        need(type(raw) is bytes and len(raw) == size
             and hashlib.sha256(raw).hexdigest() == digest, "SAVED_RAW_IDENTITY_" + key)
        dec.mark("complete_input_hashes_checked")
        dec.mark("complete_input_bytes_hashed", len(raw))
    docs = {}
    for key in ("domain", "truth"):
        docs[key] = json.loads(raw_inputs[key], object_pairs_hook=_pairs,
                              parse_int=_meta_int, parse_float=_no_float, parse_constant=_no_float)
        dec.mark("complete_saved_JSON_documents_parsed")
        dec.mark("complete_saved_JSON_bytes_parsed", len(raw_inputs[key]))
    d, truth = docs["domain"], docs["truth"]
    need(type(d) is dict and d.get("schema") == "hepta.primary12.domain.v1"
         and type(d.get("rows")) is list and len(d["rows"]) == 379, "ORIGINAL_379_DOMAIN")
    need(d["original_contract_rows"] == 367 and d["original_protected_rows"] == 354
         and d["finite_word_hull_rows"] == 12, "ORIGINAL_DOMAIN_COUNTS")
    rows, names = [], set()
    for item in d["rows"]:
        dec.due()
        need(type(item) is dict and set(item) == {"name","constant","coefficients","origin"},
             "ORIGINAL_ROW_SCHEMA")
        name, origin = item["name"], item["origin"]
        need(type(name) is str and 0 < len(name) <= 160 and name not in names
             and type(origin) is dict, "UNIQUE_ORIGINAL_NAME")
        names.add(name)
        need(type(item["coefficients"]) is list and len(item["coefficients"]) == 12,
             "ORIGINAL_12_COEFFICIENTS")
        rows.append({"name": name, "constant": dec.q(item["constant"]),
                     "coefficients": tuple(dec.q(x) for x in item["coefficients"]),
                     "origin": dict(origin)})
        dec.mark("original_domain_rows_decoded")
    a0 = tuple(dec.q(x) for x in d["a0"])
    costs = tuple(dec.q(x) for x in d["cost"])
    old_cost = dec.q(d["old_cost"])
    old_words = tuple(d["original_old24_words"])
    need(len(a0) == len(costs) == 12 and all(x >= 0 for x in a0)
         and all(x > 0 for x in costs) and 0 <= old_cost <= 4, "ORIGINAL_ANCHOR_AND_COSTS")
    need(len(old_words) == 48 and all(type(x) is int and 0 <= x < 2**32 for x in old_words),
         "ORIGINAL_FIXED_OLD48_WORDS")
    zero, one = Fraction(), Fraction(1)
    for j, row in enumerate(rows[:12]):
        need(row == {"name":"a_nonnegative_"+str(j), "constant":zero,
                     "coefficients":tuple(one if k == j else zero for k in range(12)),
                     "origin":{"kind":"NONNEGATIVE_PRIMARY_TYPE","coordinate":j}},
             "ORIGINAL_NONNEGATIVE_COORDINATES")
    need(rows[12] == {"name":"original_parent_budget", "constant":4-old_cost,
                      "coefficients":tuple(-x for x in costs),
                      "origin":{"kind":"ORIGINAL_PARENT_L1_BUDGET","budget":4}},
         "ORIGINAL_PARENT_BUDGET4")
    roles, ids, indices, by_id = {}, set(), set(), {}
    for oi, row in enumerate(rows[13:367], 13):
        origin = row["origin"]
        need(set(origin) == {"kind","row_id","original_index","role","sign"},
             "ORIGINAL_PROTECTION_ORIGIN")
        rid, index, sign, role = (origin["row_id"], origin["original_index"],
                                  origin["sign"], origin["role"])
        need(origin["kind"] == "ORIGINAL_PROTECTED_TRAIN_ROW"
             and type(rid) is int and 0 <= rid < 2**64 and rid not in ids
             and type(index) is int and 0 <= index < 384 and index not in indices
             and type(sign) is int and sign in (-1,1)
             and role in ("selected_static_truth","correct_static_old_sign","dynamic_old_sign")
             and row["name"] == "protected_"+str(rid), "ORIGINAL_PROTECTION_MAP")
        roles[role] = roles.get(role,0)+1
        ids.add(rid); indices.add(index); by_id[rid] = oi
    need(roles == {"selected_static_truth":8,"correct_static_old_sign":90,"dynamic_old_sign":256},
         "ORIGINAL_8_90_256_ROLES")
    need(len(set(WRONG_IDS)) == 22 and set(WRONG_IDS).issubset(ids)
         and all(rows[by_id[r]]["origin"]["role"] == "dynamic_old_sign" for r in WRONG_IDS),
         "EXACT_PREDECLARED_WRONG22_ONLY")
    retained = tuple(i for i in range(13,367) if rows[i]["origin"]["row_id"] not in WRONG_IDS)
    removed = tuple(i for i in range(13,367) if i not in set(retained))
    need(len(retained) == 332 and len(removed) == 22, "RETAINED332_REMOVED22")
    maximum = Fraction((2**24-1)*2**105)
    for j, row in enumerate(rows[367:379]):
        need(row == {"name":"finite_halfword_max_"+str(j), "constant":maximum,
                     "coefficients":tuple(-one if k == j else zero for k in range(12)),
                     "origin":{"kind":"FINITE_F32_HALFWORD_HULL","coordinate":j}},
             "ORIGINAL_FINITE_HALFWORD_BOUND")
    need(type(truth) is list and len(truth) == 30
         and tuple(r["original_index"] for r in truth) == TRUTH_INDICES, "SAME_THIRTY_TRUTH_ORDER")
    truth_rows = []
    for item in truth:
        index, rid, y = item["original_index"], item["row_id"], item["label"]
        need(type(index) is int and index in TRUTH_INDICES and type(rid) is int
             and rid == 24020000+index and type(y) is int and y in (-1,1),
             "ORIGINAL_UNPROTECTED_TRAIN_ID")
        need(type(item["linear"]) is list and len(item["linear"]) == 12,
             "TRUTH_LINEAR_DIMENSION")
        truth_rows.append({"row_id":rid, "original_index":index, "label":y,
                           "bias":dec.q(item["bias"]),
                           "linear":tuple(dec.q(x) for x in item["linear"])})
        dec.mark("original_unprotected_TRAIN_labels_used")
    need(indices.isdisjoint(TRUTH_INDICES) and indices | set(TRUTH_INDICES) == set(range(384)),
         "SAME354_PLUS30_ORIGINAL_PARTITION")
    qrows = _joint(raw_inputs["joint"], dec)
    dec.mark("decoder_returns")
    return {
        "schema":"hepta.train30.signed12.saved-inputs.v1",
        "domain_rows":tuple(rows), "truth_rows":tuple(truth_rows),
        "a0":a0, "costs":costs, "old_cost":old_cost, "old48_words":old_words,
        "joint_rows":qrows, "retained_original_indices":retained,
        "removed_original_indices":removed, "maximum_absolute_a":maximum,
        "original_role_counts":roles, "decoder_counts":dict(dec.counts),
        "raw_identities":{k:{"bytes":v[0],"sha256":v[1]} for k,v in INPUTS.items()},
        "old_feature_bias_and_margin_regeneration_performed":False,
        "original_label_audit_reused_not_recomputed":True,
        "new_TRAIN_labels_added":0, "actual_backend_qualified":False,
    }
