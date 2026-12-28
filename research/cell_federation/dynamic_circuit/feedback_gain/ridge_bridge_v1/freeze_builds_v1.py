"""Bind both actual compiled leaves and binaries without importing or invoking them."""
import json
from pathlib import Path

PINS = {
    "owner": {
        "binary_bytes": 1007136,
        "binary_sha256": "4483a4cbcb79a829441bbaa83beffb8def2c9ffb3ee88d1a6bd6d1eb2e14d817",
        "receipt_sha256": "22cb62369238145c621eb08971ba2ed40d5041ef3e4a0a35cc3a4118cbd3b272",
        "source_manifest_sha256": "94e6577a9cb69e249070d85f3a2f10d11f9e00548728e185bd4d3c97a373c82f",
        "wrapper_commit": "02f076b5e348c1974af9ed8ee6f29d9100a7917d"
    },
    "producer": {
        "binary_bytes": 985072,
        "binary_sha256": "328171f54e2ab4a85e2a6e88c6f901105293cc7e4ff24e5cb47b68ae08b57fe0",
        "receipt_sha256": "6d767888e008ca70a226329e2ca346416c1c040454c01b9ed2829db10d7c2912",
        "source_manifest_sha256": "7c7d3065f8f485922bb92b699b6abd56b69d5dd2a55fda4e0749b8c260659727",
        "wrapper_commit": "aa0dbca8513af19d8ca76034e81e71a8abe8548c"
    }
}
EXPECTED_INPUT_COUNTS = {"owner":263, "producer":264}


def retain_build(kind, receipt_path, pin_path, output, bound, helper, require, sha):
    expected = PINS[kind]
    build_raw, pin_raw = receipt_path.read_bytes(), pin_path.read_bytes()
    build, pin = json.loads(build_raw), json.loads(pin_raw)
    require(pin == expected and sha(build_raw) == pin["receipt_sha256"],
            "actual_"+kind+"_compiled_pins")
    schema = ("hepta.editable-feedback.rust-build.v1" if kind == "owner"
              else "hepta.memory-ridge.producer.rust-build.v1")
    require(build["schema"] == schema and build["status"] == "passed"
        and build["api_commit"] == "08e013ee3bb077a906c60fa9c4798ada5dadbebc"
        and build["wrapper_commit"] == pin["wrapper_commit"]
        and build["source_and_locks_unchanged"] is True
        and build["source_before"] == build["source_after"]
        and build["build"]["exit_code"] == 0 and build["build"]["terminal_confirmed"]
        and build["model_calls"] == build["tests_executed"] == build["binary_invocations"] == 0,
        "actual_"+kind+"_successful_compile_only")
    manifest_path = Path(build["source_manifest_path"])
    compiled_raw = manifest_path.read_bytes()
    require(sha(compiled_raw) == pin["source_manifest_sha256"],
            "actual_"+kind+"_compiled_manifest")
    compiled = json.loads(compiled_raw)
    require(compiled["api_commit"] == "08e013ee3bb077a906c60fa9c4798ada5dadbebc"
        and compiled["wrapper_commit"] == pin["wrapper_commit"]
        and len(compiled["compiled_inputs"]) == EXPECTED_INPUT_COUNTS[kind],
        "actual_"+kind+"_compiled_source_scope")
    binary_path = Path(build["binary"]["path"])
    directory = output/kind
    directory.mkdir()
    for path, category, name in (
            (receipt_path, "compiled-build", "BUILD.json"),
            (pin_path, "build-pin", "BUILD_PIN.json"),
            (manifest_path, "compiled-manifest", "SOURCES.json"),
            (binary_path, "native-binary", binary_path.name)):
        row = helper.file_record(path)
        if category == "native-binary":
            require(row["bytes"] == pin["binary_bytes"] and row["sha256"] == pin["binary_sha256"],
                    "actual_"+kind+"_binary")
        bound.append(dict(**row, category=kind+"-"+category))
        helper.write_bytes_new(directory/name, helper.checked_file(path, row))
    for item in compiled["compiled_inputs"]:
        path = Path(compiled["leaf"])/item["path"]
        raw = helper.checked_file(path, item)
        bound.append(dict(path=str(path), bytes=len(raw), sha256=sha(raw),
                          category=kind+"-compiled-input"))
        destination = directory/"compiled-inputs"/item["path"]
        destination.parent.mkdir(parents=True, exist_ok=True)
        helper.write_bytes_new(destination, raw)
    helper_row = compiled["execution_helper"]
    raw = helper.checked_file(helper_row["path"], helper_row)
    bound.append(dict(**helper.file_record(helper_row["path"]), category=kind+"-compiled-helper"))
    helper.write_bytes_new(directory/"COMPILE_HELPER.py", raw)
    return dict(**pin, actual_compiled_inputs=len(compiled["compiled_inputs"]),
        compiled_manifest_path=str(manifest_path), actual_binary_path=str(binary_path),
        source_before_after_equal=True, new_builds=0, new_predictions=0)
