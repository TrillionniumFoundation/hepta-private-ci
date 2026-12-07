"""Read-only historical checkpoint lineage audit; no fitting or model execution."""
from pathlib import Path
from fractions import Fraction
import argparse
import copy
import gzip
import hashlib
import json
import math
import struct
import zipfile

ROOT = Path(__file__).resolve().parent
WORKSPACE = ROOT.parents[1]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def check(path, expected):
    raw = path.read_bytes()
    assert sha(raw) == expected, str(path)
    return raw


def encoded(obj, pretty=False):
    kw = {"indent": 2} if pretty else {"separators": (",", ":")}
    return (json.dumps(obj, sort_keys=True, allow_nan=False, **kw) + "\n").encode()


def words(obj):
    n = obj["network"]
    return [v for row in n["w1"] for v in row] + n["b1"] + [v for row in n["w2"] for v in row] + n["b2"]


def rawwords(values):
    return b"".join(struct.pack("<d", v) for v in values)


def main():
    global ROOT, WORKSPACE
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recovery-root", type=Path, required=True,
                        help="Retained fit53_generator_recovery_20261204 directory; models are not in the public package.")
    args = parser.parse_args()
    ROOT = args.recovery_root.resolve(strict=True)
    WORKSPACE = ROOT.parents[1]
    trained_path = ROOT / "original_training_records/fit_53/model_renewal/model.json"
    baseline_path = WORKSPACE / "runtime_wsp/native08-source-recovery/actual-run-20261204-v1/inputs/BASELINE_MODEL.json"
    original = json.loads(check(trained_path, "608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937"))
    derived_bytes = check(baseline_path, "d64fe724e54a73aed5ae4bb638e8b2f0ffd2168668016b038cfd57d5b72b8f0c")
    derived = json.loads(derived_bytes)
    historical_result_raw = check(ROOT / "lineage_source/joint_results_checked.json.gz", "0a1518786a018960755f21b4acb5094dba9e0f30c8f409e4275056b451e8f619")
    result = next(x for x in json.loads(gzip.decompress(historical_result_raw))["fits"] if x["fit"] == 53)
    head_record_raw = check(ROOT / "lineage_source/fit_53_BEFORE_TEST.json", "9f71031746feeddd0d05f68864f8730a6b039358a2332900d40b5fce624a9288")
    heads = json.loads(head_record_raw)["heads"]
    assert result["source_model_sha256"] == sha(trained_path.read_bytes())
    original_head = [row + [bias] for row, bias in zip(original["network"]["w2"], original["network"]["b2"], strict=True)]
    derived_head = [row + [bias] for row, bias in zip(derived["network"]["w2"], derived["network"]["b2"], strict=True)]
    assert rawwords([v for row in original_head for v in row]) == rawwords([v for row in heads["A"] for v in row])
    assert rawwords([v for row in derived_head for v in row]) == rawwords([v for row in heads["C"] for v in row])
    reconstructed = copy.deepcopy(original)
    reconstructed["network"]["w2"] = [row[:48] for row in heads["C"]]
    reconstructed["network"]["b2"] = [row[48] for row in heads["C"]]
    canonical = encoded(reconstructed, pretty=True)
    assert sha(canonical) == result["candidate_model_sha256"] == "56f1440b6ac62ed8c35edbeabfff7503e8aab4c5d739f9dc1487f6845890e437"
    assert encoded(reconstructed) == derived_bytes
    archive = ROOT / "original_archives/hepta_wsp_value_retention_evidence_20261121.zip"
    with zipfile.ZipFile(archive) as z:
        member = "external/tmp/hepta_wsp_20261121/neuron/attempt001/models/fit_53_C.json.gz"
        historical_gzip = z.read(member)
        assert sha(historical_gzip) == "b412cd6743563caaa57d66399c46afdd7394bfd4fe4c964a84e221b3c23ffd24"
        assert gzip.decompress(historical_gzip) == canonical
    before, after = words(original), words(derived)
    assert len(before) == len(after) == 4324
    changed = [i for i, (a, b) in enumerate(zip(before, after, strict=True)) if struct.pack("<d", a) != struct.pack("<d", b)]
    expected = list(range(4128, 4272)) + [4320, 4321, 4322]
    assert changed == expected
    protected = copy.deepcopy(derived)
    protected["network"]["w2"][:3] = copy.deepcopy(original["network"]["w2"][:3])
    protected["network"]["b2"][:3] = copy.deepcopy(original["network"]["b2"][:3])
    assert protected == original
    delta = [Fraction(b) - Fraction(a) for a, b in zip(before, after, strict=True)]
    sources = [
        "lineage_source/prepare_inputs.py", "lineage_source/INPUT_MANIFEST.json",
        "lineage_source/ndu_PROTOCOL_FROZEN.json", "lineage_source/joint_results_checked.json.gz",
        "lineage_source/fit_53_BEFORE_TEST.json", "lineage_source/joint_README.md",
        "source_only/Hepta_Q147_Common64_Constructors_and_Original32_20261202/fresh_history/source/semantic/run_head_edit.py",
    ]
    report = {
        "schema": "hepta-fit53-original-trained-versus-derived-lineage-audit-v1",
        "status": "verified",
        "trained": {"bytes": trained_path.stat().st_size, "sha256": sha(trained_path.read_bytes()), "training_source_commit": "36e9ddd099e09688593bccf2c32d1dfabc39ac99", "training_archive_sha256": "87173e7699117f9870393832f428b9f3e0046efe7f92035be7b37f5348ad9124"},
        "derived_research_baseline": {"bytes": len(derived_bytes), "sha256": sha(derived_bytes), "historical_pretty_json_bytes": len(canonical), "historical_pretty_json_sha256": sha(canonical), "historical_gzip_bytes": len(historical_gzip), "historical_gzip_sha256": sha(historical_gzip)},
        "actual_network_comparison": {"F64_words": 4324, "changed_words": len(changed), "changed_word_indices": changed, "remaining_4177_words_identical": True, "encoder_and_belief_identical": True, "all_non_network_fields_identical": True, "delta_L1_exact": str(sum(abs(x) for x in delta)), "delta_L1_float": float(sum(abs(x) for x in delta)), "delta_Linfinity_float": float(max(abs(x) for x in delta)), "delta_L2_squared_exact": str(sum(x*x for x in delta)), "delta_L2_float_diagnostic": math.sqrt(float(sum(x*x for x in delta)))},
        "historical_edit": {"source_commit": "2d0120e208ed81515837a7530c9f6943af03e87f", "source_directory": "tools/hcsn/wsp_20261104/joint", "method": "Per-output masked proximal least-squares Q readout edit; global radial clipping if needed; fixed lambda menu selected using original validation full policy utility.", "lambda_grid": [1e-5, 1e-4, 1e-3, 1e-2, 0.1, 1.0], "selected_lambda": result["selected_direct"]["lam"], "selected_name": result["selected_direct"]["name"], "radius": result["radius"], "historical_accepted": result["accepted"], "TRAIN_worlds": result["training_worlds"], "TRAIN_rows": result["training_rows"], "VAL_worlds": result["validation_worlds"], "VAL_rows": result["validation_rows"], "training_targets": "Original collected known finite environment CTMC + TRAIN-fitted decoder teacher q; not checkpoint-own-law targets.", "selection": "Highest original-VAL exact declared-law utility, then smaller masked Q error, then smaller delta norm; acceptance improvement > .005 as pinned source.", "scope": "This is a prior learned/statistically fitted readout, not the untouched original trained endpoint or a new result of this session."},
        "independent_historical_binding": {"A_head_in_before_test_matches_trained_words": True, "C_head_in_before_test_matches_derived_words": True, "reconstruct_C_from_trained_and_saved_head_matches_historical_model_SHA": True, "compact_serialization_matches_current_baseline_every_byte": True, "later_C_gzip_matches_historical_pretty_json_every_byte": True},
        "source_files": [{"path": p, "bytes": (ROOT / p).stat().st_size, "sha256": sha((ROOT / p).read_bytes())} for p in sources],
        "no_new_scientific_evaluation": {"model_forwards": 0, "optimizer_calls": 0, "teacher_or_policy_DP_calls": 0, "new_worlds": 0},
        "correction": "Historical plans/receipts using original for d64fe refer to their frozen research input, not original trained608e. Relative-to-d64 comparisons remain bound to the same bytes and law; they do not establish gains relative to trained608e. Original plans, candidates, raw evidence and failed checks remain unchanged.",
    }
    path = Path(__file__).resolve().parent / "BASELINE_LINEAGE_AUDIT.json"
    raw = encoded(report, pretty=True)
    assert path.read_bytes() == raw, "historical lineage report does not reproduce exactly"
    print(json.dumps({"path": str(path), "bytes": len(raw), "sha256": sha(raw), "changed_words": len(changed), "reconstruction": "exact"}))


if __name__ == "__main__":
    main()
