"""Exact raw-byte comparison; no model import, fit or additional forward."""
import hashlib
import json
import math
import struct

from cache_contract import BATCHES, HIDDEN_BYTES, LABEL_BYTES, OLD_CACHE, ROWS, WIDTH
from rog_runtime_common import read_regular, require

TRACE_SITES = ("embedding.output",) + tuple(
    "blocks." + str(i) + "." + name for i in range(2)
    for name in ("drive.input", "drive.output", "time.output", "gate.output",
                 "out.input", "out.output", "block.output"))


def pair_digest(hidden, labels):
    require(len(hidden) == HIDDEN_BYTES and len(labels) == LABEL_BYTES, "batch raw byte size")
    digest = hashlib.sha256()
    digest.update(json.dumps(["float32", [ROWS, WIDTH]], separators=(",", ":")).encode())
    digest.update(hidden)
    digest.update(json.dumps(["int64", [ROWS]], separators=(",", ":")).encode())
    digest.update(labels)
    return digest.hexdigest()


def ordered_float_word(word):
    return (~word & 0xffffffff) if word & 0x80000000 else word | 0x80000000


def float_difference(a, b, check=lambda: None):
    require(len(a) == len(b) and len(a) % 4 == 0, "float32 raw length differs")
    changed = zero_sign = zero_reference = 0
    maximum_absolute = maximum_relative = 0.0
    maximum_ulp = 0
    first = None
    for index, ((wa,), (wb,)) in enumerate(zip(struct.iter_unpack("<I", a),
                                               struct.iter_unpack("<I", b))):
        if index % 4096 == 0:
            check()
        require((wa & 0x7f800000) != 0x7f800000 and (wb & 0x7f800000) != 0x7f800000,
                "nonfinite float32 raw observation")
        if wa == wb:
            continue
        changed += 1
        va, vb = struct.unpack("<f", struct.pack("<I", wa))[0], struct.unpack("<f", struct.pack("<I", wb))[0]
        difference = abs(vb - va)
        ulp = abs(ordered_float_word(wb) - ordered_float_word(wa))
        maximum_absolute = max(maximum_absolute, difference)
        maximum_ulp = max(maximum_ulp, ulp)
        if va == 0:
            zero_reference += 1
            zero_sign += int(vb == 0)
        else:
            maximum_relative = max(maximum_relative, difference / abs(va))
        if first is None:
            first = {"flat_index": index, "a_word_u32": wa, "b_word_u32": wb,
                     "a_float": va, "b_float": vb, "absolute_difference": difference,
                     "ordered_word_ulp": ulp}
    return {"elements": len(a) // 4, "changed_words": changed, "first": first,
            "maximum_absolute_difference": maximum_absolute,
            "maximum_relative_to_nonzero_a": maximum_relative,
            "zero_a_changed": zero_reference, "signed_zero_only_changes": zero_sign,
            "maximum_ordered_word_ulp": maximum_ulp,
            "tolerance_acceptance_used": False}


