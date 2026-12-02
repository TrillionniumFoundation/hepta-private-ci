"""Independent artifact-only audit of a frozen fc/epsilon run; no model import."""
from pathlib import Path
from fractions import Fraction as F
from io import BytesIO
import hashlib
import json
import math
import sys
import time

START_CPU, START_WALL = time.process_time(), time.monotonic()
import numpy as np

ROOT = Path(sys.argv[1])
RUN = ROOT / "execution_v1"
READS = {}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path, expected=None):
    raw = Path(path).read_bytes()
    h = sha(raw)
    if expected is not None:
        assert h == expected, str(path)
    key = str(path)
    if key in READS:
        assert READS[key]["sha256"] == h, "input changed during audit"
    READS[key] = {"bytes": len(raw), "sha256": h}
    return raw


def obj(path, expected=None):
    return json.loads(read(path, expected))


def arrays(raw):
    with np.load(BytesIO(raw), allow_pickle=False) as z:
        return {k: np.ascontiguousarray(z[k]) for k in z.files}


def same(a, b):
    return a.dtype == b.dtype and a.shape == b.shape and a.tobytes() == b.tobytes()


assert np.__version__ == "2.1.3"
P = obj(ROOT / "PROTOCOL.json", "52dc163714cd20e3bed8ab2deb060dc97b938155d54eb15a8f4bc31b017d4e84")
read(ROOT / "study.py", "198765237e73409eb4a8551ec6663b49c9c11e483a90bca7783338c360e62032")
freeze = obj(ROOT / "SOURCE_FREEZE.json")
assert freeze["git_readback_all_files_equal"] is True
for name, expected in freeze["files"].items():
    read(ROOT / name, expected)
complete = obj(RUN / "COMPLETE.json", "cf9093805d0512896ba6e61ccf679aff4b9f810dd7f89076bc1f774d42fe484d")
manifest = obj(RUN / "MANIFEST.json", complete["manifest"]["sha256"])
held = {}
for name, item in manifest["members"].items():
    held[name] = read(RUN / name, item["sha256"])
    assert len(held[name]) == item["bytes"]
result = json.loads(held["RESULT.json"])
selection = json.loads(held["SELECTION.json"])
seal = json.loads(held["CANDIDATE_SEAL.json"])
assert result["status"] == complete["status"] == "DISCLOSED_DEVELOPMENT_COMPLETE"
assert result["seal"] == seal and result["source_sha256"] == P["source_sha256"]
parent = Path(P["implementation"]["parent_root"])
parent_data = {}
for item in P["inputs"]:
    raw = read(parent / item["file"], item["sha256"])
    assert len(raw) == item["bytes"]
    parent_data[item["file"]] = raw
assert held["ORIGINAL_BACKUP.npz"] == parent_data["qualify/GAUGE_ONLY_MODEL.npz"]
original = arrays(held["ORIGINAL_BACKUP.npz"])
candidate = arrays(held["CANDIDATE_F32.npz"])
inverse = arrays(held["INVERSE_WORDS.npz"])
patch = arrays(held["PATCH_WORDS.npz"])
assert len(original) == len(candidate) == len(inverse) == 20
assert set(original) == set(candidate) == set(inverse)
k = seal["k"]
assert k == selection["selected_k"] == result["summary"]["selected_k"] == 5
changed_words, checked_words = 0, 0
records = {r["name"]: r for r in seal["records"]}
expected_patch_keys = set()
for name in sorted(original):
    a, b, inv = original[name], candidate[name], inverse[name]
    assert a.dtype == b.dtype == inv.dtype == np.float32
    assert a.shape == b.shape == inv.shape and np.isfinite(a).all() and np.isfinite(b).all()
    expected = np.ldexp(a, -k) if name in ("fc.weight", "fc.bias") else a
    assert same(b, expected)
    assert same(inv, a)
    if name in ("fc.weight", "fc.bias"):
        assert same(np.ldexp(b, k), a)
    idx = np.flatnonzero(a.view(np.uint32).ravel() != b.view(np.uint32).ravel()).astype(np.uint32)
    if len(idx):
        r = records[name]
        assert r["words"] == len(idx) and r["shape"] == list(a.shape)
        assert r["before_sha256"] == sha(a.tobytes()) and r["after_sha256"] == sha(b.tobytes())
        prefix = r["prefix"]
        names = [prefix + "__index", prefix + "__old", prefix + "__new"]
        expected_patch_keys.update(names)
        assert same(patch[names[0]], idx)
        old_words, new_words = a.view(np.uint32).ravel()[idx], b.view(np.uint32).ravel()[idx]
        assert same(patch[names[1]], old_words) and same(patch[names[2]], new_words)
        forward = a.copy()
        forward.view(np.uint32).ravel()[idx] = patch[names[2]]
        reverse = b.copy()
        reverse.view(np.uint32).ravel()[idx] = patch[names[1]]
        assert same(forward, b) and same(reverse, a)
    else:
        assert name not in records
    changed_words += len(idx)
    checked_words += a.size
