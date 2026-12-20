"""Transport retained evidence without losing original executable modes."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import tarfile

import qualification_custody as C

STAGE = "retained-evidence-archive"
ARCHIVE = "qualification-evidence.tar.gz"


def relative(summary, name):
    root, path = Path(summary["output_root"]), Path(name)
    C.require(root.is_absolute() and path.is_absolute() and ".." not in path.parts,
              "evidence path must be absolute and normalized")
    C.require(path.is_relative_to(root), "evidence is outside this run")
    result = path.relative_to(root).as_posix()
    C.require(result not in (".", ARCHIVE) and PurePosixPath(result).as_posix() == result,
              "invalid retained evidence member")
    return result


def expected_records(summary, supplied=None):
    root = Path(summary["output_root"])
    targets = [Path(path) for path in summary["cargo_targets"].values()]
    records = {}

    def retained(path):
        value = Path(path)
        return value.is_absolute() and value.is_relative_to(root) and not any(
            value.is_relative_to(target) for target in targets)

    def add(row):
        name = row["path"]
        if not retained(name):
            return
        rel = relative(summary, name)
        current = {key: row[key] for key in ("path", "bytes", "sha256", "mode")}
        C.require(type(current["bytes"]) is int and current["bytes"] >= 0
                  and type(current["mode"]) is int and 0 <= current["mode"] <= 0o7777
                  and len(current["sha256"]) == 64,
                  "malformed retained evidence identity")
        C.require(rel not in records or records[rel] == current,
                  "two retained identities disagree: " + rel)
        records[rel] = current

    def walk(value):
        if isinstance(value, dict):
            if value.get("name") == STAGE:
                return
            if {"path", "bytes", "sha256", "mode"} <= set(value):
                add(value)
            for key, child in value.items():
                if key != "retained_evidence_archive":
                    walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)

    walk(summary)
    for key in ("external_configuration_hashes", "external_artifact_hashes"):
        for path, digest in summary.get(key, {}).items():
            if not retained(path):
                continue
            rel = relative(summary, path)
            row = C.identity(path) if supplied is None else supplied.get(rel)
            C.require(isinstance(row, dict) and row["path"] == path and row["sha256"] == digest,
                      "unbound configuration or runtime artifact: " + path)
            add(row)
    C.require(records and "source.tar" in records and "source-inventory.json" in records,
              "current source retention is required")
    return dict(sorted(records.items()))


def verify_archive(path, entries):
    observed = set()
    with tarfile.open(path, "r|gz") as bundle:
        for member in bundle:
            C.require(member.isfile() and member.name in entries and member.name not in observed,
                      "unexpected or duplicate transported evidence member")
            row = entries[member.name]
            C.require(member.size == row["bytes"] and member.mode == row["mode"],
                      "transported size or original mode differs: " + member.name)
            digest = hashlib.sha256()
            size = 0
            with bundle.extractfile(member) as source:
                while block := source.read(1024 * 1024):
                    size += len(block)
                    digest.update(block)
            C.require(size == row["bytes"] and digest.hexdigest() == row["sha256"],
                      "transported bytes differ: " + member.name)
            observed.add(member.name)
    C.require(observed == set(entries), "transported evidence is incomplete")


def freeze(run):
    entries = expected_records(run.summary)
    destination = run.output / ARCHIVE
    with destination.open("xb") as output:
        with tarfile.open(fileobj=output, mode="w:gz", compresslevel=1) as archive:
            for name, row in entries.items():
                source = Path(row["path"])
                C.require(C.identity(source) == row, "evidence changed before transport")
                info = tarfile.TarInfo(name)
                info.size, info.mode = row["bytes"], row["mode"]
                info.uid = info.gid = info.mtime = 0
                with source.open("rb") as stream:
                    archive.addfile(info, stream)
                C.require(C.identity(source) == row, "evidence changed during transport")
        output.flush()
        os.fsync(output.fileno())
    C.syncdir(destination.parent)
    verify_archive(destination, entries)
    C.require(expected_records(run.summary) == entries, "transport input census changed")
    value = {"schema": "codex.hia.retained-evidence-transport.v1",
             "archive": C.identity(destination), "entries": entries,
             "all_members_read_back": True, "cargo_targets_archived": False,
             "historical_pass_transferred": False}
    run.summary["retained_evidence_archive"] = value
    return value


def replay(repo, root, summary):
    recorded = summary.get("retained_evidence_archive", {})
    C.require(recorded.get("schema") == "codex.hia.retained-evidence-transport.v1"
              and recorded.get("all_members_read_back") is True
              and recorded.get("cargo_targets_archived") is False
              and recorded.get("historical_pass_transferred") is False,
              "current evidence transport was not completed")
    stages = {row["name"]: row for row in summary["stages"]}
    C.require(stages[STAGE].get("result") == recorded and stages[STAGE]["status"] == "passed",
              "transport stage differs from the recorded archive")
    path = root / ARCHIVE
    C.require(path.is_file() and not path.is_symlink()
              and path.stat().st_size == recorded["archive"]["bytes"]
              and C.sha(path) == recorded["archive"]["sha256"], "downloaded archive differs")
    entries = expected_records(summary, recorded["entries"])
    C.require(entries == recorded["entries"], "transported scope differs from the original run")
    verify_archive(path, entries)
    with tarfile.open(path, "r:gz") as bundle:
        with bundle.extractfile("source-inventory.json") as stream:
            source = json.load(stream)
        C.require(C.source_inventory(repo) == source, "current checkout differs from executed source")
        original = {row["path"]: (row["mode"], row["bytes"], row["sha256"])
                    for row in source["files"]}
        observed = {}
        with bundle.extractfile("source.tar") as stream, tarfile.open(fileobj=stream, mode="r|") as sources:
            for member in sources:
                name = member.name.removeprefix("source/")
                C.require(member.name == "source/" + name and name not in observed,
                          "unexpected archived source member")
                if member.issym():
                    raw, mode = member.linkname.encode(), "120000"
                else:
                    C.require(member.isfile(), "non-source archived member")
                    raw = sources.extractfile(member).read()
                    mode = "100755" if member.mode & 0o111 else "100644"
                observed[name] = (mode, len(raw), hashlib.sha256(raw).hexdigest())
        C.require(observed == original, "transported source archive is incomplete")
    final = stages["current-source-native-and-retained-ELFs-final"]["result"]
    C.require(final == {"source_archive_verified": True,
        "all_retained_test_and_non_test_ELFs_verified": True,
        "retained_bundle_count": len(summary["preserved_bundles"]),
        "native_artifacts_unchanged": True, "historical_pass_transferred": False},
        "original final custody was incomplete")
    return entries


def replay_bundle(root, summary, entries, stage):
    result = stage["result"]
    row = result["inventory"]
    path = root / relative(summary, row["path"])
    C.require(path.stat().st_size == row["bytes"] and C.sha(path) == row["sha256"],
              "compiled inventory bytes changed in transport")
    data = json.loads(path.read_bytes())
    packages = {suite["package-name"] for suite in data["rust-suites"].values()}
    C.require(len(packages) == 1, "one package is required per retained inventory")
    _, ids = C.inventory_rows(path, next(iter(packages)))
    bundle = result["preserved"]
    C.require(bundle in summary["preserved_bundles"] and ids == result["compiled_test_ids"]
              == bundle["compiled_test_ids"] and bundle["inventory"] == row,
              "retained inventory does not describe the compiled bundle")
    C.require(bundle["all_non_test_binaries_retained"] is True
              and bundle["all_files_and_parent_directories_fsynced"] is True
              and bundle["non_test_metadata"] == data["rust-build-meta"]["non-test-binaries"]
              and bundle["non_test_binary_count"] == len(bundle["non_test_binaries"]),
              "retained non-test binary census differs")
    C.require(sorted(row["binary_id"] for row in bundle["executables"]) == sorted(data["rust-suites"]),
              "retained executable census differs")
    expected_helpers = [(package, item) for package, items in
                        sorted(data["rust-build-meta"]["non-test-binaries"].items())
                        for item in items]
    actual_helpers = [(item["package_id"], item["metadata"])
                      for item in bundle["non_test_binaries"]]
    C.require(actual_helpers == expected_helpers,
              "non-test binary metadata does not have a retained artifact for every entry")
    target = Path(data["rust-build-meta"]["target-directory"])
    for item in bundle["non_test_binaries"]:
        metadata = item["metadata"]
        C.require(item["original"]["path"] == str(target / metadata["path"]),
                  "non-test artifact was retained from another target path")
    for item in [*bundle["executables"], *bundle["non_test_binaries"]]:
        old, saved = item["original"], item["preserved"]
        C.require(all(old[key] == saved[key] for key in ("bytes", "sha256", "mode"))
                  and entries.get(relative(summary, saved["path"])) == saved,
                  "independent ELF differs from its original executed artifact")
        if "binary_id" in item:
            suite = data["rust-suites"][item["binary_id"]]
            C.require(old["path"] == suite["binary-path"]
                      and item["test_ids"] == sorted([item["binary_id"], name] for name in suite["testcases"]),
                      "test executable or its IDs differ from the retained inventory")
    config = result["configuration"]
    C.require(entries.get(relative(summary, config["path"])) == config,
              "original nextest configuration is absent from transport")
    C.require(result.get("actual_ELFs_after_execution") == {
        "immutable_copies_verified": True, "current_target_verified": True,
        "executable_count": len(bundle["executables"]),
        "non_test_binary_count": len(bundle["non_test_binaries"])},
        "actual tested ELFs were not checked after execution")
    return data, ids
