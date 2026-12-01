"""Read the fixed failed artifact and Git source; execute no archived code."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import xml.etree.ElementTree as ET
import zipfile


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def git_blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--git-source", type=Path, required=True)
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()
root = Path(__file__).resolve().parent
head = "667c4f0f7e91c7357901d6abe7963979b98809c0"
product = "8e58ace3d2ee57be12afee80e8b497da65fb0f48"
tree = "4f4f3d2d6ff4b3e91148b197fcf9eb016f36ffe9"
expected_sha = "f5594b12c701f9eb9688650e28d49f45485481222722744851afc0e80522d6be"
raw = (root / "ORIGINAL.zip").read_bytes()
require(len(raw) == 409290 and digest(raw) == expected_sha, "original ZIP identity")
base = "native-cli-record-capture/"
with zipfile.ZipFile(root / "ORIGINAL.zip") as archive:
    names = archive.namelist()
    require(len(names) == len(set(names)) == 30, "ZIP member inventory")
    require(sum(row.file_size for row in archive.infolist()) <= 32 * 1024 * 1024,
            "ZIP expanded bound")
    for name in names:
        path = PurePosixPath(name)
        require(not path.is_absolute() and ".." not in path.parts and "\\" not in name,
                "unsafe archive member")
    manifest = json.loads(archive.read(base + "MANIFEST.json"))
    require(set(names) == {base + name for name in manifest} |
            {base + "MANIFEST.json", "capture-tmp-controls.log"}, "manifest coverage")
    for name, identity in manifest.items():
        body = archive.read(base + name)
        require(len(body) == identity["bytes"] and digest(body) == identity["sha256"],
                "manifest member differs: " + name)
    require(archive.read("capture-tmp-controls.log") == archive.read(base + "TEMP_CONTROLS.log"),
            "duplicate control log differs")

    def read_json(name):
        return json.loads(archive.read(base + name))

    source = read_json("SOURCE.json")
    require(source["commit"] == head and source["product_source"] == product and
            source["tree"] == tree, "source epoch binding")
    def git(*argv):
        return subprocess.check_output(["git", "--no-replace-objects", *argv], cwd=args.git_source)
    require(git("rev-parse", head + "^{tree}").decode().strip() == tree, "actual Git tree")
    compared = []
    for name, expected in source["files"].items():
        body = git("cat-file", "blob", head + ":" + name)
        require(digest(body) == expected, "reported source hash differs from actual Git: " + name)
        compared.append(dict(path=name, bytes=len(body), sha256=expected, git_blob_sha=git_blob(body)))
    require(len(compared) == 506, "selected source denominator")
    pins_path = "qualification/native-cli-record-capture-20261201-fadf/SOURCE_PINS.json"
    require(json.loads(git("cat-file", "blob", head + ":" + pins_path)) == source["source_pins"],
            "archived selected pin document differs from Git")
    execution = read_json("EXECUTION.json")
    require(execution["status"] == "incomplete" and not execution["preservation_errors"],
            "original failure status or preservation errors")
    require([row["name"] for row in execution["commands"]] ==
            ["preflight-format", "fixture-binaries", "cargo-metadata",
             "prepare-test-target-binaries", "all-seven-original-packages"], "command phases")
    require([row["exit_code"] for row in execution["commands"]] == [0, 0, 0, 0, 100],
            "original command outcomes")
    require(execution["original_exception"]["message"] == "complete original package command failed",
            "failure stage")
    frozen = read_json("FIXTURE_BINARIES.json")
    require(set(frozen) == {"codex", "hepta-infer-worker", "test_final_use_issuer"}, "three binaries")
    require(read_json("AFTER_NATIVE_TESTS.json") == frozen, "post-test binary identity")
    issuer = archive.read(base + "FROZEN_test_final_use_issuer.bin")
    require(len(issuer) == frozen["test_final_use_issuer"]["bytes"] and
            digest(issuer) == frozen["test_final_use_issuer"]["sha256"], "retained issuer bytes")
    bindings = read_json("NEXTEST_WORKER_BINDINGS.json")
    require(bindings["binary_metadata_sha256"] == digest(archive.read(base + "NEXTEST_BINARIES.json")),
            "nextest metadata binding")
    metadata = read_json("NEXTEST_BINARIES.json")
    actual_entries = metadata["rust-build-meta"]["non-test-binaries"][bindings["package_id"]]
    for name, entry in bindings["entries"].items():
        require(entry in actual_entries and entry["name"] == name and entry["kind"] == "bin-exe",
                "actual non-test binary entry")
    require(set(bindings["entries"]) == {"test_final_use_issuer", "hepta-infer-worker"},
            "non-test binary binding denominator")
    cases = list(ET.fromstring(archive.read(base + "ORIGINAL.junit.xml")).iter("testcase"))
    identities = [(case.get("classname"), case.get("name")) for case in cases]
    require(len(cases) == len(set(identities)) == 1207, "unique original JUnit cases")
    failed = [dict(classname=c.get("classname"), name=c.get("name"),
                   failure=c.find("failure").text, stderr=c.findtext("system-err"))
              for c in cases if c.find("failure") is not None]
    require(len(failed) == 4 and not any(c.find("error") is not None or
            c.find("skipped") is not None for c in cases), "original JUnit failures")
    log = archive.read(base + "logs/all-seven-original-packages.log").decode()
    summary = re.findall(r"Summary \[[^\]]+\] 1207 tests run: 1203 passed, 4 failed, 13 skipped", log)
    require(len(summary) == 1, "original nextest complete summary")
    cleanup = read_json("TEMP_ROOT.json")
    require(cleanup["cleaned"] is True and cleanup["root_exists"] is False and
            cleanup["cleanup_error"] is None, "owned temporary cleanup")
    require(read_json("CHANGED_PATHS.json") == [] and
            not archive.read(base + "FINAL_DIFF.patch") and not archive.read(base + "INDEX_DIFF.patch"),
            "original source diffs")
    original_log = gzip.decompress((root / "FULL_JOB.log.gz").read_bytes())
    require(len(original_log) == 134685 and
            digest(original_log) == "6f927e2bf3871d956068b9314bbaee429534306e6a6e289757e5dd41b358b999" and
            git_blob(original_log) == "b0774700c13e2a4eed22921b2bd40494dbb7dc6b", "job log gzip bytes")
    result = dict(status="verified_original_failure", run=46631150649, job=142585715083,
                  artifact_id=15480146984, artifact_bytes=len(raw), artifact_sha256=expected_sha,
                  artifact_git_blob_sha=git_blob(raw), head=head, tree=tree, product_source=product,
                  zip_members=len(names), manifest_members=len(manifest), selected_git_sources=len(compared),
                  counts=dict(passed=1203, failed=4, skipped=13), failures=failed,
                  fix_and_final_fmt_executed=False, post_test_binary_identity=frozen, cleanup=cleanup,
                  original_full_job_bytes=len(original_log), original_full_job_sha256=digest(original_log),
                  original_full_job_git_blob_sha=git_blob(original_log),
                  selected_source_byte_scope="Actual Git bytes match all 506 archived reported hashes; source bytes are not copied into this ZIP.",
                  binary_byte_scope="Only frozen issuer bytes retained; Codex and worker identities are hashes and sizes.",
                  native_model_or_archive_code_executed_by_reader=False,
                  reader_git_blob_sha=git_blob(Path(__file__).read_bytes()), compared_sources=compared)
    args.output.open("x").write(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k not in {"compared_sources", "failures"}}))
