"""Independent FC-only artifact audit; no model imports, bounds, fit or forward."""
from pathlib import Path
from io import BytesIO
import hashlib
import json
import os
import sys
import time

START_CPU, START_WALL = time.process_time(), time.monotonic()
import numpy as np

ROOT = Path(sys.argv[1]).resolve()
RUN = ROOT / "execution_v1"
EPS = ROOT.parent
GAUGE = EPS.parent
READS = {}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path, expected=None):
    path = Path(path)
    raw = path.read_bytes()
    digest = sha(raw)
    if expected is not None:
        assert digest == expected, str(path)
    key = str(path)
    if key in READS:
        assert READS[key]["sha256"] == digest, "input changed during audit"
    READS[key] = {"bytes": len(raw), "sha256": digest}
    return raw


def obj(path, expected=None):
    return json.loads(read(path, expected))


def arrays(raw):
    with np.load(BytesIO(raw), allow_pickle=False) as archive:
        return {name: np.ascontiguousarray(archive[name]) for name in archive.files}


def same(a, b):
    return a.dtype == b.dtype and a.shape == b.shape and a.tobytes() == b.tobytes()


def difference(a, b):
    assert a.shape == b.shape and np.isfinite(a).all() and np.isfinite(b).all()
    integer = np.uint32 if a.dtype == np.float32 else np.uint16
    return {"same_dtype": a.dtype == b.dtype,
            "different_words": int(np.count_nonzero(a.view(integer) != b.view(integer))) if a.dtype == b.dtype else None,
            "max_abs_difference": float(np.max(np.abs(a.astype(np.float64)-b.astype(np.float64)), initial=0)),
            "argmax_mismatches": int(np.count_nonzero(a.argmax(axis=1) != b.argmax(axis=1)))}


assert np.__version__ == "2.1.3" and sys.byteorder == "little" and sys.flags.optimize == 0
P = obj(ROOT / "PROTOCOL.json", "adddae6147fa8afe48ba52a6b92bafcc4856c9239210760c854e3e4a0b9e17cf")
freeze = obj(ROOT / "SOURCE_FREEZE.json", "c5f70ba37a1592ed276c9e279d3b1b0ae1961b704fc64d9f1d8b350e2db38df4")
assert freeze["git_readback_all_files_equal"] is True
for name, digest in freeze["files"].items():
    read(ROOT / name, digest)
complete = obj(RUN / "COMPLETE.json", "c5a7e4ecd32e1d0f5098c3b8c8a45cf997a30525e320917c5422729840326a5d")
manifest = obj(RUN / "MANIFEST.json", complete["manifest"]["sha256"])
held = {}
for name, item in manifest["members"].items():
    held[name] = read(RUN / name, item["sha256"])
    assert len(held[name]) == item["bytes"]
assert sha(held["RESULT.json"]) == "2595f4a161e3a39300e71ba945e02c54366b0c034efcbb6b87fd1113e8d08c55"
result = json.loads(held["RESULT.json"])
seal = json.loads(held["CANDIDATE_SEAL.json"])
assert result["status"] == complete["status"] == "DISCLOSED_FIXED_EPSILON_ABLATION_COMPLETE"
assert result["seal"] == seal
assert result["source_sha256"] == P["source_sha256"] == freeze["files"]["study.py"]
assert result["protocol_sha256"] == sha(read(ROOT / "PROTOCOL.json"))
parent_raw = {}
for item in P["inputs"]:
    raw = read(item["path"], item["sha256"])
    assert len(raw) == item["bytes"]
    parent_raw[item["path"]] = raw


def parent(path):
    return parent_raw[str(path)]


