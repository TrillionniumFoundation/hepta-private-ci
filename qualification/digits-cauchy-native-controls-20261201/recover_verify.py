"""Recover and verify captured native controls; never execute a model or test."""
import base64
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import sys
import time
import zipfile

EXPECTED_ARCHIVE_SHA256 = "c1ad336bda92ba47fbc4472817adbac328053353f264d25e87d086459386c936"
EXPECTED_ARCHIVE_BYTES = 139478

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def main():
    started = time.perf_counter()
    source = Path(__file__).resolve().parent
    output = Path(sys.argv[1])
    output.mkdir(parents=True, exist_ok=False)
    metadata = json.loads((source / "ARCHIVE.json").read_bytes())
    if [part["name"] for part in metadata["parts"]] != [
            f"native-controls.zip.b64.part{index:02d}" for index in range(4)]:
        raise ValueError("part names/order")
    encoded = []
    for part in metadata["parts"]:
        raw = (source / part["name"]).read_bytes()
        if len(raw) != part["bytes"] or digest(raw) != part["sha256"]:
            raise ValueError("part identity")
        encoded.append(raw)
    archive = base64.b64decode(b"".join(encoded), validate=True)
    if len(archive) != EXPECTED_ARCHIVE_BYTES or digest(archive) != EXPECTED_ARCHIVE_SHA256:
        raise ValueError("fixed archive identity")
    with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
        names = bundle.namelist()
        if len(names) != 75 or len(set(names)) != 75:
            raise ValueError("member count/duplicate")
        for info in bundle.infolist():
            path = PurePosixPath(info.filename)
            if path.is_absolute() or ".." in path.parts or info.is_dir() or (info.external_attr >> 16) & 0o170000 != 0o100000:
                raise ValueError("member path/type")
        if sum(item.file_size for item in bundle.infolist()) > 2000000:
            raise ValueError("uncompressed bound")
        manifest_raw = bundle.read("MANIFEST.json")
        if manifest_raw != (source / "MANIFEST.json").read_bytes():
            raise ValueError("external manifest differs")
        manifest = json.loads(manifest_raw)["files"]
        if len(manifest) != 74 or set(names) != set(manifest) | {"MANIFEST.json"}:
            raise ValueError("complete manifest relation")
        for name, expected in manifest.items():
            raw = bundle.read(name)
            if len(raw) != expected["bytes"] or digest(raw) != expected["sha256"]:
                raise ValueError("member identity: " + name)
        def data(name):
            return json.loads(bundle.read(name))
        failed = data("stage1-verification/RESULT.json")
        if failed["status"] != "failed" or failed["records"][-1]["exit_code"] != 101:
            raise ValueError("original failure record")
        if b"E0277" not in bundle.read("stage1-verification/logs/encoder-controls.log"):
            raise ValueError("original compiler diagnostic")
        stages = ("stage1-corrected-verification", "stage2-verification", "stage2-protocol-controls")
        expected_counts = [
            ("stage1-corrected-verification/logs/encoder-controls.log", 3),
            ("stage1-corrected-verification/logs/original-crate-and-harness.log", 242),
            ("stage2-verification/logs/example-controls.log", 3),
            ("stage2-verification/logs/original-crate.log", 239),
            ("stage2-protocol-controls/logs/example-controls.log", 3),
        ]
        for name, count in expected_counts:
            if f"{count} tests run: {count} passed, 0 skipped".encode() not in bundle.read(name):
                raise ValueError("actual test summary: " + name)
        for stage in stages:
            result = data(stage + "/RESULT.json")
            if result["status"] != "passed" or any(row["exit_code"] for row in result["records"]):
                raise ValueError("stage completion")
            if result["model_candidate_scoring"] or result["public_dataset_read"] or result["tests_after_fix_or_format"]:
                raise ValueError("execution scope")
            commands = [row["name"] for row in result["records"]]
            fix = commands.index("scoped-fix")
            if commands.index("final-format") <= fix or any("control" in name or "crate" in name for name in commands[fix + 1:]):
                raise ValueError("verification/tool order")
        final_pins = data("stage2-protocol-controls/RESULT.json")["files"]
        for name, pin in final_pins.items():
            if digest(bundle.read("published-source/" + name)) != pin["sha256"]:
                raise ValueError("published source identity")
        for stage, mapping in [
            ("stage1-verification", {
                "encoder.rs": "source-epochs/stage1-initial/encoder.rs",
                "encoder_tests.rs": "source-epochs/stage1-initial/encoder_tests.rs",
                "kernel_router_encoder.rs": "source-epochs/stage1-initial/kernel_router_encoder.rs"}),
            ("stage1-corrected-verification", {
                "encoder.rs": "source-epochs/stage1-corrected/encoder.rs",
                "encoder_tests.rs": "source-epochs/stage1-initial/encoder_tests.rs",
                "kernel_router_encoder.rs": "source-epochs/stage1-initial/kernel_router_encoder.rs"}),
        ]:
            for name, expected in data(stage + "/PRE_TOOL_SOURCE.json").items():
                if digest(bundle.read(mapping[PurePosixPath(name).name])) != expected:
                    raise ValueError("pre-tool source: " + stage)
        for name, expected in data("stage2-verification/PRE_TOOL_SOURCE.json")["files"].items():
            if digest(bundle.read("stage2-verification/pre-tool-source/" + name)) != expected:
                raise ValueError("stage2 pre-tool source")
    (output / "native-controls.zip").write_bytes(archive)
    result = dict(status="passed", archive_sha256=digest(archive), archive_bytes=len(archive),
        members=75, manifest_entries=74, original_compilation_failure_retained=True,
        successful_test_log_summaries=expected_counts, published_and_pre_tool_sources_verified=True,
        models_executed=False, tests_rerun=False, wall_seconds=time.perf_counter() - started)
    (output / "READBACK.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result), flush=True)

if __name__ == "__main__":
    main()
