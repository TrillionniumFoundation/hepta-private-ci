"""Read a completed effects owner's historical dependency capture for its callers."""
import json
import os
from pathlib import Path
import re

from . import cargo, dependency_domain, evidence, historical_dependencies, historical_owner, identity
from patch_effects_oracle import admission, observations


def admit(parent, producer, snapshot, manifest, domain, rustc, environment, bind):
    """Reuse exact recorded old dependencies; admission never executes a build."""
    require = admission.require
    require(domain in dependency_domain.CHOICES and parent.get("dependency_domain", "original") == domain,
            "the explicit consumer dependency domain differs from its effects prerequisite")
    for module in (cargo, identity, dependency_domain, evidence, historical_dependencies, historical_owner):
        path = Path(module.__file__).resolve(strict=True)
        require(path.parent == producer / "hia/tests/file_update_oracle",
                "a historical prerequisite helper escaped the actual producer")
        bind(path)
    require(Path(__file__).resolve(strict=True) == producer / "hia/tests/file_update_oracle/historical_prerequisite.py",
            "the historical prerequisite reader escaped the actual producer")
    bind(Path(__file__).resolve(strict=True))
    for module in (admission, observations):
        require(Path(module.__file__).resolve().parent == producer / "hia/tests/patch_effects_oracle",
                "the completed effects observation reader escaped the actual producer")
        bind(Path(module.__file__).resolve(strict=True))
    if domain == dependency_domain.ORIGINAL:
        return None
    require(parent.get("complete_public_evidence_unchanged") is True,
            "the current dependency domain needs complete retained prerequisite evidence")
    work = Path(parent["work_dir"]).resolve(strict=True)
    item = parent["historical_dependency_domain"]
    require(item["complete_public_matrix_compared"] is True
            and item["historical_original_uses_original_dependencies"] is True
            and item["current_original_uses_current_dependencies"] is True,
            "the prerequisite did not compare both actual complete original dependency domains")
    receipt = item["capture"]
    receipt_file = item["capture_receipt_file"]
    require(Path(receipt_file["path"]) == work / "historical-dependencies/RECEIPT.json",
            "the historical capture receipt escaped its original prerequisite")
    require(historical_dependencies.record(receipt_file["path"]) == receipt_file
            and json.loads(Path(receipt_file["path"]).read_bytes()) == receipt,
            "the historical capture receipt does not match its completed prerequisite")
    require(receipt["schema"] == "codex.hia.complete-historical-default-dependencies.v1"
            and receipt["passed"] is True and receipt["original"]["head"] == manifest["commit"]
            and receipt["producer"] == identity.clean_identity(producer)
            and receipt["producer_root"] == str(producer)
            and receipt["native_enabled"] is False and receipt["mixed_current_externs_used"] is False
            and receipt["independent_stage"] is True and receipt["arithmetic_policy"] is None
            and receipt["similar_policy_modes_qualified"] == [],
            "the historical capture is not this source's original default dependency domain")
    require(identity.sha(rustc) == receipt["toolchain"]["rustc_sha256"] == identity.RUSTC_SHA256
            and identity.sha(rustc.with_name("cargo")) == receipt["toolchain"]["cargo_sha256"],
            "the historical dependency compiler differs from this caller")
    for key in ("actual_graph", "metadata", "commands"):
        row = receipt[key]
        require(historical_dependencies.record(row["path"]) == row,
                "a recorded historical capture input changed: " + key)
        bind(row["path"], row["sha256"])
    graph = json.loads(Path(receipt["actual_graph"]["path"]).read_bytes())
    commands = json.loads(Path(receipt["commands"]["path"]).read_bytes())
    metadata_commands = [row for row in commands if row["label"] == "cargo-metadata"]
    require(len(metadata_commands) == 1 and metadata_commands[0]["returncode"] == 0,
            "the historical graph lacks its actual complete Cargo metadata command")
    metadata_command = metadata_commands[0]
    require(metadata_command["argv"] == [str(rustc.with_name("cargo")), "metadata", "--locked",
            "--format-version=1", "--filter-platform", "x86_64-unknown-linux-gnu", "--no-default-features"]
            and metadata_command["cwd"] == str(Path(receipt["original"]["root"]) / "codex-rs"),
            "the retained metadata was not captured from the original locked workspace")
    metadata_path = bind(metadata_command["stdout"], metadata_command["stdout_sha256"])
    metadata_record = json.loads(Path(receipt["metadata"]["path"]).read_bytes())
    require(identity.sha(metadata_path) == metadata_record["metadata_sha256"],
            "the historical complete metadata differs from its manifest inventory")
    raw_metadata = json.loads(metadata_path.read_bytes())
    packages = {row["id"]: row for row in raw_metadata["packages"]}
    require(len(packages) == len(raw_metadata["packages"])
            and set(packages) == set(metadata_record["packages"]),
            "the original metadata package set changed")
    owners = [row for row in packages.values() if Path(row["manifest_path"]).resolve(strict=True)
              == Path(receipt["original"]["root"]) / identity.CRATE / "Cargo.toml"]
    require(len(owners) == 1 and owners[0]["name"] == "codex-apply-patch",
            "the historical metadata owner differs from the complete original crate")
    nodes = [row for row in raw_metadata["resolve"]["nodes"] if row["id"] == owners[0]["id"]]
    require(len(nodes) == 1 and {row["name"].replace("-", "_") for row in nodes[0]["deps"]} == cargo.REQUIRED,
            "the complete original fourteen-dependency resolution changed")
    for package, row in packages.items():
        captured = metadata_record["packages"][package]
        require({key: row[key] for key in ("name", "version", "source")} ==
                {key: captured[key] for key in ("name", "version", "source")}
                and Path(row["manifest_path"]).resolve(strict=True) == Path(captured["manifest_path"]),
                "a complete historical package identity changed")
        bind(captured["manifest_path"], captured["manifest_sha256"])
    captured = {"graph": graph, "packages": packages, "receipt": receipt, "receipt_file": receipt_file}
    historical_dependencies.recheck(captured)
    owner = item["owner"]
    require(owner["original_source"] == {"path": str(snapshot / identity.CRATE / "src/lib.rs"),
                                        "sha256": identity.sha(snapshot / identity.CRATE / "src/lib.rs")}
            and Path(owner["library"]["path"]) == work / "historical-owner/libcodex_apply_patch_historical.rlib"
            and Path(owner["tests_binary"]["path"]) == work / "historical-owner/historical-complete-tests"
            and Path(owner["binary"]["path"]) == work / "historical-owner/historical-public-observer"
            and Path(owner["driver"]["path"]) == producer / "hia/tests/patch_effects_oracle/driver.rs"
            and owner["native_symbols_present"] is False and owner["mixed_current_dependencies"] is False
            and owner["original_tests"] == {"names": sorted("tests::" + name for name in admission.ORIGINAL_TESTS),
                                           "passed": 13, "skipped": 0},
            "the retained owner is not the complete historical crate and its original thirteen tests")
    historical_owner.recheck(owner)
    parent_commands = json.loads(bind(parent["commands_file"]).read_bytes())
    builds = [row for row in parent_commands if row["label"] == "historical-complete-library"]
    expected = cargo.flags(rustc, graph, original=True) + ["--crate-name", "codex_apply_patch_historical",
        "--crate-type", "rlib", snapshot / identity.CRATE / "src/lib.rs", "-o", owner["library"]["path"]]
    require(len(builds) == 1 and builds[0]["returncode"] == 0
            and builds[0]["argv"] == [str(value) for value in expected],
            "the complete historical owner was not compiled against these exact old externs")
    for row in parent_commands:
        require(row["returncode"] == 0, "a required predecessor command did not pass")
        for stream in ("stdout", "stderr"):
            path = bind(row[stream], row[stream + "_sha256"])
            require(path.is_relative_to(work) and path.stat().st_size == row[stream + "_bytes"],
                    "a predecessor command transcript escaped or changed")
    for index, name in enumerate(owner["original_tests"]["names"]):
        rows = [row for row in parent_commands if row["label"] == "historical-original-test-" + str(index)]
        require(len(rows) == 1 and rows[0]["argv"] == [owner["tests_binary"]["path"], "--exact", name,
                "--nocapture", "--test-threads=1"], "an original historical test command changed")
        transcript = Path(rows[0]["stdout"]).read_text()
        require("test result: ok. 1 passed; 0 failed; 0 ignored;" in transcript
                and "test " + name + " ... ok" in transcript, "an exact historical original test did not pass")
    serde = admission.shared_serde(graph, packages)
    require(serde == item["serde"], "the historical shared Serde does not belong to the captured graph")
    public_path = bind(item["public_report"])
    require(public_path == work / "historical-public-observations/report.json",
            "the complete historical effects matrix escaped its prerequisite")
    public = json.loads(public_path.read_bytes())
    require(public["passed"] and public["semantic_pairs"] == 360 and public["actual_processes"] == 720
            and public["skipped"] == public["mismatches"] == 0,
            "the historical effects public matrix is incomplete")
    observations.verify_evidence(public)
    current_path = bind(parent["public_observations"]["report_path"])
    require(current_path == work / "public-observations/report.json",
            "the current effects prerequisite matrix escaped its qualified directory")
    current = json.loads(current_path.read_bytes())
    require(current["passed"] and current["semantic_pairs"] == 360 and current["actual_processes"] == 720
            and current["skipped"] == current["mismatches"] == 0,
            "the current complete effects prerequisite matrix is incomplete")
    observations.verify_evidence(current)
    for row in [*parent["binaries"].values(), parent["original_library"], parent["original_tests_binary"]]:
        require(Path(row["path"]).is_relative_to(work), "a prerequisite artifact escaped its work directory")
        bind(row["path"], row["sha256"])
    evidence.recheck_files(parent["retained_summary_evidence"])
    child = historical_dependencies.default_environment(environment, Path(receipt["target"]))
    child.update(RUSTC=str(rustc), RUSTUP_TOOLCHAIN="1.96.1")
    return {"captured": captured, "owner": owner, "serde": serde, "environment": child,
            "public": public, "current_public": current,
            "parent_evidence": parent["retained_summary_evidence"],
            "capture_receipt_file": receipt_file}