assert set(patch) == expected_patch_keys and changed_words == seal["changed_words"] == 1032512
old_eps = float.fromhex(seal["old_epsilon_hex"])
new_eps = float.fromhex(seal["new_epsilon_hex"])
assert old_eps.hex() == P["implementation"]["original_epsilon_hex"]
assert math.ldexp(old_eps, -2 * k).hex() == new_eps.hex()
assert math.ldexp(new_eps, 2 * k).hex() == old_eps.hex()
assert float(np.float32(new_eps)) == seal["new_epsilon_f32"] and np.float32(new_eps) > 2 ** -31
old_acts = arrays(parent_data["qualify/PROBE_CRITICAL_ACTIVATIONS.npz"])
old_logits = arrays(parent_data["qualify/PROBE_LOGITS.npz"])
q = arrays(held["QUALIFICATION_ARRAYS.npz"])
bounds = arrays(held["ABSOLUTE_BOUNDS.npz"])
z = old_acts["gauge_t16__pre_fc"]
assert z.shape == (101, 4096) and z.dtype == np.float16 and np.isfinite(z).all()
candidates = selection["candidates"]
assert [r["k"] for r in candidates] == P["selection"]["candidate_exponents"][:len(candidates)] == list(range(6))
M = 8194
g64, g32 = F(M, 2 ** 53 - M), F(M, 2 ** 24 - M)
assert g64 < F(1, 2 ** 39) and 1 / (1 - g64) < 1 + F(1, 2 ** 38)
assert g32 < F(1, 2 ** 10)
bound_word_checks = 0
maxima = []
for row in candidates:
    exponent = row["k"]
    shat, upper = bounds[f"k{exponent}__shat"], bounds[f"k{exponent}__upper"]
    assert shat.shape == upper.shape == (101, 256) and shat.dtype == upper.dtype == np.float64
    recomputed = np.nextafter(np.nextafter(shat * (1 + 2 ** -38), np.inf) * (1 + 2 ** -10), np.inf)
    assert same(recomputed, upper)
    assert np.isfinite(shat).all() and np.isfinite(upper).all() and (shat >= 0).all()
    assert bool(np.all(upper <= 32752)) == row["passed"] == (exponent == k)
    assert float(upper.max()) == row["max_upper"] and float(shat.max()) == row["max_shat"]
    weight = np.ldexp(original["fc.weight"], -exponent).astype(np.float16)
    bias = np.ldexp(original["fc.bias"], -exponent).astype(np.float16)
    assert sha(weight.tobytes()) == row["half_weight_sha256"]
    assert sha(bias.tobytes()) == row["half_bias_sha256"]
    r, c = np.unravel_index(int(shat.argmax()), shat.shape)
    assert [int(r), int(c)] == row["maximizer_row_output"]
    exact = sum((abs(F(float(a))) * abs(F(float(b))) for a, b in zip(z[r], weight[c])), F(0)) + abs(F(float(bias[c])))
    assert exact == F(int(row["exact_max_sum_numerator"]), int(row["exact_max_sum_denominator"]))
    assert exact <= F(float(np.nextafter(shat[r, c] * (1 + 2 ** -38), np.inf)))
    assert exact * (1 + g32) <= F(float(upper[r, c]))
    maxima.append({"k": exponent, "max_upper": float(upper.max()), "passed": row["passed"]})
    bound_word_checks += upper.size
qualification = {}
for profile, dtype in (("profile_t32", np.float32), ("profile_t16", np.float16)):
    old_name = "gauge_t32" if dtype == np.float32 else "gauge_t16"
    stage = arrays(held[profile + "__PROBE_STAGES.npz"])
    for name in ("pre_fc", "pre_ln", "post_ln", "logits"):
        assert same(stage[name], q[profile + "__" + name])
        assert stage[name].dtype == dtype and np.isfinite(stage[name]).all()
    assert same(stage["pre_fc"], old_acts[old_name + "__pre_fc"])
    for name in ("output", "mean", "rstd"):
        cache = q[profile + "__cache_" + name]
        assert cache.dtype == dtype and np.isfinite(cache).all()
    assert same(q[profile + "__cache_output"], stage["post_ln"])
    assert np.all(q[profile + "__cache_rstd"] > 0)
    logits_diff = int(np.sum(np.argmax(stage["logits"], axis=1) != np.argmax(old_logits["gauge_t32"], axis=1)))
    assert logits_diff == result["qualification"][profile]["logits_vs_archived_F32"]["argmax_mismatches"] == 0
    qualification[profile] = {"all_captured_arrays_finite": True, "pre_fc_word_equal": True,
                              "cache_output_word_equal": True, "cache_mean_rstd_finite": True,
                              "argmax_mismatches": logits_diff}
