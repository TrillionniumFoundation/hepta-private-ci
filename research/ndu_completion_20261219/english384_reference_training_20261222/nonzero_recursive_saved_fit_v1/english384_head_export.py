"""Bounded data-only export to the original 384-wide Sequence Reader artifact.
No training, model import, file access, selection or execution authority.
"""
import hashlib
import json
import math
import struct

Q = 1 << 24
WIDTH = 384
IDENTITIES = ("encoder_digest", "tokenizer_digest", "normalizer_digest",
              "quantization_digest", "preprocessing_digest", "adapter_digest")
PROVENANCE = ("dataset_manifest_sha256", "training_source_sha256",
              "training_result_sha256", "objective_sha256",
              "normalization_sha256", "numeric_epoch_sha256")


def require(value, rule):
    if not value:
        raise ValueError(rule)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def digest(value):
    require(type(value) is str and len(value) == 64
            and set(value) <= set("0123456789abcdef")
            and value != "0" * 64, "nonzero lowercase SHA256")
    return value


def word(value):
    require(type(value) is str and len(value) == 16
            and set(value) <= set("0123456789abcdef"), "canonical F64 LE word")
    raw = bytes.fromhex(value)
    x = struct.unpack("<d", raw)[0]
    require(math.isfinite(x), "finite master coefficient")
    return x


def quantize(value):
    n, d = value.as_integer_ratio()
    q, r = divmod(abs(n) << 24, d)
    if (r << 1) > d or ((r << 1) == d and q & 1):
        q += 1
    q = -q if n < 0 else q
    error_n, error_d = q * d - n * Q, d * Q
    require(abs(error_n) * (1 << 25) <= error_d, "half-ULP RNE error")
    # Original sign and negative-zero word remain in the master, not invented
    # as a second integer zero representation.
    return q, {"numerator": str(error_n), "denominator": str(error_d)}


def export_head(master, identity, cell_id):
    """Return (original_head_bytes, exact_export_receipt_bytes), never write."""
    require(type(master) is dict and set(master) == {
        "schema", "role", "weights_f64_le", "bias_f64_le", "provenance"}, "master fields")
    require(master["schema"] == "hepta.english384.linear-master.v1", "master schema")
    roles = {"task"} | {f"critic-{action}-{side}" for action in
        ("emit", "left", "right", "abstain") for side in ("left", "right")}
    require(master["role"] in roles, "declared task or critic component")
    require(type(master["weights_f64_le"]) is list
            and len(master["weights_f64_le"]) == WIDTH, "all384 master weights")
    require(type(master["provenance"]) is dict
            and set(master["provenance"]) == set(PROVENANCE), "complete provenance")
    for value in master["provenance"].values():
        digest(value)
    require(type(identity) is dict and set(identity) == set(IDENTITIES), "original identity fields")
    for value in identity.values():
        digest(value)
    require(type(cell_id) is str and 1 <= len(cell_id) <= 64
            and cell_id[0] in "abcdefghijklmnopqrstuvwxyz"
            and set(cell_id) <= set("abcdefghijklmnopqrstuvwxyz0123456789-"),
            "bounded selected Cell ID")
    weights = [word(value) for value in master["weights_f64_le"]]
    bias = word(master["bias_f64_le"])
    require(all(abs(x) <= 0.125 for x in weights) and abs(bias) <= 0.125,
            "declared task master coordinate range")
    # Exact dyadic L2 bound, without a floating sum or square-root dependency.
    require(master["role"] == "task" or bias == 0.0, "critic side bias zero")
    ratios = [x.as_integer_ratio() for x in weights]
    common = max(d for _, d in ratios)
    require(all(common % d == 0 for _, d in ratios), "dyadic denominator")
    square = sum((n * (common // d)) ** 2 for n, d in ratios)
    require(64 * square <= common * common, "master L2 radius one eighth")
    converted = [quantize(x) for x in weights]
    w = [q for q, _ in converted]
    b, bias_error = quantize(bias)
    require(all(-Q <= q <= Q for q in w) and sum(map(abs, w)) <= 3 * Q
            and abs(b) <= Q // 8, "actual integer head bounds")
    head = {"schema": "hepta.sequence-reader.head.v1", "cell_id": cell_id,
            **identity, "modality": "text", "attention": "causal",
            "query_q24": [0] * WIDTH, "key_q24": [0] * WIDTH,
            "value_q24": w, "local_q24": list(w), "bias_q24": b}
    raw = canonical(head)
    require(len(raw) <= 65536, "original artifact byte cap")
    receipt = {
        "schema": "hepta.english384.head-export.v1", "role": master["role"],
        "master": pin(canonical(master)), "head": pin(raw),
        "provenance": dict(master["provenance"]), "identity": dict(identity),
        "cell_id": cell_id, "dimension": WIDTH,
        "weights_f64_le": list(master["weights_f64_le"]),
        "bias_f64_le": master["bias_f64_le"],
        "weight_errors": [error for _, error in converted],
        "bias_error": bias_error, "integer_l1": sum(map(abs, w)),
        "input_domain": {"rows": 1, "abs_q24_max": Q, "token_count_strictly_below": 128},
        "kernel_parameterization": "query=key=0,value=local=learned w",
        "quantized_words": WIDTH + 1,
        "task_decision": ("score_q24 > 0 gives open; otherwise closed"
                          if master["role"] == "task" else None),
        "numeric_native_qualification": None, "training_provenance_admitted_here": False,
        "execution_authority": False,
    }
    evidence = canonical(receipt)
    require(len(evidence) <= 262144, "export receipt byte cap")
    return raw, evidence
