"""Project saved sampler bytes; no original scientific function is imported."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

PUBLICATION = "f7f630348e9f8c237b5b693fc71a9f2d60744739"
RAW_MANIFEST_SHA = "69fa2ce8d8c46bc4688276fdcf52f23729b54bcfd5120506417c72180cde302b"
FREEZE_SHA = "d63b42bb250c6a67a793a04fca5efb54936f3893db85e647ecaf6fa73b27d985"
MAPPING = {
    "/home/qian-qi/.cache/ndu-omni-hf-source-282018167c22-v1/generation_utils.py": "upstream/generation_utils.py",
    "/home/qian-qi/.cache/hepta-ndu-omni-sampler-282018167c22-v1/source/torch_cases.py": "qualification/torch_cases.py",
}


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def public(value):
    if isinstance(value, dict):
        return {k: public(v) for k, v in value.items()}
    if isinstance(value, list):
        return [public(v) for v in value]
    if isinstance(value, str):
        for old, new in MAPPING.items():
            value = value.replace(old, new)
    return value


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--collection", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run, execution = args.collection / "run", args.collection / "execution"
    raw_manifest = (run / "MANIFEST.json").read_bytes()
    assert identity(raw_manifest)["sha256"] == RAW_MANIFEST_SHA
    manifest = json.loads(raw_manifest)
    assert manifest["output_complete"] is True and len(manifest["files"]) == 66
    before = {n: identity((run / n).read_bytes()) for n in manifest["files"]}
    assert before == manifest["files"] and sum(v["bytes"] for v in before.values()) == 841489
    outer = json.loads((run / "RESULT.json").read_bytes())
    inner = json.loads((run / "inner/RESULT.json").read_bytes())
    terminal_raw = json.loads((execution / "TOOL_TERMINAL.private.json").read_bytes())
    terminal = terminal_raw.get("structuredContent") or json.loads(next(x["text"] for x in terminal_raw["content"] if x["type"] == "text"))
    assert terminal["exit_code"] == outer["exit_code"] == inner["exit_code"] == 0
    assert outer["passed"] is True and outer["wait_confirmed"] is True
    assert outer["actual_popen_wait_return"] == 0 and outer["descendant_cleanup"]["final_waitid"] == "ECHILD"
    assert outer["descendant_cleanup"]["complete"] and outer["descendant_cleanup"]["observed"] == []
    assert outer["identity_before"] == outer["identity_after"] and len(outer["identity_before"]["files"]) == 26
    assert outer["source_freeze_sha256"] == FREEZE_SHA and outer["source_publication"] == PUBLICATION
    torch_cases = [public(json.loads((run / f"inner/torch/case_{i:03}.json").read_bytes())) for i in range(1, 10)]
    torch_checks = [json.loads((run / f"inner/torch_checks/case_{i:03}.json").read_bytes()) for i in range(1, 10)]
    fractions = [json.loads((run / f"inner/fraction/case_{i:03}.json").read_bytes()) for i in range(36)]
    assert len(torch_cases) == 9 and sum(row["spy_forwards"] for row in torch_cases) == 14
    assert sum(row["atom_count"] for row in fractions) == 144
    grouped = {s: [row for row in fractions if row["selector"] == s] for s in sorted({r["selector"] for r in fractions})}
    environment = json.loads((run / "inner/RUNTIME_ENVIRONMENT.json").read_bytes())
    summary = dict(schema="hepta.omni.sampler.public-results.v1", passed=True,
        source_publication=PUBLICATION, source_freeze_sha256=FREEZE_SHA,
        actual_job=terminal["job_id"], terminal={k: terminal[k] for k in
            ("state", "exit_code", "output_complete", "output_durable", "terminal_publication_confirmed", "timed_out")},
        actual_popen_wait_return=outer["actual_popen_wait_return"], wait_confirmed=outer["wait_confirmed"],
        cleanup={k: outer["descendant_cleanup"][k] for k in ("complete", "final_waitid", "observed", "live_polls")},
        identities_before_after_equal=True, identity_count=26,
        fraction={"cases":36,"atoms":144,"sampled_biased":sum(r["selector"]=="sampled_confidence" and not r["zero_bias"] for r in fractions),
            "sampled_accidental_zero_bias":sum(r["selector"]=="sampled_confidence" and r["zero_bias"] for r in fractions),
            "fixed_selector_unbiased":sum(r["selector"]!="sampled_confidence" and r["zero_bias"] for r in fractions)},
        torch={"cases":9,"sample_method_calls":8,"standalone_sample_tokens_calls":1,"spy_forwards":14,
            "expected_broadcast_failures":1,"injected_categorical_failures":1},
        environment={k: environment[k] for k in ("python","torch","platform","libc","torch_threads","torch_interop_threads",
            "numpy_imported_transitively","original_model_module_imported","real_weights_loaded","source_extraction_only")},
        timing_seconds={"outer_lifecycle":outer["elapsed_seconds"],"inner_complete_qualification":inner["elapsed_seconds"]},
        real_model_forwards=0, training_updates=0, dataset_rows=0, scientific_rerun_for_projection=False,
        raw={"files":67,"bytes":851247,"outer_manifest_sha256":RAW_MANIFEST_SHA},
        library_package={"filename":"Hepta_Omni_Sampler_Qualification_20261221.private.tar.xz","members":94,"bytes":102204,
            "sha256":"5c747e7c92cc6437b19c899056e6ab467510b3603eca3cbf755de89158202f10"})
    compact = [dict(case=c["case"], output=c["output"], history=c["history"], error=c["error"],
                    helper_counts=c["helper_counts"], check=k, fault_injection=c["fault_injection"])
               for c, k in zip(torch_cases, torch_checks)]
    outputs = {"SUMMARY.json":encoded(summary), "TORCH_SUMMARY.json":encoded(compact),
        "TORCH_CASES.json.gz":gzip.compress(encoded(torch_cases), mtime=0),
        "FRACTION_SUMMARY.json":encoded({s:[{k:v for k,v in row.items() if k!="atoms"} for row in rows] for s,rows in grouped.items()}),
        "FRACTION_CASES.json.gz":gzip.compress(encoded(grouped), mtime=0),
        "ORIGINAL_OUTER_MANIFEST.json":raw_manifest,
        "ORIGINAL_INNER_MANIFEST.json":(run / "inner/MANIFEST.json").read_bytes(),
        "PUBLIC_SCOPE.json":encoded(dict(projection_source=identity(Path(__file__).read_bytes()),
            all_saved_numerical_case_fields_retained=True, case_records_path_aliases={
                "upstream_source":"upstream/generation_utils.py", "qualification_wrapper":"qualification/torch_cases.py"},
            gzip_is_lossless_json=True, private_tool_nonce_and_capabilities_omitted=True,
            original_raw_unchanged=True, no_original_oracle_or_torch_called=True))}
    for name, raw in outputs.items():
        content = gzip.decompress(raw) if name.endswith(".gz") else raw
        assert b"launch_nonce" not in content and b"/home/" not in content and b"/workspace/" not in content
        with (args.output / name).open("xb") as stream:
            stream.write(raw)
    after = {n: identity((run / n).read_bytes()) for n in manifest["files"]}
    assert before == after and (run / "MANIFEST.json").read_bytes() == raw_manifest
    print(json.dumps(dict(passed=True, public_output_files=len(outputs), raw_files_verified=67,
        raw_bytes=851247, scientific_execution=False)))


if __name__ == "__main__":
    main()
