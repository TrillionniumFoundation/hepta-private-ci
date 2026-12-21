"""Independent synthetic-only review; no model/actual theta/candidate reads."""
from fractions import Fraction as F
from pathlib import Path
import hashlib, json, random, struct, time

START = time.perf_counter()
HERE = Path(__file__).resolve().parent
HELPER = HERE.parent / "b49_training/storage_repair_v1/f32_box_projection.py"
raw = HELPER.read_bytes()
ns = {"__name__": "independent_synthetic_projection_review"}
exec(compile(raw, str(HELPER), "exec"), ns)

def independent_value(word):
    return F.from_float(struct.unpack("<f", word.to_bytes(4, "little"))[0])

def host_rn32(query):
    v = float(query)
    assert F.from_float(v) == query, "must avoid double rounding"
    return int.from_bytes(struct.pack("<f", v), "little")

rng = random.Random(421137)
keys = [ns["MIN_KEY"], ns["MIN_KEY"] + 1, 0x7F7FFFFF, 0x7FFFFFFE,
        0x7FFFFFFF, 0x80000000, 0x80000001, 0x807FFFFF, 0x80800000,
        0xBF000000, 0xBF7FFFFF, 0xBF800000, ns["MAX_KEY"] - 1,
        ns["MAX_KEY"]]
keys += [rng.randrange(ns["MIN_KEY"], ns["MAX_KEY"] + 1) for _ in range(512)]
decode_checks = round_checks = projection_checks = comparisons = 0
for k in keys:
    word = ns["word_from_key"](k)
    assert ns["key_from_word"](word) == k
    parent = independent_value(word)
    assert ns["exact_value"](word) == parent
    decode_checks += 1
    if k < ns["MAX_KEY"]:
        vnext = independent_value(ns["word_from_key"](k + 1))
        assert vnext >= parent
        for numerator in range(5):
            query = parent + (vnext - parent) * F(numerator, 4)
            assert ns["rn32_word"](query) == host_rn32(query)
            round_checks += 1
    lower_k = max(ns["MIN_KEY"], k - 8)
    upper_k = min(ns["MAX_KEY"], k + 8)
    vlow = independent_value(ns["word_from_key"](lower_k))
    vhigh = independent_value(ns["word_from_key"](upper_k))
    eta = min(parent - vlow, vhigh - parent) * F(3, 8)
    assert eta >= 0
    interval = (parent - eta, parent + eta)
    for scale in (-2, -1, 0, 1, 2):
        query = parent + scale * eta
        if not ns["MIN_VALUE"] <= query <= ns["MAX_VALUE"]:
            continue
        rec = ns["project_coordinate"](word, eta, query)
        stored = independent_value(rec["stored_word"])
        assert interval[0] <= stored <= interval[1]
        eligible = [independent_value(ns["word_from_key"](j))
                    for j in range(lower_k, upper_k + 1)
                    if interval[0] <= independent_value(ns["word_from_key"](j)) <= interval[1]]
        assert eligible and stored in eligible
        assert abs(query - stored) == min(abs(query - q) for q in eligible)
        comparisons += len(eligible)
        projection_checks += 1
for word in (0x7F800000, 0xFF800000, 0x7FC00000, 0xFFFFFFFF):
    try:
        ns["key_from_word"](word)
    except ValueError:
        pass
    else:
        raise AssertionError("nonfinite accepted")
result = {"schema": "hepta.independent-f32-box-synthetic-review.v1",
          "status": "PASS", "helper_sha256": hashlib.sha256(raw).hexdigest(),
          "independent_decode_roundtrip_checks": decode_checks,
          "exact_dyadic_host_RN32_comparisons": round_checks,
          "fully_enumerated_local_interval_queries": projection_checks,
          "exact_feasible_lattice_comparisons": comparisons,
          "nonfinite_rejection_checks": 4, "model_calls": 0,
          "actual_theta_decodes": 0, "candidate_checkpoints_created": 0,
          "wall_seconds": time.perf_counter() - START,
          "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
(HERE / "independent_f32_box_synthetic_review.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
print(json.dumps(result, sort_keys=True))