candidate_bytes = parent(EPS / "execution_v1/CANDIDATE_F32.npz")
assert held["CANDIDATE_F32_IDENTICAL_COPY.npz"] == candidate_bytes
published_path = Path(P["implementation"]["published_checkpoint_path"])
assert held["PUBLISHED_ORIGINAL_BACKUP.npz"] == parent(published_path)
candidate = arrays(candidate_bytes)
gauge = arrays(parent(GAUGE / "qualify/GAUGE_ONLY_MODEL.npz"))
published = arrays(parent(published_path))
inverse_gauge = arrays(held["INVERSE_TO_GAUGE.npz"])
inverse_published = arrays(held["INVERSE_TO_PUBLISHED.npz"])
assert len(candidate) == 20 and set(candidate) == set(gauge) == set(published) == set(inverse_gauge) == set(inverse_published)
eps_seal = json.loads(parent(EPS / "execution_v1/CANDIDATE_SEAL.json"))
eps_patch = arrays(parent(EPS / "execution_v1/PATCH_WORDS.npz"))
gauge_manifest = json.loads(parent(GAUGE / "qualify/PATCH_MANIFEST.json"))
gauge_patch = arrays(parent(GAUGE / "qualify/PATCH_WORDS.npz"))
eps_records = {r["name"]: r for r in eps_seal["records"]}
gauge_records = {r["tensor"]: r for r in gauge_manifest["changes"]}
assert len(eps_records) == len(eps_seal["records"]) and len(gauge_records) == len(gauge_manifest["changes"])
patch_totals = {"epsilon": 0, "prior_gauge": 0}
expected_keys = {"epsilon": set(), "prior_gauge": set()}
tensor_words = 0
changed_vs_published = 0
for name in sorted(candidate):
    c, g, p = candidate[name], gauge[name], published[name]
    assert c.dtype == g.dtype == p.dtype == np.float32
    assert c.shape == g.shape == p.shape and all(np.isfinite(x).all() for x in (c, g, p))
    assert same(c, np.ldexp(g, -5) if name in ("fc.weight", "fc.bias") else g)
    assert same(inverse_gauge[name], g) and same(inverse_published[name], p)
    if name in ("fc.weight", "fc.bias"):
        assert same(np.ldexp(c, 5), g)
    tensor_words += c.size
    changed_vs_published += int(np.count_nonzero(c.view(np.uint32) != p.view(np.uint32)))
    for kind, before, after, records, patch in (
        ("epsilon", g, c, eps_records, eps_patch),
        ("prior_gauge", p, g, gauge_records, gauge_patch),
    ):
        idx = np.flatnonzero(before.view(np.uint32).ravel() != after.view(np.uint32).ravel()).astype(np.uint32)
        if not len(idx):
            assert name not in records
            continue
        record = records[name]
        if kind == "epsilon":
            prefix = record["prefix"]
            names = [prefix + "__index", prefix + "__old", prefix + "__new"]
            count = record["words"]
            hashes = record["before_sha256"], record["after_sha256"]
        else:
            prefix = record["key"]
            names = [prefix + "_indices", prefix + "_before", prefix + "_after"]
            count = record["changed_words"]
            hashes = record["before_tensor_sha256"], record["after_tensor_sha256"]
        assert count == len(idx) and record["shape"] == list(before.shape)
        assert hashes == (sha(before.tobytes()), sha(after.tobytes()))
        expected_keys[kind].update(names)
        assert same(patch[names[0]], idx)
        assert same(patch[names[1]], before.view(np.uint32).ravel()[idx])
        assert same(patch[names[2]], after.view(np.uint32).ravel()[idx])
        forward = before.copy()
        forward.view(np.uint32).ravel()[idx] = patch[names[2]]
        reverse = after.copy()
        reverse.view(np.uint32).ravel()[idx] = patch[names[1]]
        assert same(forward, after) and same(reverse, before)
        patch_totals[kind] += len(idx)
assert set(eps_patch) == expected_keys["epsilon"] and set(gauge_patch) == expected_keys["prior_gauge"]
assert patch_totals["epsilon"] == seal["epsilon_patch_words"] == eps_seal["changed_words"] == 1032512
assert patch_totals["prior_gauge"] == seal["prior_gauge_patch_words"] == gauge_manifest["changed_words"] == 16387
assert changed_vs_published == seal["candidate_changed_words_vs_published"] == 1032515
assert seal["fixed_k"] == eps_seal["k"] == P["fixed_choice"]["k"] == 5
epsilon = float.fromhex(seal["epsilon_hex"])
assert epsilon.hex() == P["fixed_choice"]["epsilon_hex"] == P["implementation"]["original_epsilon_hex"] == eps_seal["old_epsilon_hex"]
assert seal["epsilon_changed_from_original"] is False and seal["architecture_constants_changed_from_original"] is False
assert seal["new_weight_candidates_generated"] == seal["new_model_forwards_before_seal"] == 0
assert seal["candidate_canonical"] == eps_seal["after_canonical"]
assert seal["gauge_canonical"] == eps_seal["before_canonical"] == gauge_manifest["gauge_canonical_sha256"]
assert seal["published_canonical"] == gauge_manifest["original_canonical_sha256"]

