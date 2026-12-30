"""Admit and transport the unchanged complete v2 caller's actual evidence."""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import sys
import tarfile

import patch_application_ci as application
import patch_application_evidence as evidence
import patch_application_execution_bindings as execution
import qualification_custody as custody
import unified_policy_ci as policy

TESTS = Path(__file__).resolve().parent / "tests"
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))
from patch_application_oracle import validation as observation_validation

SCRIPTS = ("test_native_patch_application_v2_caller.py", "patch_application_reference_v2.py",
           "patch_application_dependencies_v2.py")
MODULES = ("seek_sequence", "source_file", "file_update", "parser", "patch_effects",
           "patch_summary", "patch_application", "patch_standalone")
PRODUCTION_SOURCES = {"codex-rs/apply-patch/src/lib.rs", "codex-rs/apply-patch/src/hia_native_patch_effects.rs",
    "hia/patch_effects_buffer_contract.json", "codex-rs/apply-patch/src/hia_native_patch_summary.rs",
    "hia/patch_summary_buffer_contract.json", "codex-rs/apply-patch/src/hia_native_patch_application.rs",
    "hia/patch_application_buffer_contract.json", "codex-rs/apply-patch/src/hia_native_patch_standalone.rs",
    "codex-rs/apply-patch/src/standalone_executable.rs", "codex-rs/apply-patch/src/main.rs",
    "hia/patch_standalone_buffer_contract.json"}
REFERENCE_TESTS = {
    "test_add_file_hunk_creates_file_with_contents", "test_apply_patch_hunks_accept_relative_and_absolute_paths",
    "test_delete_file_hunk_removes_file", "test_update_file_hunk_modifies_content", "test_update_file_hunk_can_move_file",
    "test_failed_move_returns_committed_destination_delta", "test_multiple_update_chunks_apply_to_single_file",
    "test_update_file_hunk_interleaved_changes", "test_pure_addition_chunk_followed_by_removal",
    "test_update_line_with_unicode_dash", "test_apply_patch_fails_on_write_error",
    "test_unreadable_destinations_return_inexact_delta", "test_delete_symlink_returns_inexact_delta",
}
REGRESSION = "error_output_tests::write_failure_stderr_preserves_the_actual_io_cause"
COMPARISONS = {"published-reference-to-default": ("historical_original", "current_original"),
               "published-reference-to-native": ("original", "native")}
CASES_SHA = "dbeae1a6aa33b69cd35e757b0e771da3b3cbbe7dbdf80d69c18b8141b5ffe6ac"


def admit_scope(value, source, rust):
    expected = {"schema": "codex.hia.native-patch-application-caller.v2", "passed": True,
                "reference_domain": "published-write-error-a53d660", "v1_contract_replaced": False,
                "historical_dependency_domain_equivalence_claimed": False,
                "complete_standalone_program_qualified": False, "global_migration_qualified": False,
                "complete_public_pairs": 2940, "actual_observer_processes": 5880,
                "source_and_artifacts_unchanged": True}
    custody.require(all(type(value.get(key)) is type(item) and value[key] == item for key, item in expected.items()),
                    "application v2 population or scope differs")
    admitted = value["source_admission"]
    custody.require(admitted["passed"] is True and admitted["producer"] ==
                    {"commit": source["revision"], "tree": source["tree"]},
                    "application v2 executed a different producing source")
    reference = admitted["reference"]
    custody.require(reference["commit"] == "a53d6606382f736cc1069078a7b5589b015094c3"
                    and reference["crate_tree"] == "44ae31b5929f5c057e82ffef68a5fd75edd0ce3d"
                    and reference["crate_files"] == len(reference["files"]) == 102,
                    "application v2 complete published reference differs")
    names = sorted({"tests::" + name for name in REFERENCE_TESTS} | {REGRESSION})
    custody.require(value["reference_tests"] == {"passed": names, "skipped": 0},
                    "application v2 did not execute all original reference tests")
    toolchain = value["toolchain"]
    custody.require(toolchain["rustc_sha256"] == rust["sha256"] == policy.RUSTC_SHA
                    and toolchain["rustc_version"] == rust["version"]
                    and toolchain["rustc_version"].startswith("rustc 1.96.0 ")
                    and toolchain["cargo_version"].startswith("cargo 1.96.0 ")
                    and toolchain["historical_v1_compiler_replaced"] is False,
                    "application v2 toolchain differs from this lane")
    for label, (baseline, candidate) in COMPARISONS.items():
        part = value[label]
        expected = {"schema": "codex.hia.patch-application-public-observations.v1", "passed": True,
                    "defined_pairs": 1470, "compared_pairs": 1470, "actual_processes": 2940,
                    "skipped": 0, "mismatches": 0, "baseline": baseline, "candidate": candidate,
                    "controlled_pending_or_cancellation_qualified": False}
        custody.require(all(type(part.get(key)) is type(item) and part[key] == item for key, item in expected.items()),
                        "application v2 full comparison is incomplete")