def retained_raw(root, report, check=lambda: None):
    labels, _ = read_regular(root / "labels.i64", LABEL_BYTES * BATCHES,
                             expected=report["raw_files"]["labels.i64"], check=check)
    require(len(labels) == LABEL_BYTES * BATCHES, "all original labels required")
    chunks = []
    for name in ("hidden-000.f32", "hidden-001.f32"):
        raw, _ = read_regular(root / name, HIDDEN_BYTES * 50,
                             expected=report["raw_files"][name], check=check)
        require(len(raw) == HIDDEN_BYTES * 50, "complete raw hidden chunk required")
        chunks.append(raw)
    chain = hashlib.sha256()
    require(len(report["batches"]) == BATCHES, "complete ordered batch roster")
    result = []
    for index in range(BATCHES):
        check()
        h = chunks[index // 50][(index % 50) * HIDDEN_BYTES:(index % 50 + 1) * HIDDEN_BYTES]
        y = labels[index * LABEL_BYTES:(index + 1) * LABEL_BYTES]
        row = report["batches"][index]
        digest = pair_digest(h, y)
        require(row["batch_index"] == index and row["pair_sha256"] == digest
                and row["hidden_sha256"] == hashlib.sha256(h).hexdigest()
                and row["labels_sha256"] == hashlib.sha256(y).hexdigest(),
                "retained per-batch raw binding differs")
        chain.update(bytes.fromhex(digest))
        result.append((h, y))
    require(chain.hexdigest() == report["cache"]["cache_sha256"]
            == report["raw_cache_sha256"], "retained raw cache chain differs")
    return result


def trace_comparison(a_root, b_root, a, b, check=lambda: None):
    require(len(a["batches"]) == len(b["batches"]) == BATCHES, "trace batch roster")
    first_digest_difference = None
    for index, (ar, br) in enumerate(zip(a["batches"], b["batches"])):
        require([r["site"] for r in ar["traces"]] == list(TRACE_SITES)
                == [r["site"] for r in br["traces"]], "trace invocation order differs")
        for at, bt in zip(ar["traces"], br["traces"]):
            require(at["dtype"] == bt["dtype"] == "float32"
                    and at["shape"] == bt["shape"] == [8, 64, 32], "trace shape/dtype differs")
            if at["sha256"] != bt["sha256"] and first_digest_difference is None:
                first_digest_difference = {"batch_index": index, "site": at["site"],
                                           "a_sha256": at["sha256"], "b_sha256": bt["sha256"]}
    raws = []
    for root, arm in ((a_root, a), (b_root, b)):
        raw, _ = read_regular(root / "trace-first.f32", len(TRACE_SITES) * HIDDEN_BYTES,
                             expected=arm["raw_files"]["trace-first.f32"], check=check)
        require(len(raw) == len(TRACE_SITES) * HIDDEN_BYTES, "first-batch trace raw length")
        for index, row in enumerate(arm["batches"][0]["traces"]):
            block = raw[index * HIDDEN_BYTES:(index + 1) * HIDDEN_BYTES]
            require(hashlib.sha256(block).hexdigest() == row["sha256"], "raw first trace digest differs")
        raws.append(raw)
    first_batch = []
    for index, site in enumerate(TRACE_SITES):
        lo, hi = index * HIDDEN_BYTES, (index + 1) * HIDDEN_BYTES
        first_batch.append({"site": site, **float_difference(raws[0][lo:hi], raws[1][lo:hi], check)})
    return {"first_recorded_digest_difference": first_digest_difference,
            "first_batch_raw_comparisons": first_batch,
            "scope": "15 recorded module sites, not every elementary operation; only batch 0 has raw intermediate tensors",
            "unretained_intermediate_errors_inferred": False, "additional_forward_calls": 0}


def compare(a_root, b_root, a, b, check=lambda: None):
    aa, bb = retained_raw(a_root, a, check), retained_raw(b_root, b, check)
    rows, first = [], None
    for index, ((ha, ya), (hb, yb)) in enumerate(zip(aa, bb)):
        require(ya == yb, "A/B original labels differ")
        require(a["batches"][index]["input_pair_sha256"] == b["batches"][index]["input_pair_sha256"],
                "A/B ordered original input digest differs")
        row = {"batch_index": index, **float_difference(ha, hb, check)}
        if first is None and row["first"] is not None:
            first = dict(row["first"], batch_index=index)
            first["row"], first["feature"] = divmod(first["flat_index"], WIDTH)
        rows.append(row)
    return {"schema": "hepta.cache-backend-comparison.v1",
            "a_cache_sha256": a["raw_cache_sha256"], "b_cache_sha256": b["raw_cache_sha256"],
            "b_matches_historical_cache": b["raw_cache_sha256"] == OLD_CACHE,
            "first_hidden_word_difference": first, "batches": rows,
            "changed_hidden_words": sum(row["changed_words"] for row in rows),
            "intermediates": trace_comparison(a_root, b_root, a, b, check),
            "historical_root_cause_proved": False,
            "historical_raw_arrays_available": False,
            "original_scientific_gate_replaced": False,
            "additional_forward_calls": 0, "fit_calls": 0}