qual = arrays(held["QUALIFICATION_ARRAYS.npz"])
coupled = arrays(parent(EPS / "execution_v1/QUALIFICATION_ARRAYS.npz"))
original_logits = arrays(parent(GAUGE / "qualify/PROBE_LOGITS.npz"))["gauge_t32"]
probe_inputs = arrays(parent(GAUGE / "qualify/PROBE_INPUTS.npz"))["x"]
assert probe_inputs.shape == (101, 197)
qualification = {}
for name, archive, dtype in (("fc_only_t32", "profile_t32", np.float32), ("fc_only_t16", "profile_t16", np.float16)):
    stage_archive = arrays(held[name + "__PROBE_STAGES.npz"])
    finite_words = 0
    for stage, width in (("pre_fc", 4096), ("pre_ln", 256), ("post_ln", 256), ("logits", 7)):
        value = qual[name + "__" + stage]
        assert value.dtype == dtype and value.shape == (101, width) and np.isfinite(value).all()
        assert same(stage_archive[stage], value)
        finite_words += value.size
    for stage in ("pre_fc", "pre_ln"):
        assert same(qual[name + "__" + stage], coupled[archive + "__" + stage])
    for field, width in (("mean", 1), ("rstd", 1), ("output", 256)):
        value = qual[name + "__cache_" + field]
        assert value.dtype == dtype and value.shape == (101, width) and np.isfinite(value).all()
        finite_words += value.size
    assert (qual[name + "__cache_rstd"] > 0).all()
    assert same(qual[name + "__cache_output"], qual[name + "__post_ln"])
    comparisons = {
        "logits_vs_coupled_same_dtype": difference(qual[name + "__logits"], coupled[archive + "__logits"]),
        "logits_vs_original_F32": difference(qual[name + "__logits"], original_logits),
        "post_ln_vs_coupled_same_dtype": difference(qual[name + "__post_ln"], coupled[archive + "__post_ln"]),
    }
    for label, actual in comparisons.items():
        archived = result["qualification"][name][label]
        for field in ("different_words", "max_abs_difference", "argmax_mismatches"):
            assert actual[field] == archived[field], (name, label, field)
    assert comparisons["logits_vs_original_F32"]["argmax_mismatches"] == 0
    assert comparisons["logits_vs_coupled_same_dtype"]["argmax_mismatches"] == 0
    assert result["qualification"][name]["qualified"] is True
    qualification[name] = {"all_archived_values_finite": True, "finite_words": finite_words,
                           "pre_fc_and_pre_ln_word_parity_with_coupled": True,
                           "cache_output_word_parity_with_saved_module_output": True,
                           "comparisons": comparisons}

