"""Run original-source regression failures, then fixed production-crate tests."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import time
import xml.etree.ElementTree as ET

ROOT = Path.cwd()
WORK = ROOT / "repo/codex-rs"
JUST = Path("/home/qq/hepta-head-bank-3aaa-20261226/bin/just")
ARCHIVE_SHA = "062f79486ed4438ee962f11114dc4d38171bac9c655ef71f37660c2b23ea3df4"
EXPECTED_FAILURES = {
    "generator_v3::context_tests::empty_signals_reject_another_policy_artifact",
    "generator_v3::context_tests::empty_signals_reject_another_policy_window_id",
    "generator_v3::context_tests::empty_signals_reject_another_policy_window_digest",
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    archive = ROOT / "context-workspace.tar.gz"
    if sha(archive) != ARCHIVE_SHA:
        raise ValueError("archive digest mismatch")
    if sha(JUST) != "3ad66571feae522db2cad31b9613bf21035b8a06d2738d6fc8fe6089856f2042":
        raise ValueError("just digest mismatch")
    if WORK.exists():
        raise ValueError("execution workspace must be new")
    with tarfile.open(archive) as bundle:
        for entry in bundle.getmembers():
            path = Path(entry.name)
            if not entry.isfile() or path.is_absolute() or ".." in path.parts:
                raise ValueError("unexpected archive entry")
        bundle.extractall(ROOT)
    env = {**os.environ, "RUSTUP_TOOLCHAIN": "1.96.0", "RUSTUP_AUTO_INSTALL": "0",
           "CARGO_BUILD_JOBS": "1", "CARGO_TARGET_DIR": str(ROOT / "target"),
           "TMPDIR": str(ROOT / "tmp"), "CARGO_NET_OFFLINE": "true",
           "PATH": str(Path.home() / ".cargo/bin") + ":" + os.environ["PATH"]}
    manifest = json.loads((WORK / "SOURCE_MANIFEST.json").read_text())
    untouched = [item for item in manifest["source_files"] if item["workspace_path"] != "hepta-plasticity/src/generator_v3.rs"]
    if not all(sha(WORK / item["workspace_path"]) == item["sha256"] for item in untouched):
        raise ValueError("untouched production source differs")
    receipt = {"source_revision": manifest["repository_revision"], "commands": [],
               "archive_sha256": ARCHIVE_SHA, "untouched_source_files": len(untouched),
               "test_entrypoint": "just test -> exact pinned scripts/run-nextest.py -> cargo nextest",
               "isolation": "Two production crates plus reference transport; own target/tmp; one build job."}

    def save():
        (ROOT / "REGRESSION_RECEIPT.json").write_text(json.dumps(receipt, indent=2) + "\n")

    def run(stage, command, expected=0):
        started = time.monotonic()
        result = subprocess.run(command, cwd=WORK, env=env, text=True, capture_output=True, timeout=300)
        record = dict(stage=stage, argv=command, exit_code=result.returncode, stdout=result.stdout,
                      stderr=result.stderr, elapsed_seconds=time.monotonic() - started)
        receipt["commands"].append(record)
        save()
        print(json.dumps(record), flush=True)
        if result.returncode != expected:
            raise RuntimeError(f"{stage}: expected {expected}, observed {result.returncode}")

    def junit(stage):
        source = WORK / "target/nextest/local/junit.xml"
        target = ROOT / (stage + ".junit.xml")
        shutil.copyfile(source, target)
        cases = ET.fromstring(target.read_bytes()).findall(".//testcase")
        failures = [case.attrib["name"] for case in cases if case.find("failure") is not None]
        return {"cases": len(cases), "failures": failures, "sha256": sha(target)}

    run("rust-version", ["rustc", "--version", "--verbose"])
    run("nextest-version", ["cargo", "nextest", "--version"])
    run("format-red-tests", [str(JUST), "fmt"])
    receipt["red_generator_sha256"] = sha(WORK / "hepta-plasticity/src/generator_v3.rs")
    receipt["regression_tests_sha256"] = sha(WORK / "hepta-plasticity/src/generator_v3_context_tests.rs")
    run("original-regressions", [str(JUST), "test", "--locked", "-p", "codex-hepta-plasticity",
                                 "-E", "test(generator_v3::context_tests::)", "--retries", "0"], expected=100)
    receipt["original"] = junit("original")
    if receipt["original"]["cases"] != 6 or set(receipt["original"]["failures"]) != EXPECTED_FAILURES:
        save()
        raise RuntimeError("original source did not fail exactly the three required regressions")
    shutil.copyfile(ROOT / "patches/generator_v3.rs", WORK / "hepta-plasticity/src/generator_v3.rs")
    run("format-fixed-source", [str(JUST), "fmt"])
    receipt["fixed_generator_sha256"] = sha(WORK / "hepta-plasticity/src/generator_v3.rs")
    run("fixed-production-crate", [str(JUST), "test", "--locked", "-p", "codex-hepta-plasticity", "--retries", "0"])
    receipt["fixed"] = junit("fixed")
    if receipt["fixed"]["failures"] or not all(sha(WORK / item["workspace_path"]) == item["sha256"] for item in untouched):
        raise RuntimeError("fixed tests/source identity failed")
    receipt["status"] = "passed"
    save()
    print(json.dumps({"status": "passed", "original": receipt["original"], "fixed": receipt["fixed"]}), flush=True)


if __name__ == "__main__":
    main()
