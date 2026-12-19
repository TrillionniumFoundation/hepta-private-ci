"""Fixed-schema lossless encoding of the joint prompt's complete primal audit."""
import base64
import hashlib
import json

WIRE_LIMIT, LOGICAL_LIMIT = 64 * 1024, 256 * 1024
SCHEMA = "hepta.joint-primal.compact.v2"
ORDER = "preorder nodes and preorder leaves; L/U use prepared exact bounds"


def need(ok, message):
    if not ok:
        raise ValueError(message)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def word(value, encode):
    if encode:
        need(type(value) is str and 0 < len(value) <= 768 and set(value) <= set("0123456789.")
             and value.count(".") <= 1, "canonical nonnegative decimal word")
        scale = len(value.split(".")[1]) if "." in value else 0
        numerator = int(value.replace(".", ""))
        raw = numerator.to_bytes(max(1, (numerator.bit_length() + 7) // 8), "big")
        packed = [scale, base64.b64encode(raw).decode("ascii")]
        return packed if len(canonical(packed)) < len(canonical(value)) else value
    if type(value) is str:
        return value
    need(type(value) is list and len(value) == 2 and type(value[0]) is int
         and 0 <= value[0] <= 384 and type(value[1]) is str, "exact decimal pair")
    raw = base64.b64decode(value[1], validate=True)
    need(0 < len(raw) <= 512, "bounded exact numerator")
    digits, scale = str(int.from_bytes(raw, "big")), value[0]
    digits = digits.zfill(scale + 1)
    return (digits[:-scale] + "." + digits[-scale:]).rstrip("0").rstrip(".") if scale else digits


def certificate(value, encode):
    if encode:
        pairs = []
        for name in ("leaf_mass", "internal_mass"):
            field = value[name]
            need(all(type(i) is int and type(j) is int and 0 <= i < 128 and j >= 0
                     for i, j in field["interior_word_indices"]), "bounded mass positions")
            pairs.extend([field["bounds"], [128*j+i for i, j in field["interior_word_indices"]]])
        return pairs + [value["objective_word_index"], value["complete_allocation_sha256"]]
    need(type(value) is list and len(value) == 6, "fixed certificate tuple")
    need(all(type(v) is int and 0 <= v < (1 << 22) for j in (1, 3) for v in value[j]),
         "bounded encoded mass index")
    result = {"objective_word_index": value[4], "complete_allocation_sha256": value[5]}
    for name, offset in (("leaf_mass", 0), ("internal_mass", 2)):
        result[name] = {"bounds": value[offset],
            "interior_word_indices": [[v % 128, v // 128] for v in value[offset + 1]]}
    return result


def tree(value, encode):
    if encode:
        need(value["order"] == ORDER, "fixed prepared-tree order")
        return [value["nodes"], value["leaves"], value["root_mass_word_indices"],
                value["constraint_sha256"], certificate(value["lower"], True),
                certificate(value["upper"], True)]
    need(type(value) is list and len(value) == 6, "fixed tree tuple")
    return dict(nodes=value[0], leaves=value[1], root_mass_word_indices=value[2],
                constraint_sha256=value[3], lower=certificate(value[4], False),
                upper=certificate(value[5], False), order=ORDER)


def transform(value, encode):
    result = dict(value)
    result["exact_words"] = [word(w, encode) for w in value["exact_words"]]
    for name in ("terminal_rows", "joint_children"):
        result[name] = [dict(row, tree=tree(row["tree"], encode)) for row in value[name]]
    result["outer_tree"] = tree(value["outer_tree"], encode)
    return result


def unpack(raw):
    need(type(raw) is bytes and len(raw) <= WIRE_LIMIT, "bounded compact prompt")
    item = json.loads(raw)
    need(type(item) is dict and set(item) == {"schema", "logical_bytes", "logical_sha256", "record"}
         and item["schema"] == SCHEMA and canonical(item) == raw, "canonical prompt envelope")
    need(type(item["logical_bytes"]) is int and 0 < item["logical_bytes"] <= LOGICAL_LIMIT,
         "bounded declared logical prompt")
    value = transform(item["record"], False)
    logical = canonical(value)
    need(len(logical) == item["logical_bytes"] and len(logical) <= LOGICAL_LIMIT
         and hashlib.sha256(logical).hexdigest() == item["logical_sha256"], "complete logical identity")
    return value


def pack(value):
    logical = canonical(value)
    need(0 < len(logical) <= LOGICAL_LIMIT, "bounded full logical prompt")
    raw = canonical({"schema": SCHEMA, "logical_bytes": len(logical),
        "logical_sha256": hashlib.sha256(logical).hexdigest(), "record": transform(value, True)})
    need(len(raw) <= WIRE_LIMIT, "compact prompt exceeds64KiB: logical=%d wire=%d words=%d sha=%s" %
         (len(logical), len(raw), value["exact_word_bytes"], hashlib.sha256(logical).hexdigest()))
    need(canonical(unpack(raw)) == logical, "every original primal and metadata field recovered")
    return raw