def read_members(archive):
    names = {"commands/commands.json"}
    names.update(execution.MEMBERS)
    names.update("commands/reference-test-" + str(index) + ".stdout" for index in range(14))
    names.update(label + "/" + name for label in COMPARISONS for name in ("report.json", "cases.json"))
    names.update(f"{label}/{index}/{side}/{name}"
                 for label, sides in COMPARISONS.items() for side in sides for index in range(1470)
                 for name in ("independent-after-tree.json", "stdout.bin", "public.stdout"))
    found = {}
    with tarfile.open(archive, "r|gz") as bundle:
        for member in bundle:
            if member.name in names:
                custody.require(member.isfile() and member.name not in found, "application metadata member differs")
                found[member.name] = bundle.extractfile(member).read()
    custody.require(set(found) == names, "application full comparison or command evidence is missing")
    return found


def check_fixture(tree, prefix, observed, entries):
    expected = set()
    for line in tree:
        fields = dict(item.split("=", 1) for item in line.split(";"))
        relative = os.fsdecode(bytes.fromhex(fields["path_hex"]))
        path = Path(relative)
        custody.require(not path.is_absolute() and ".." not in path.parts, "application fixture path escaped")
        name = prefix + ("/" + relative if relative else "")
        custody.require(name not in expected, "application fixture contains duplicate paths")
        expected.add(name)
        row = entries[name]
        custody.require(fields["kind"] == row["kind"], "application fixture kind changed")
        if row["kind"] == "file":
            raw = bytes.fromhex(fields["contents_hex"])
            custody.require(len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"],
                            "application fixture bytes changed after observation")
        elif row["kind"] == "symlink":
            custody.require(bytes.fromhex(fields["target_hex"]) == os.fsencode(row["target"]),
                            "application fixture link changed after observation")
        else:
            custody.require(row["kind"] == "directory", "unsupported application fixture kind")
    custody.require(expected == observed, "application fixture census changed after observation")


def check_pair_outputs(label, case, observations, entries, files, contract):
    """Recompare public results and derive native statistics from actual frames."""
    baseline, candidate = COMPARISONS[label]
    custody.require(set(observations) == {baseline, candidate}, "application output pair is incomplete")
    public_outputs, trees = {}, {}
    counts = {"actual_native_calls": 0, "native_action_counts": Counter(), "native_transition_counts": Counter()}
    for side, observation in observations.items():
        prefix = f"{label}/{case['id']}/{side}"
        captured = {}
        for name in ("stdout.bin", "public.stdout", "independent-after-tree.json"):
            member = prefix + "/" + name
            raw, entry = files[member], entries[member]
            custody.require(entry["kind"] == "file" and len(raw) == entry["bytes"]
                            and hashlib.sha256(raw).hexdigest() == entry["sha256"],
                            "application output bytes differ from the complete archive")
            captured[name] = raw
        raw, public = captured["stdout.bin"], captured["public.stdout"]
        custody.require(len(raw) == observation["stdout_bytes"]
                        and hashlib.sha256(raw).hexdigest() == observation["stdout_sha256"],
                        "application raw stdout receipt differs")
        values = observation_validation.parse(raw)
        custody.require(observation_validation.number(values["entry"]) == case["entry"],
                        "application observer public entry differs")
        count = observation_validation.number(values["native_calls"])
        native_fields = {key for key in values if key.startswith("native_")}
        custody.require(len(native_fields) == 1 + 3 * count and native_fields == {"native_calls"} | {
            f"native_{index}_{suffix}" for index in range(count)
            for suffix in ("request_hex", "response_hex", "status")}, "application native trace field census differs")
        trace = observation_validation.native_trace(values, case["entry"], side == "native", contract)
        custody.require(type(observation["actual_native_calls"]) is int
                        and observation["actual_native_calls"] == count
                        and isinstance(observation["native_actions"], list)
                        and all(type(action) is int for action in observation["native_actions"])
                        and observation["native_actions"] == trace["actions"]
                        and observation["native_transitions"] == trace["transitions"],
                        "application native trace receipt differs")
        counts["actual_native_calls"] += count
        counts["native_action_counts"].update(str(action) for action in trace["actions"])
        counts["native_transition_counts"].update(trace["transitions"])
        custody.require(public == observation_validation.public_bytes(raw)
                        and hashlib.sha256(public).hexdigest() == observation["public_stdout_sha256"],
                        "application public stdout projection differs")
        tree = json.loads(captured["independent-after-tree.json"])
        custody.require(isinstance(tree, list) and tree and all(isinstance(line, str) for line in tree),
                        "application retained fixture tree differs")
        custody.require(values.get("after_entries") == str(len(tree))
                        and all(values.get(f"after_{index}_hex") == line.encode().hex()
                                for index, line in enumerate(tree)),
                        "application stdout does not describe its retained fixture tree")
        custody.require(hashlib.sha256(json.dumps(tree, separators=(",", ":")).encode()).hexdigest()
                        == observation["final_tree_sha256"], "application physical tree receipt differs")
        public_outputs[side], trees[side] = public, tree
    custody.require(trees[baseline] == trees[candidate], "application compared fixture trees differ")
    custody.require(public_outputs[baseline] == public_outputs[candidate],
                    "application compared public outputs differ")
    return counts