assert same(q["profile_t32__logits"], old_logits["gauge_t32"])
assert same(q["profile_t32__post_ln"], old_acts["gauge_t32__post_ln"])
assert np.max(np.abs(q["profile_t16__pre_ln"].astype(np.float64))) <= 32752
scaled_preln = np.ldexp(q["profile_t32__pre_ln"], k)
preln_scale_equal = same(scaled_preln, old_acts["gauge_t32__pre_ln"])
reference = arrays(read(Path(P["development"]["reference"]["path"]), P["development"]["reference"]["sha256"]))
development = arrays(held["DEVELOPMENT_PER_EPISODE.npz"])
outcomes, all_lengths, episode_fields = {}, 0, 0
seeds = np.arange(4100000, 4100128, dtype=np.int64)
for mission in ("old", "new"):
    per_episode = arrays(held[mission + "__PER_EPISODE.npz"])
    assert np.array_equal(per_episode["seeds"], seeds)
    for field, value in per_episode.items():
        assert same(value, development[mission + "__" + field])
        assert same(value, reference["published_native__" + mission + "__" + field])
        episode_fields += value.size
    success = per_episode["success"].astype(bool)
    prior = reference["published_native__" + mission + "__success"].astype(bool)
    successes, fixes, breaks = int(success.sum()), int((~prior & success).sum()), int((prior & ~success).sum())
    length = int(per_episode["length"].sum())
    claim = result["summary"]["outcomes"][mission]
    assert successes == claim["successes"] == 127 and fixes == claim["fixes"] == 0 and breaks == claim["breaks"] == 0
    assert length == claim["total_actions"]
    all_lengths += length
    outcomes[mission] = {"episodes": len(success), "successes": successes, "fixes": fixes, "breaks": breaks,
                         "total_actions": length, "all_episode_field_words_equal": True}
counts = result["runners"]["profile_t16"]["counts"]
assert counts["requested_calls"] == counts["returned_calls"] == counts["finite_calls"] == 129
assert counts["returned_rows"] - 101 == all_lengths == 1615
assert result["runners"]["profile_t16"]["first_nonfinite"] is None
assert all(x["nonfinite"] == 0 for x in result["runners"]["profile_t16"]["stages"].values())
assert result["counts"]["episodes_completed"] == 256 and result["counts"]["positive_bounds"] == 6
assert result["new_training_steps"] == result["new_gradient_calls"] == result["new_independent_worlds"] == 0
assert result["final1024_accessed"] is False
read(parent / "qualify/GAUGE_ONLY_MODEL.npz", seal["artifacts"]["backup"]["sha256"])
report = {
    "status": "INDEPENDENT_ARTIFACT_AUDIT_PASS", "auditor": "neuron_recovery",
    "auditor_source_sha256": sha(Path(__file__).read_bytes()), "input_files": READS,
    "checks": {"all20_parent_tensors_exactly_restored": True, "forward_and_inverse_patch_words_exact": True,
               "changed_words": changed_words, "checked_parameter_words": checked_words,
               "inverse_target": "Immediate channel-gauge F32 parent, not the pre-gauge original",
               "epsilon_exact_power_two_inverse": True, "selected_k_minimal_under_frozen_rule": True,
               "bound_formula_word_checks": bound_word_checks, "stored_maximum_exact_dot_rechecks": 6,
               "qualification": qualification, "F32_logit_words_identical": True,
               "F32_postLN_words_identical": True, "F32_preLN_times32_words_identical": preln_scale_equal,
               "F32_preLN_words_checked": int(scaled_preln.size), "outcomes": outcomes,
               "episode_field_elements_checked": episode_fields,
               "Half_calls": 129, "Half_rows": 1716, "Half_development_action_rows": all_lengths,
               "development_finite_guard_source_reviewed": True,
               "development_finite_counts_consistent": True,
               "every_development_activation_array_independently_replayed": False},
    "selected_bound_maxima": maxima,
    "new_model_forward_calls": 0, "new_fit_or_gradient_calls": 0,
    "new_full_positive_sum_matrix_bounds": 0, "new_worlds": 0, "final1024_accessed": False,
    "cpu_seconds_before_report_serialization": time.process_time() - START_CPU,
    "wall_seconds_before_report_serialization": time.monotonic() - START_WALL,
}
path = ROOT / "INDEPENDENT_ARTIFACT_AUDIT.neuron_recovery.json"
with path.open("x") as stream:
    json.dump(report, stream, indent=2, allow_nan=False)
    stream.write("\n")
print(json.dumps({"status": report["status"], "path": str(path), "sha256": sha(path.read_bytes()),
                  "cpu_seconds": report["cpu_seconds_before_report_serialization"],
                  "wall_seconds": report["wall_seconds_before_report_serialization"],
                  "input_files": len(READS), "preLN_scale_word_parity": preln_scale_equal,
                  "new_model_forward_calls": 0, "new_full_positive_sum_matrix_bounds": 0}), flush=True)
