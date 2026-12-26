"""A1 fixed wire encoding and custody checks, without learning arithmetic."""
import hashlib
import struct

Q = 1 << 24
N, D, P = 16, 12, 25
X_MAX = Q // 48
PHI_MAX = 174762
HEADER_WORDS = 24
ELIG_INPUT_MAGIC = b"HPLAEI01"
UPDATE_INPUT_MAGIC = b"HPLAUI01"
ELIG_OUTPUT_MAGIC = b"HPLAEO01"
UPDATE_OUTPUT_MAGIC = b"HPLAUO01"
ELIG_INPUT_WORDS = 265
ELIG_OUTPUT_WORDS = 217
UPDATE_INPUT_WORDS = 698
UPDATE_OUTPUT_WORDS = 74
RECORD_WORDS = 39
INVALID = 0xffffffff
CAPACITY = 0xfffffffe
MASK64 = (1 << 64) - 1
BINDING_DOMAIN = b"hepta.learn.a1.fixed16x12.v1\0"

def words(raw):
    if len(raw) % 8:
        raise ValueError("not a whole-word frame")
    return list(struct.unpack("<" + "Q" * (len(raw) // 8), raw))

def pack(values):
    if any(type(v) is not int or not -(1 << 63) <= v <= MASK64 for v in values):
        raise ValueError("word outside i64/u64 representation")
    return struct.pack("<" + "Q" * len(values), *(v & MASK64 for v in values))

def signed(word):
    return word if word < (1 << 63) else word - (1 << 64)

def digest_words(raw_digest):
    if len(raw_digest) != 32 or raw_digest == bytes(32):
        raise ValueError("nonzero SHA256-shaped identity required")
    return words(raw_digest)

def identity(label):
    return hashlib.sha256(label.encode("utf-8")).digest()

def bind_frame(values):
    if len(values) < HEADER_WORDS:
        raise ValueError("short frame")
    result = list(values)
    result[8:12] = [0] * 4
    result[8:12] = digest_words(hashlib.sha256(BINDING_DOMAIN + pack(result)).digest())
    return pack(result)

def verify_binding(raw):
    got = words(raw)
    if len(got) < HEADER_WORDS or raw != bind_frame(got):
        raise ValueError("input byte binding mismatch")

def header(magic, role, context, head, other):
    return [
        int.from_bytes(magic, "little"), 1, role, N, D, P, 24, 1,
        0, 0, 0, 0,
        *digest_words(context), *digest_words(head), *digest_words(other),
    ]

def integers_in(values, low, high):
    return all(type(v) is int and low <= v <= high for v in values)

def admit_head(query, key, theta):
    if len(query) != D or len(key) != D or len(theta) != P:
        raise ValueError("complete head shape")
    if not integers_in(query + key + theta[:24], -Q, Q):
        raise ValueError("head coefficient integer domain")
    if not integers_in(theta[24:], Q // 4, 3 * Q // 4):
        raise ValueError("bias integer domain")

def encode_eligibility(case):
    flat = [v for row in case["x"] for v in row]
    if len(case["x"]) != N or any(len(row) != D for row in case["x"]):
        raise ValueError("fixed 16x12 shape required")
    admit_head(case["query"], case["key"], case["theta"])
    if not integers_in(flat, -X_MAX, X_MAX):
        raise ValueError("source coordinate integer domain")
    parameters = case["query"] + case["key"] + case["theta"]
    if len(parameters) != 49:
        raise ValueError("head shape")
    # These bind artificial arrays. They do not grant production authority.
    head = hashlib.sha256(pack(parameters)).digest()
    source = hashlib.sha256(pack(flat)).digest()
    context = identity("A1-artificial-context:" + case["id"])
    result = bind_frame(header(ELIG_INPUT_MAGIC, 1, context, head, source) + parameters + flat)
    if len(result) != ELIG_INPUT_WORDS * 8:
        raise ValueError("eligibility size")
    return result

def decode_eligibility(raw_input, raw_output):
    verify_binding(raw_input)
    before, after = words(raw_input), words(raw_output)
    if len(after) != ELIG_OUTPUT_WORDS:
        raise ValueError("eligibility output size")
    if after[0] != int.from_bytes(ELIG_OUTPUT_MAGIC, "little") or after[1:24] != before[1:24]:
        raise ValueError("eligibility output/input binding")
    data = [signed(v) for v in after[24:]]
    return {"phi": data[:25], "query_rows": data[25:41],
            "key_rows": data[41:57], "weights": data[57:]}

def encode_update(case_id, theta, parent, records, *, query, key):
    if len(theta) != P or len(parent) != P or len(records) != N or len(query) != D or len(key) != D:
        raise ValueError("fixed update shape")
    admit_head(query, key, theta)
    admit_head(query, key, parent)
    context = identity("A1-update-context:" + case_id)
    head = hashlib.sha256(pack(query + key + theta)).digest()
    parent_id = hashlib.sha256(pack(query + key + parent)).digest()
    payload = list(theta) + list(parent)
    for index, record in enumerate(records):
        if len(record["phi"]) != P:
            raise ValueError("eligibility shape")
        if not integers_in(record["phi"][:24], -PHI_MAX, PHI_MAX) or record["phi"][24] != Q:
            raise ValueError("eligibility domain")
        if type(record["phi"][24]) is not int or not integers_in([record["score"]], 0, Q):
            raise ValueError("bias eligibility/score integer domain")
        if type(record["label"]) is not int or record["label"] not in (0, Q):
            raise ValueError("label domain")
        source_id = record.get("source_id", identity(f"{case_id}:source:{index}"))
        eligibility_id = record.get("eligibility_id", identity(f"{case_id}:eligibility:{index}"))
        payload += [*digest_words(source_id), *digest_words(eligibility_id),
                    *digest_words(head), record["score"], record["label"], *record["phi"]]
    raw = bind_frame(header(UPDATE_INPUT_MAGIC, 2, context, head, parent_id) + payload)
    if len(raw) != UPDATE_INPUT_WORDS * 8:
        raise ValueError("update size")
    return raw

def decode_update(raw_input, raw_output):
    verify_binding(raw_input)
    before, after = words(raw_input), words(raw_output)
    if len(after) != UPDATE_OUTPUT_WORDS:
        raise ValueError("update output size")
    if after[0] != int.from_bytes(UPDATE_OUTPUT_MAGIC, "little") or after[1:24] != before[1:24]:
        raise ValueError("update output/input binding")
    return {"theta": [signed(v) for v in after[24:49]],
            "gradient": [signed(v) for v in after[49:74]]}