def check_bindings(repo, native, value, source_root, work, entries, files, record=None,
                   *, original_native_root=None):
    source_root, work = Path(source_root), Path(work)
    lock = json.loads((repo / "hia/toolchain.json").read_bytes())
    build = json.loads((native / "build.json").read_bytes())
    native_inputs = value["native_inputs"]
    custody.require(native_inputs["build_report_sha256"] == custody.sha(native / "build.json")
                    and native_inputs["compiler_sha256"] == build["compiler_sha256"] == lock["bootstrap_sha256"]
                    and build["toolchain"] == lock and build["status"] == "built"
                    and build["compiler_fixed_point"] is True and set(build["modules"]) == set(lock["modules"])
                    and set(native_inputs["modules"]) == set(MODULES)
                    and set(native_inputs["current_production_sources"]) == PRODUCTION_SOURCES,
                    "application v2 native build differs")
    for name, row in native_inputs["modules"].items():
        custody.require(row == {"source_sha256": custody.sha(repo / "hia" / (name + ".hepta")),
                                "archive_sha256": custody.sha(native / ("libcodex_hia_" + name + ".a")),
                                "symbol": "codex_hia_" + name}, "application v2 native module differs")
    for name, digest in native_inputs["current_production_sources"].items():
        relative = Path(name)
        custody.require(not relative.is_absolute() and ".." not in relative.parts and custody.sha(repo / relative) == digest,
                        "application v2 production source differs")
    def work_file(name, row):
        path = Path(name)
        custody.require(path.is_absolute() and ".." not in path.parts and path.is_relative_to(work),
                        "application retained input escaped work evidence")
        actual = entries[path.relative_to(work).as_posix()]
        custody.require(actual["kind"] == "file" and all(actual[key] == row[key] for key in ("bytes", "sha256")),
                        "application retained bytes differ")
        if "mode" in row:
            mode = int(row["mode"], 8) & 0o777 if isinstance(row["mode"], str) else row["mode"]
            custody.require(actual["mode"] == mode, "application retained mode differs")
    toolchain = value["toolchain"]
    rust = Path(toolchain["rustc"])
    tools = {rust: toolchain["rustc_sha256"], rust.parent / "cargo": toolchain["cargo_sha256"]}
    required = {str(source_root / "hia/tests" / name) for name in SCRIPTS} | {str(path) for path in tools}
    custody.require(required <= value["inputs"].keys(), "application v2 omitted its actual entry or tool inputs")
    for name, row in value["inputs"].items():
        path = Path(name)
        custody.require(path.is_absolute() and ".." not in path.parts, "noncanonical application v2 input")
        if path.is_relative_to(work):
            work_file(name, row)
        elif path.is_relative_to(source_root):
            actual = repo / path.relative_to(source_root)
            current = custody.identity(actual)
            custody.require(all(current[key] == row[key] for key in ("bytes", "sha256")), "application v2 source input changed")
            if record is not None:
                record(actual, row["sha256"])
        else:
            custody.require(path in tools and row["sha256"] == tools[path] and type(row["bytes"]) is int and row["bytes"] > 0,
                            "application v2 has an unexpected external input")
            if record is not None:
                record(path, row["sha256"])
    declared = application.historical_inputs(repo)
    published = {row["path"]: row for row in declared if row["revision"] == "a53d6606382f736cc1069078a7b5589b015094c3"}
    reference = value["source_admission"]["reference"]
    custody.require(set(reference["files"]) == set(published), "application reference inventory was narrowed")
    for name, row in reference["files"].items():
        custody.require(all(row[key] == published[name][key] for key in ("bytes", "sha256", "git_blob")),
                        "application retained reference bytes differ")
        work_file(str(Path(value["source_admission"]["reference_root"]) / name), row)
    execution.check_bindings(repo, value, source_root, work, entries, files,
                             native_root=native if original_native_root is None else original_native_root)
    commands = json.loads(files["commands/commands.json"])
    custody.require(len(commands) == len({row["label"] for row in commands}), "duplicate application command")
    for row in commands:
        custody.require(type(row["returncode"]) is int and row["returncode"] == 0, "application command failed")
        for stream in ("stdout", "stderr"):
            work_file(row[stream], {"bytes": row[stream + "_bytes"], "sha256": row[stream + "_sha256"]})
    indexed = {row["label"]: row for row in commands}
    for index, name in enumerate(value["reference_tests"]["passed"]):
        label = "reference-test-" + str(index)
        argv = indexed[label]["argv"]
        raw = files["commands/" + label + ".stdout"].decode()
        custody.require(argv[1:] == ["--exact", name, "--nocapture", "--test-threads=1"]
                        and "test result: ok. 1 passed; 0 failed; 0 ignored;" in raw
                        and "test " + name + " ... ok" in raw, "application reference test did not execute")
    fixtures = {}
    for name in entries:
        parts = name.split("/")
        if len(parts) >= 4 and parts[0] in COMPARISONS and parts[3] == "fixture":
            fixtures.setdefault("/".join(parts[:4]), set()).add(name)
    contract = json.loads((repo / "hia/patch_application_buffer_contract.json").read_bytes())
    for label, (baseline, candidate) in COMPARISONS.items():
        full = json.loads(files[label + "/report.json"])
        cases_raw = files[label + "/cases.json"]
        custody.require(hashlib.sha256(cases_raw).hexdigest() == CASES_SHA, "application complete case definitions changed")
        cases = json.loads(cases_raw)
        custody.require(value[label] == {**{key: item for key, item in full.items() if key != "cases"},
                                        "report_path": str(work / label / "report.json")}
                        and len(full["cases"]) == len(cases) == 1470, "application full case report differs")
        native_calls = 0
        action_counts, transition_counts = Counter(), Counter()
        for row, case in zip(full["cases"], cases):
            custody.require(all(row[key] == item for key, item in case.items()) and row["matched"] is True
                            and set(row["observations"]) == {baseline, candidate}, "application case identity or match differs")
            retained = row["retained_evidence"]
            custody.require(retained["root"] == str(work / label / str(case["id"])), "application case evidence root differs")
            for item in retained["files"]:
                work_file(item["path"], item)
            for side, observation in row["observations"].items():
                custody.require(observation["valid"] is True and type(observation["returncode"]) is int
                                and observation["returncode"] == 0
                                and observation["timed_out"] is False and observation["signal"] is None
                                and observation["independent_final_tree_verified"] is True
                                and type(observation["actual_native_calls"]) is int
                                and observation["actual_native_calls"] >= 0
                                and (side == "native" or observation["actual_native_calls"] == 0),
                                "application observer did not complete")
                prefix = f"{label}/{case['id']}/{side}"
                tree = json.loads(files[prefix + "/independent-after-tree.json"])
                check_fixture(tree, prefix + "/fixture", fixtures.get(prefix + "/fixture", set()), entries)
                custody.require(hashlib.sha256(json.dumps(tree, separators=(",", ":")).encode()).hexdigest()
                                == observation["final_tree_sha256"], "application physical tree receipt differs")
                for stream in ("stdout", "stderr"):
                    work_file(str(work / label / str(case["id"]) / side / (stream + ".bin")),
                              {"bytes": observation[stream + "_bytes"], "sha256": observation[stream + "_sha256"]})
            counts = check_pair_outputs(label, case, row["observations"], entries, files, contract)
            native_calls += counts["actual_native_calls"]
            action_counts.update(counts["native_action_counts"])
            transition_counts.update(counts["native_transition_counts"])
        custody.require(type(full["actual_native_calls"]) is int and native_calls == full["actual_native_calls"]
                        and dict(action_counts) == full["native_action_counts"]
                        and dict(transition_counts) == full["native_transition_counts"],
                        "application observer trace population differs")
        if candidate == "native":
            transitions = {":".join(str(row[key]) for key in ("entry", "phase", "event")) for row in contract["transitions"]}
            custody.require(set(full["native_action_counts"]) == {str(n) for n in range(1, 14)}
                            and set(full["native_transition_counts"]) == transitions
                            and all(type(n) is int and n > 0 for n in full["native_action_counts"].values())
                            and all(type(n) is int and n > 0 for n in full["native_transition_counts"].values())
                            and sum(full["native_action_counts"].values()) == sum(full["native_transition_counts"].values()) == native_calls,
                            "application native action/transition coverage differs")
        else:
            custody.require(native_calls == 0 and full["native_action_counts"] == full["native_transition_counts"] == {},
                            "application default comparison claims native execution")