def build(context, rustc, source, producer, commands, output, bind, *, suite):
    """Compile a real old-lock observer or complete main using the retained owner."""
    if context is None:
        return None
    admission.require(suite in {"standalone", "application", "summary"}, "unknown historical public caller")
    flags = cargo.flags(rustc, context["captured"]["graph"], original=True)
    if suite != "standalone":
        flags += ["--check-cfg", "cfg(native_" + suite + ")"]
    if suite == "application":
        flags += ["--extern", "serde_json=" + context["serde"]["library"]["path"]]
    argv = flags + ["--crate-name", "historical_" + suite + "_observer", "--extern",
                   "codex_apply_patch=" + context["owner"]["library"]["path"], source, "-o", output]
    commands.run("compile-historical-" + suite, argv, cwd=producer, env=context["environment"])
    symbols = commands.run("historical-symbols-" + suite,
        ["nm", "--defined-only", output], cwd=producer, env=context["environment"]).read_text()
    no_native_symbols(symbols)
    bind(source)
    bind(output)
    return output


def no_native_symbols(symbols):
    admission.require(not re.search(r"\b[Tt] (?:__wrap_)?codex_hia_[A-Za-z_0-9]+$", symbols, re.MULTILINE),
                      "an original Rust observer unexpectedly linked a HIA owner")


