"""Receive the already-downloaded numeric CI archive without replaying its workload."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import stat
import sys
import time
import zipfile
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent
EXPECTED_SHA = "21d9ee125d13ecddbe3b6adbe61947e90fc99f53f6adaa0f76b9d2402bbca2ac"
def need(ok, message):
    if not ok:
        raise ValueError(message)
def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}
def main():
    started = time.monotonic()
    raw = (ROOT / "original.zip").read_bytes()
    need(len(raw) == 1501252 and identity(raw)["sha256"] == EXPECTED_SHA, "archive identity")
    blobs = {}
    with zipfile.ZipFile(ROOT / "original.zip") as z:
        infos = z.infolist()
        need(len(infos) == 358 and sum(i.file_size for i in infos) == 5702132, "fixed complete archive shape")
        for i in infos:
            p = PurePosixPath(i.filename)
            need(not p.is_absolute() and ".." not in p.parts and str(p) == i.filename and "\\" not in i.filename, "member path")
            need(not i.is_dir() and not stat.S_ISLNK(i.external_attr >> 16) and i.filename not in blobs and i.file_size <= 2097152, "regular unique bounded member")
            blobs[i.filename] = z.read(i)
    ids = {name: identity(data) for name, data in blobs.items()}
    manifest = json.loads(blobs["gate/artifact_manifest.json"])["files"]
    outer = {"setup/rustup.stderr", "setup/rustup.stdout", "workflow_metadata.sha256", "workflow_context.json", "workflow_steps.json"}
    need(len(manifest) == 352 and {"gate/" + k for k in manifest} | {"gate/artifact_manifest.json"} | outer == set(blobs), "exact manifest and outer members")
    for name, claimed in manifest.items():
        need(ids["gate/" + name] == claimed, "member complete identity")
    checksum_lines = blobs["workflow_metadata.sha256"].decode().splitlines()
    need(len(checksum_lines) == 2, "outer checksum count")
    for line in checksum_lines:
        digest, name = line.split(None, 1)
        leaf = PurePosixPath(name).name
        need(leaf in ("workflow_context.json", "workflow_steps.json") and ids[leaf]["sha256"] == digest, "outer checksum")
    r = json.loads(blobs["gate/execution_receipt.json"])
    need(r["source_commit"] == "2bc2d45fb1d138c76a51160e2e8d8b911242f66b" and r["source_tree"] == "47eaea665f2917afa2353f642ddc8a6366f343d9", "tested source identity")
    need(r["engineering_event_sha"] == "ec0641520121f5678eb5eceb7f51f823edf0f46a", "trigger identity")
    need(r["gate_passed"] and r["tests_passed"] and r["test_source_unchanged"] and r["numeric_observations_retained"], "engineering receipt")
    for pin in r["verified_pins"]:
        need(ids["gate/" + pin["scope"] + "/" + pin["path"]] == {k: pin[k] for k in ("bytes", "sha256", "git_blob")}, "source/engineering pin")
    commands = r["commands"]
    need(len(commands) == 46 and all(c["state"] == "completed" and c["exit_code"] == 0 and c["group_absent"] and not c.get("timed_out", False) for c in commands), "complete commands")
    for c in commands:
        for stream in ("stdout", "stderr"):
            item = c[stream]
            need(ids["gate/" + item["path"]] == {k: item[k] for k in ("bytes", "sha256", "git_blob")}, "original command stream")
    junit = blobs["gate/junit.xml"]
    need(ids["gate/junit.xml"] == {k: r["junit"][k] for k in ("bytes", "sha256", "git_blob")} and b"<!DOCTYPE" not in junit and b"<!ENTITY" not in junit, "original plain JUnit")
    tests = list(ET.fromstring(junit).iter("testcase"))
    need(len(tests) == 64 and all(not any(c.find(t) is not None for t in ("failure", "error", "skipped")) for c in tests), "64 passing tests")
    before = {k.removeprefix("gate/stages/before_test/files/"): v for k, v in ids.items() if k.startswith("gate/stages/before_test/files/")}
    after = {k.removeprefix("gate/stages/after_test/files/"): v for k, v in ids.items() if k.startswith("gate/stages/after_test/files/")}
    need(before == after and len(before) == 32, "all 32 source pins unchanged across tests")
    final = {k.removeprefix("gate/stages/final/files/"): v for k, v in ids.items() if k.startswith("gate/stages/final/files/")}
    need(set(before) == set(final), "same final source set")
    changed = sorted(k for k in before if before[k] != final[k])
    need(changed == sorted("codex-rs/hepta-bellman-operator/src/" + x for x in ("owner_terminal_controlled.rs", "owner_terminal_controlled_tests.rs", "owner_terminal_numeric.rs", "owner_terminal_numeric_tests.rs")), "exact postprocessing scope")
    target = ROOT / "complete_originals"
    target.mkdir()
    for name, data in blobs.items():
        path = target / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as f:
            f.write(data)
        need(identity(path.read_bytes()) == ids[name], "local preserved original")
    result = {"schema": "hepta.owner-numeric.original-artifact.root-reception.v1", "accepted": True,
              "archive": identity(raw), "members": len(blobs), "raw_bytes": 5702132, "manifest_members": len(manifest),
              "outer_members": sorted(outer), "all_crc_and_member_hashes_verified": True,
              "source_commit": r["source_commit"], "source_tree": r["source_tree"], "trigger_commit": r["engineering_event_sha"],
              "original_receipt": ids["gate/execution_receipt.json"], "actual_passing_tests": len(tests),
              "actual_commands": len(commands), "all_original_command_streams_verified": True,
              "source_pins_unchanged_during_test": len(before), "postprocessed_changed_files": changed,
              "postprocessed_content_tested": r["postprocessed_content_tested"],
              "actual_phase_seconds": {k: v["elapsed_seconds"] for k, v in r["phases"].items()},
              "actual_gate_wall_seconds": r["pre_publication_elapsed_seconds"],
              "actual_parent_plus_reaped_child_cpu_seconds": r["aggregate_reaped_cpu_seconds"],
              "numeric_reference_executed": False, "candidate_accepted": False,
              "receipt_elapsed_seconds": time.monotonic() - started, "members_verified": ids}
    with (ROOT / "ROOT_ARCHIVE_RECEPTION.json").open("x") as f:
        json.dump(result, f, sort_keys=True, indent=2)
        f.write("\n")
    print(json.dumps({k: v for k, v in result.items() if k != "members_verified"}, sort_keys=True))
if __name__ == "__main__":
    main()