def bind_policy(repo, root, value, source_root, output_root, record=None):
    configured = value["toolchain"]["policy"]
    source_root, output_root = Path(source_root), Path(output_root)
    custody.require(configured["config"]["path"] == str(output_root / "policy/config.json")
                    and configured["receipt_root"] == str(output_root / "policy/receipts")
                    and configured["wrapper"]["path"] == str(source_root / "hia/similar_policy.py"),
                    "application policy does not belong to this run")
    required = {str(source_root / "hia/tests" / name) for name in SCRIPTS}
    custody.require(required <= {row["path"] for row in configured["source_inputs"]},
                    "application policy omitted the v2 inputs")
    for row in [configured["config"], configured["wrapper"], *configured["source_inputs"]]:
        old = Path(row["path"])
        custody.require(old.is_absolute() and ".." not in old.parts, "application policy input is not canonical")
        if old.is_relative_to(source_root):
            actual = repo / old.relative_to(source_root)
        else:
            custody.require(old.is_relative_to(output_root / "policy") or old == output_root / "nextest.toml",
                            "application policy input escaped custody")
            actual = root / old.relative_to(output_root)
        current = custody.identity(actual)
        custody.require(all(current[key] == row[key] for key in ("bytes", "sha256")), "application policy input changed")
        if record is not None:
            record(actual, row["sha256"])