def finalize_commands(commands, directory, bind):
    """Bind each actual compiler and symbol transcript before running public cases."""
    path = bind(directory / "commands.json")
    admission.require(json.loads(path.read_bytes()) == commands.records,
                      "consumer command inventory differs from its actual completed invocations")
    for row in commands.records:
        admission.require(row["returncode"] == 0, "a consumer construction command did not pass")
        for stream in ("stdout", "stderr"):
            original_path = Path(row[stream])
            admission.require(original_path.resolve(strict=True) == original_path
                              and original_path.is_relative_to(directory),
                              "a consumer transcript escaped its actual command directory")
            captured = bind(original_path, row[stream + "_sha256"])
            admission.require(captured.stat().st_size == row[stream + "_bytes"],
                              "a consumer transcript byte length changed")


def recheck(context):
    if context is not None:
        historical_dependencies.recheck(context["captured"])
        historical_owner.recheck(context["owner"])
        admission.verify_fingerprints(context["serde"])
        observations.verify_evidence(context["public"])
        observations.verify_evidence(context["current_public"])
        evidence.recheck_files(context["parent_evidence"])


def summary(context, public, path):
    """Describe separate semantic observations without adding overlapping counts."""
    return {"capture_receipt_file": context["capture_receipt_file"], "owner": context["owner"],
            "original_dependencies_rebuilt_by_this_consumer": False,
            "complete_historical_capture_rechecked": True,
            "public_report": str(path),
            "public_observations": {key: value for key, value in public.items() if key not in ("cases", "results")},
            "historical_original_uses_original_dependencies": True,
            "current_original_uses_current_dependencies": True,
            "counts_are_not_additive_coverage": True}


def freeze_paths(paths):
    records = [historical_dependencies.record(Path(path)) for path in paths]
    admission.require(len({row["path"] for row in records}) == len(records)
                      and all(row["links"] == 1 for row in records),
                      "public evidence contains duplicate or linked files")
    return records


def freeze_case(root, *, excluded=()):
    """Bind closed request/transcript files without following natural fixture links."""
    root = Path(root).resolve(strict=True)
    paths = []
    directories = []
    for parent, children, names in os.walk(root, followlinks=False):
        parent = Path(parent)
        children[:] = sorted(name for name in children if str((parent / name).relative_to(root)) not in excluded)
        admission.require(all(not (parent / name).is_symlink() for name in children),
                          "a public evidence directory is a symbolic link")
        directories.extend(str((parent / name).relative_to(root)) for name in children)
        paths.extend(parent / name for name in sorted(names))
    return {"root": str(root), "excluded_fixture_directories": list(excluded),
            "directories": sorted(directories), "files": freeze_paths(sorted(paths))}


def recheck_case(record):
    admission.require(freeze_case(record["root"], excluded=record["excluded_fixture_directories"]) == record,
                      "public request/transcript evidence changed after its case completed")


def recheck_paths(records):
    historical_dependencies.recheck_records(records)