development = arrays(held["DEVELOPMENT_PER_EPISODE.npz"])
reference = arrays(read(P["development"]["reference"]["path"], P["development"]["reference"]["sha256"]))
coupled_dev = arrays(parent(EPS / "execution_v1/DEVELOPMENT_PER_EPISODE.npz"))
episode_fields = 0
outcomes = {}
for name in ("fc_only_t32", "fc_only_t16"):
    actions = 0
    outcomes[name] = {}
    for mission in ("old", "new"):
        prefix = name + "__" + mission + "__"
        values = {key[len(prefix):]: value for key, value in development.items() if key.startswith(prefix)}
        archived = arrays(held[name + "__" + mission + "__PER_EPISODE.npz"])
        expected = {key[len("published_native__" + mission + "__"):]: value for key, value in reference.items()
                    if key.startswith("published_native__" + mission + "__")}
        assert set(values) == set(archived) == set(expected)
        assert same(values["seeds"], np.arange(4100000, 4100128, dtype=np.int64))
        for field, value in values.items():
            assert value.shape == (128,)
            assert same(value, archived[field]) and same(value, expected[field])
            assert same(value, coupled_dev[mission + "__" + field])
            episode_fields += value.size
        successes = int(values["success"].sum())
        count = int(values["length"].sum())
        assert successes == result["summary"]["outcomes"][name][mission]["successes"] == 127
        assert count == result["summary"]["outcomes"][name][mission]["total_actions"]
        assert count == (744 if mission == "old" else 871)
        actions += count
        outcomes[name][mission] = {"episodes": 128, "successes": successes, "actions": count,
                                   "all_fields_bit_identical_to_reference_and_coupled": True}
    counts = result["runners"][name]["counts"]
    assert counts["requested_calls"] == counts["returned_calls"] == counts["finite_calls"] == 129
    assert counts["returned_rows"] == 1716 == 101 + actions
    assert result["runners"][name]["first_nonfinite"] is None
    for stage, width in (("pre_fc", 4096), ("pre_ln", 256), ("post_ln", 256), ("logits", 7)):
        recorded = result["runners"][name]["stages"][stage]
        assert recorded["calls"] == 129 and recorded["nonfinite"] == 0 and recorded["words"] == 1716 * width
assert result["counts"] == {"episode_batches_started": 4, "episodes_completed": 512,
                            "exact_dot_checks": 0, "ln_audit_requested": 2, "ln_audit_returned": 2,
                            "models_constructed": 2, "positive_bounds": 0,
                            "qualification_requested": 2, "qualification_returned": 2}
assert result["new_gradient_calls"] == result["new_training_steps"] == result["new_independent_worlds"] == 0
assert result["final1024_accessed"] is False
assert complete["cost_through_manifest"]["process_CPU_seconds"] >= result["cost"]["process_CPU_seconds"]
read(Path(__file__))
report = {"schema": "hepta.fc-only.independent-artifact-audit.v1", "status": "PASS",
          "source_commit": freeze["commit"], "audit_source_sha256": sha(read(Path(__file__))),
          "all_input_hashes": READS,
          "inverse": {"all20_tensor_words": int(tensor_words), "candidate_to_gauge_full_word_match": True,
                      "gauge_to_published_full_word_match": True, "saved_inverse_archives_match": True,
                      "exact_patch_word_counts": patch_totals, "candidate_changed_words_vs_published": changed_vs_published,
                      "candidate_bytes_identical_to_coupled": True, "epsilon_original_unchanged_hex": epsilon.hex(),
                      "canonical_hash_labels_cross_linked_but_not_recomputed": True},
          "qualification": qualification, "development": outcomes,
          "episode_field_elements_compared": episode_fields,
          "cost_accounting": {"qualification_model_calls": 2, "qualification_model_rows": 202, "LN_partial_calls": 2,
                              "development_episodes": 512, "each_dtype_calls": 129, "each_dtype_rows": 1716,
                              "each_dtype_rows_identity": "101 + 744 + 871 = 1716"},
          "new_model_forward_calls": 0, "new_fit_calls": 0, "new_full_bounds": 0,
          "new_worlds": 0, "final1024_accessed": False,
          "limitations": ["No new model or LayerNorm execution; archived cache outputs and source-bound counters are checked.",
                          "Not every development activation is archived, so finite development activity is source/counter-backed rather than independently rerun.",
                          "Disclosed development ablation, not a held-out success improvement; all four success counts remain127/128.",
                          "Canonical string hashes are cross-linked; full tensor words and two inverse chains are independently verified."],
          "CPU_seconds": time.process_time() - START_CPU, "wall_seconds": time.monotonic() - START_WALL,
          "timing_scope": "From before NumPy import; interpreter startup and preceding stdlib imports excluded."}
path = ROOT / "INDEPENDENT_ARTIFACT_AUDIT.neuron_recovery.json"
raw = (json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
with path.open("xb") as stream:
    stream.write(raw)
    stream.flush()
    os.fsync(stream.fileno())
print(json.dumps({"status": "PASS", "report_sha256": sha(raw), "report_bytes": len(raw),
                  "CPU_seconds": report["CPU_seconds"], "wall_seconds": report["wall_seconds"]}))