def admit(run, repo, path, rustc, record):
    value = json.loads(path.read_bytes())
    source = run.summary["input_identity"]["source"]
    rust = next(row["result"] for row in run.summary["stages"] if row["name"] == "rustc")
    admit_scope(value, source, rust)
    custody.require(str(rustc.resolve(strict=True)) == value["toolchain"]["rustc"]
                    and custody.sha(rustc) == policy.RUSTC_SHA, "application did not use this lane's compiler")
    bind_policy(repo, run.output, value, repo, run.output, record)
    work = run.output / (application.CALLER_STAGE + "-work")
    custody.require(value["work_dir"] == str(work), "application work is not owned by this stage")
    saved = evidence.freeze(work, path.with_suffix(".work.tar.gz"), path.with_suffix(".inventory.json"), record)
    entries = json.loads(Path(saved["inventory"]["path"]).read_bytes())
    check_bindings(repo, run.output / "native", value, repo, work, entries, read_members(Path(saved["archive"]["path"])), record)
    report = record(path)
    return {"report": str(path), "sha256": report["sha256"], "report_identity": report,
            "complete_public_pairs": 2940, "actual_observer_processes": 5880,
            "work_evidence": saved, "global_migration_qualified": False}


def replay(repo, root, summary, result):
    value = json.loads((root / "reports" / Path(result["report"]).name).read_bytes())
    rust = next(row["result"] for row in summary["stages"] if row["name"] == "rustc")
    admit_scope(value, summary["input_identity"]["source"], rust)
    bind_policy(repo, root, value, summary["source_root"], summary["output_root"])
    saved = result["work_evidence"]
    work = Path(summary["output_root"]) / (application.CALLER_STAGE + "-work")
    custody.require(saved["root"] == value["work_dir"] == str(work) and saved["all_members_read_back"] is True
                    and saved["links_followed"] is False, "application retained work scope differs")
    paths = {}
    for name in ("archive", "inventory"):
        row = saved[name]
        original = Path(row["path"])
        custody.require(original.is_absolute() and ".." not in original.parts, "application evidence path is not canonical")
        actual = root / original.relative_to(summary["output_root"])
        custody.require({**custody.identity(actual), "path": row["path"]} == row, "application evidence changed in transport")
        paths[name] = actual
    entries = json.loads(paths["inventory"].read_bytes())
    custody.require(len(entries) == saved["members"], "application evidence member count changed")
    evidence.verify(paths["archive"], entries)
    check_bindings(repo, root / "native", value, summary["source_root"], work, entries,
                   read_members(paths["archive"]),
                   original_native_root=Path(summary["output_root"]) / "native")
