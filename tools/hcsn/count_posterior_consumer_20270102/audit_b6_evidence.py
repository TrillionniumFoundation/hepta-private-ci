"""Read-only identity audit of retained B6 / Current134 original evidence.

Private bundles must already be restored locally. This does not execute Rust,
reclassify a failed run, or infer that the current repository was fully tested.
"""

from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import tarfile
import xml.etree.ElementTree as ET
import zipfile


ROOT = Path(__file__).resolve().parents[3]
BASE = "19ad85d782f3e5dcbf0ba391ef1d6a324ff1caa0"


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def identity(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}


def cases(raw):
    result = []
    for case in ET.fromstring(raw).iter("testcase"):
        state = next((label for tag, label in (("failure", "failed"), ("error", "error"),
                                               ("skipped", "skipped"))
                      if case.find(tag) is not None), "passed")
        result.append({"full_name": case.attrib["classname"] + "::" + case.attrib["name"],
                       "state": state, "timestamp": case.attrib.get("timestamp"),
                       "seconds": case.attrib.get("time")})
    return result


def main():
    private = ROOT / "private/library"
    bundle_path = private / "hepta_current134_r1_r2_fixture_raw_private.tar.xz"
    bundle = bundle_path.read_bytes()
    require(identity(bundle) == {"bytes": 29312816,
            "sha256": "72a86c36bc5744d372af59b3e79e378c27bb7e689b16c585e3ff69f60a867a67"},
            "Current134 archive pin")
    with tarfile.open(bundle_path) as archive:
        members = archive.getmembers()
        require(len(members) == 197 and all(entry.isfile() for entry in members),
                "exact regular archive membership")
        require(len({entry.name for entry in members}) == len(members), "unique member paths")
        manifest_raw = archive.extractfile("MANIFEST.private.json").read()
        manifest = json.loads(manifest_raw)
        require(len(manifest["files"]) == 196, "payload manifest cardinality")
        require({entry.name for entry in members} ==
                {entry["path"] for entry in manifest["files"]} | {"MANIFEST.private.json"},
                "no undeclared payload")
        verified = []
        for entry in manifest["files"]:
            raw = archive.extractfile(entry["path"]).read()
            require(identity(raw) == {key: entry[key] for key in ("bytes", "sha256")},
                    "original manifest payload: " + entry["path"])
            verified.append({"path": entry["path"], **identity(raw)})
        source_raw = archive.extractfile("original_r1/ACTUAL134_SOURCE.json").read()
        require(source_raw == (private / "CURRENT134_SOURCE_R0.json").read_bytes(),
                "separately restored source agrees with archive")
        source = json.loads(source_raw)
        source_rows = source["source_files"]
        require(len(source_rows) == 134 and len({row["path"] for row in source_rows}) == 134,
                "source path cardinality")
        for row in source_rows:
            raw = row["content"].encode("utf-8")
            require(identity(raw) == {key: row[key] for key in ("bytes", "sha256")}
                    and blob(raw) == row["git_blob"], "source bytes: " + row["path"])
        source_inventory = json.loads(archive.extractfile("original_r1/SOURCE_BEFORE.private.json").read())
        require(len(source_inventory) == 17421, "complete engineering inventory cardinality")
        inventories_equal = {}
        for phase in ("original_r1", "original_r2", "fixture"):
            before = archive.extractfile(phase + "/SOURCE_BEFORE.private.json").read()
            after = archive.extractfile(phase + "/SOURCE_AFTER.private.json").read()
            require(before == after, "unchanged source inventory: " + phase)
            inventories_equal[phase] = {"equal": True, **identity(before)}
        lib_raw = archive.extractfile("original_r1/library_tests.junit.xml").read()
        integration_raw = archive.extractfile("original_r1/integration_tests.junit.xml").read()
        worker_raw = archive.extractfile("original_r1/worker_cli_tests.junit.xml").read()
        r2_raw = archive.extractfile("original_r2/failed12_tests.junit.xml").read()
        library, integration, worker, r2 = map(cases, (lib_raw, integration_raw, worker_raw, r2_raw))
        receipt = json.loads(archive.extractfile("original_r1/library_tests.receipt.private.json").read())
        terminal = json.loads(archive.extractfile("original_r1/TERMINAL.private.json").read())
        r2_result = json.loads(archive.extractfile("original_r2/RESULT.private.json").read())
        require(Counter(row["state"] for row in library) == {"passed": 2362, "failed": 12},
                "original R1 library outcomes")
        require(len(integration) == 9 and all(row["state"] == "passed" for row in integration),
                "original R1 integration outcomes")
        require(len(worker) == 12 and all(row["state"] == "passed" for row in worker),
                "original R1 worker-bin outcomes")
        require(len(r2) == 12 and all(row["state"] == "passed" for row in r2), "original R2 outcomes")
        require({row["full_name"] for row in library if row["state"] == "failed"} ==
                {row["full_name"] for row in r2}, "R2 exactly original failed identities")

    by_name = defaultdict(list)
    for row in library:
        by_name[row["full_name"]].append(row)
    original = json.loads((ROOT / "audit_inputs/original_b6.json").read_bytes())
    selected = json.loads((ROOT / "audit_inputs/current_tree_selected.json").read_bytes())
    require(selected["head"] == BASE, "pinned main source identity")
    old_inventory = {row["path"]: row for row in source_inventory}
    capsule_by_path = {row["path"]: row for row in source_rows}
    current_rows = {}
    for entry in selected["files"]:
        raw = (ROOT / entry["path"]).read_bytes()
        old = old_inventory[entry["path"]]
        require(blob(raw) == entry["sha"] == old["git_blob"] and len(raw) == entry["size"] == old["bytes"]
                and sha(raw) == old["sha256"] and entry["mode"] == old["mode"],
                "current selected source equals tested full inventory: " + entry["path"])
        if entry["path"] in capsule_by_path:
            require(raw == capsule_by_path[entry["path"]]["content"].encode("utf-8"),
                    "current source equals tested capsule bytes: " + entry["path"])
        current_rows[entry["path"]] = {"path": entry["path"], "git_blob": entry["sha"],
                                      **identity(raw), "current_equals_current134": True,
                                      "in_134_delta": entry["path"] in capsule_by_path}
    mapping = []
    for index, failed in enumerate(original["failures"], 1):
        full_name = failed["package"] + "::" + failed["name"]
        seen = by_name[full_name]
        require(len(seen) == 1 and seen[0]["state"] == "passed", "old failure later pass: " + full_name)
        source_path = (failed.get("source") or {}).get("path",
            "codex-rs/hepta-infer-worker-host/src/native_app_server_tests.rs")
        mapping.append({"original_index": index, "full_name": full_name,
                        "old57_state": "failed", "old57_cause": failed["cause"],
                        "current134_r1": seen[0], "occurrences_in_current134_r1": 1,
                        "current_source": current_rows[source_path]})
    require(len(mapping) == 18, "old failure count")
    mandatory = []
    for row in original["tests"]["mandatory"]:
        seen = by_name[row["full_name"]]
        require(len(seen) == 1 and seen[0]["state"] == "passed", "old mandatory later pass")
        mandatory.append({"full_name": row["full_name"], "old57_state": row["state"],
                          "current134_r1_state": seen[0]["state"], "current134_r1_count": len(seen)})
    require(len(mandatory) == 54, "old mandatory count")

    # This separately restored gate really has 798 tests and a different source.
    # It must not be relabelled as either the old 57-source gate or public 3+2.
    other_path = private / "n2b59-gate001-complete-evidence.zip"
    other_raw = other_path.read_bytes()
    with zipfile.ZipFile(other_path) as archive:
        require(archive.testzip() is None, "gate001 all CRCs")
        manifest = json.loads(archive.read("MANIFEST.json"))
        require(len(archive.namelist()) == 99 and len(manifest["files"]) == 98, "gate001 membership")
        require(set(archive.namelist()) == {row["path"] for row in manifest["files"]} | {"MANIFEST.json"},
                "gate001 complete membership")
        for entry in manifest["files"]:
            require(identity(archive.read(entry["path"])) == {key: entry[key] for key in ("bytes", "sha256")},
                    "gate001 payload " + entry["path"])
        other_junit = archive.read("gate001/FAILURE_OBSERVED.junit.xml")
        other_source = archive.read("gate001/TESTED_SOURCE_CAPSULE.json")
        other_cases = cases(other_junit)
        require(len(other_cases) == 798 and Counter(row["state"] for row in other_cases) ==
                {"passed": 795, "failed": 3}, "separate798 gate preserved")

    output = {"schema": "hepta.b6.later-evidence-identity-audit.v1", "base_commit": BASE,
              "audit_script": identity(Path(__file__).read_bytes()),
              "new_rust_test_commands": 0, "original_b6_result_git_blob": "8dea703ee2d4293077534c6be310697bc87604f2",
              "original_b6_preserved": {"executed": 797, "passed": 779, "failed": 18,
                                        "mandatory_passed": 40, "mandatory_failed": 14,
                                        "capture_tests": "not_started", "outer_exit": 1},
              "current134_archive": {**identity(bundle), "members": 197, "verified_payloads": 196,
                                     "manifest": identity(manifest_raw)},
              "current134_source": {**identity(source_raw), "verified_source_paths": 134,
                                    "full_inventory_paths": len(source_inventory),
                                    "upstream_revision": source["upstream_revision"],
                                    "upstream_codex_tree": source["upstream_codex_tree"],
                                    "inventories_equal": inventories_equal},
              "current134_r1": {"library": {**identity(lib_raw), "passed": 2362, "failed": 12,
                                            "command_returncode": receipt["returncode"],
                                            "automatic_retries": receipt["automatic_retries"]},
                                "integration": {**identity(integration_raw), "passed": 9, "failed": 0},
                                "worker_bin": {**identity(worker_raw), "passed": 12, "failed": 0},
                                "total_passed": 2383, "total_failed": 12,
                                "outer_exit": terminal["exit_code_candidate"]},
              "current134_r2": {**identity(r2_raw), "passed": 12, "failed": 0,
                                "only_original_failed12": True,
                                "source_and_fixture_unchanged": r2_result["source_and_fixture_before_after_equal"],
                                "original_r1_reclassified": r2_result["original_R1_reclassified_as_pass"]},
              "old18_mapping": mapping, "old54_mapping": mandatory,
              "actual_integration_cases": integration,
              "current_main_selected_source_identity": list(current_rows.values()),
              "separate_gate001_not_the_old797": {**identity(other_raw), "verified_payloads": 98,
                        "all_crc_verified": True, "source": identity(other_source),
                        "junit": identity(other_junit), "executed": 798, "passed": 795, "failed": 3},
              "limitations": ["Old 797/779/18 and 54/40/14 failure remains unchanged.",
                  "Old18 and old54 later passed at Current134; this is not a single 2395-case green run.",
                  "Fourteen relevant current source files equal original tested source; entire current main is not requalified.",
                  "No original old57 JUnit was restored in this audit; its identities derive from the pinned published result.",
                  "No claim of complete original797 identity-set equivalence from the separate798 bundle.",
                  "Native business adoption, current owner identity and cost settlement are outside this read-only audit."]}
    output_path = ROOT / "research/cell_system_review_20261231/count_posterior_consumer_20270102/B6_LATER_EVIDENCE_AUDIT.json"
    with output_path.open("x", encoding="utf-8") as stream:
        json.dump(output, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps({"status": "passed", "verified_private_payloads": 294,
                      "source_paths": 134, "current_source_matches": len(current_rows),
                      "old18_later_passed": len(mapping), "old54_later_passed": len(mandatory)}))


if __name__ == "__main__":
    main()
