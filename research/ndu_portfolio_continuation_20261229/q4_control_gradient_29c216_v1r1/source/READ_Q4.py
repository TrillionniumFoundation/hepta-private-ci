"""Separate complete saved reader; no graph builder or producer math imports."""
import argparse
import q4_read_exact as R
from q4_read_suite import verify, points, math_filenames
from q4_read_negatives import verify as verify_negatives, REGISTRY_SHA
from q4_saved_origin import read_origin, complete_files
from q4_bounded_runtime import dispatch, encoded, parsed, pin, read_file, need


def body(runtime):
    runtime.clock.work_phase = "saved-origin"
    root, before, metadata, directories = read_origin(runtime)
    reads = {}
    def raw(name):
        runtime.clock.work()
        need(name in before and "/" not in name, "A complete registered root artifact")
        data, state = read_file(root / name)
        need(pin(data) == before[name]["pin"] and state == before[name]["token"], "Stable original during saved audit")
        reads[name] = before[name]
        return data
    def load(name):
        return R.unpack(R.E.parse(raw(name), 32 << 20))
    input_raw = raw("FIXED_INPUTS.original.json")
    installed_input, _ = read_file(runtime.source / "FIXED_INPUTS.json", 65536)
    need(input_raw == installed_input, "Actual full physical input equals frozen new source input")
    registry_raw = raw("MUTATIONS.original.json")
    installed_registry, _ = read_file(runtime.source / "MUTATIONS.json", 65536)
    need(registry_raw == installed_registry and pin(registry_raw)["sha256"] == REGISTRY_SHA,
         "Complete frozen sixteen-negative registry")
    runtime.emit("FIXED_INPUTS.original.json", input_raw)
    runtime.emit("MUTATIONS.original.json", registry_raw)
    registry = points(input_raw)
    index = parsed(raw("MATH_INDEX.json"))
    R.fields(index, ("schema", "files", "registered_points", "summary_file", "source_only_prior"), "math_index")
    R.equal(index["schema"], "ndu.q4.math-index.v1", "math_index.schema")
    R.equal(index["registered_points"], tuple(n for n, theta in registry), "math_index.registry")
    R.equal(index["summary_file"], "SUMMARY.json", "math_index.summary")
    R.equal(index["source_only_prior"], True, "math_index.prior_scope")
    need(type(index["files"]) is list and len(index["files"]) == 40, "Forty complete mathematical artifacts")
    names = []
    for row in index["files"]:
        R.fields(row, ("file", "pin"), "math_index.entry")
        name = row["file"]
        need(type(name) is str and name in math_filenames() and name not in names, "Unique full math file")
        need(R.E.same(row["pin"], before[name]["pin"]),
             "Each complete math file and typed pin joined to producer manifest")
        names.append(name)
    need(set(names) == set(math_filenames()), "No omitted mathematical original")
    runtime.clock.work_phase = "saved-math"
    math_review = verify(input_raw, load, runtime.clock.work)
    need(set(math_filenames()) <= set(reads), "Every mathematical artifact fully consumed")
    runtime.emit("MATH_REVIEW.json", encoded(R.pack(math_review)))
    negative_index = parsed(raw("NEGATIVE_INDEX.json"))
    def negative_phase(name):
        runtime.clock.work_phase = "saved-negative/" + name
    negative_review = verify_negatives(registry_raw, negative_index, raw, runtime.clock.work, negative_phase)
    runtime.emit("NEGATIVE_REVIEW.json", encoded(negative_review))
    producer_result = parsed(metadata["RESULT.json"])
    R.equal(producer_result, {
        "schema": "ndu.q4.producer-result.v1", "passed": True,
        "meaning": "All producer originals complete; independent saved admission still required",
        "math_index": before["MATH_INDEX.json"]["pin"], "summary": before["SUMMARY.json"]["pin"],
        "negative_index": before["NEGATIVE_INDEX.json"]["pin"], "negative_count": 16,
        "negative_status": "CREATED_NOT_VERIFIED", "input_points": 13, "complete_value_tables": 18,
        "actual_admission": None, "trained_real_model_or_media": False}, "producer.result")
    runtime.clock.work_phase = "saved-final-revalidation"
    final_names, final_directories = complete_files(root)
    need(final_names == set(before) and final_directories == directories, "Producer namespace remains exactly unchanged")
    after = {}
    for name in sorted(final_names):
        runtime.clock.work()
        data, state = read_file(root / name)
        record = {"pin": pin(data), "token": state}
        need(record == before[name], "Every complete original unchanged after mathematical consumption")
        after[name] = record
    runtime.emit("PRODUCER_FULL_BEFORE.json", encoded(before))
    runtime.emit("PRODUCER_FULL_AFTER.json", encoded(after))
    runtime.emit("PRODUCER_CONSUMED.json", encoded({"root": str(root), "files": reads,
                 "scope": "All producer bytes remain in the immutable producer directory; no lossy copy or summary replaces them"}))
    return {"schema": "ndu.q4.saved-result.v1", "passed": True,
            "math_review": runtime.written["MATH_REVIEW.json"],
            "negative_review": runtime.written["NEGATIVE_REVIEW.json"],
            "producer_result": before["RESULT.json"]["pin"],
            "producer_manifest": before["OUTPUT_MANIFEST.json"]["pin"],
            "complete_graphs": 13, "complete_value_tables": 18, "negative_count": 16,
            "all_positive_square_pairs": 3149, "new_root_constructions": 0,
            "producer_or_physical_model_imports": 0,
            "gradient": R.pack(math_review["gradient"]), "actual_outer_admission": None,
            "real_media_training_claimed": False}


def main():
    parser = argparse.ArgumentParser()
    for name in ("out", "source-sha", "review", "review-sha", "producer"):
        parser.add_argument("--" + name, required=True)
    return dispatch("reader", parser.parse_args(), body)


if __name__ == "__main__":
    raise SystemExit(main())
