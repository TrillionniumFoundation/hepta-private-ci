"""Sixteen complete mutations, no truncation and no positive solver calls."""
from fractions import Fraction
import json
import dc_contract as K
import dc_registry as Registry


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                       allow_nan=False) + "\n").encode("ascii")


def parse(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            K.need(key not in out, "Unique full mutation JSON keys"); out[key] = value
        return out
    def reject(_):
        raise ValueError("No float in mutation original")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_float=reject, parse_constant=reject)


def replacement(original, path, operation):
    old = original
    for part in path: old = old[part]
    if operation == "old_discount": return {"q": ["4", "5"]}
    if operation == "zero": return {"q": ["0", "1"]}
    if operation == "compute_only": return {"q": ["1", "2000"]}
    if operation == "quarter": return {"q": ["1", "4"]}
    if operation == "refund": return 8
    if operation == "zero_law": return [{"q": ["0", "1"]} for _ in range(4)]
    if operation == "psi_for_q": return original["nodes"]["x0/root"]["seeds"]["centered_psi"]
    if operation == "double":
        K.need(type(old) is dict and set(old) == {"q"}, "Whole rational mutation")
        q = 2 * Fraction(int(old["q"][0]), int(old["q"][1]))
        return {"q": [str(q.numerator), str(q.denominator)]}
    if operation == "drop_last": return old[:-1]
    if operation == "unregistered": return "not_registered"
    raise ValueError("Unregistered mutation")


def replace_path(tree, path, value):
    if not path: return value
    head, rest = path[0], path[1:]
    out = dict(tree) if type(tree) is dict else list(tree)
    out[head] = replace_path(tree[head], rest, value)
    return out


def produce(read_raw, emit, guard):
    cache, rows = {}, []
    for name, route, base_name, path, operation in Registry.NEGATIVE_SPECS:
        guard(); raw = read_raw(base_name)
        raw_pin = K.pin(raw)
        if base_name not in cache:
            tree = parse(raw)
            K.need(encode(tree) == raw, "Canonical complete base")
            cache[base_name] = (raw_pin, tree)
        K.need(K.same(cache[base_name][0], raw_pin), "Every cache reuse rereads full original bytes")
        base = cache[base_name][1]
        value = replacement(base, path, operation)
        changed = encode(replace_path(base, path, value))
        K.need(changed != raw and len(changed) <= K.FILE_CAP, "Non-no-op full negative within file cap")
        filename = name + ".json"; emit(filename, changed)
        rows.append({"id": name, "route": route, "base": base_name, "base_pin": raw_pin,
                     "path": list(path), "operation": operation, "file": filename,
                     "pin": K.pin(changed), "full_original_mutation": True, "non_noop": True})
    result = {"schema": "ndu.q4.duration-compute-negative-index.v1", "cases": rows,
              "count": 16, "status": "CREATED_NOT_VERIFIED", "actual": None}
    emit("NEGATIVE_INDEX.json", encode(result))
    return result

