"""Build the frozen Prompt oracle's SHA2 closure in an isolated offline project.

The existing dependency producer retains exact crate archives, features, Cargo
events, fresh artifacts and process limits. Its source authority is shared with
NDU; every selected package must also match the Prompt oracle's own frozen lock.
"""
import hashlib
import json
from pathlib import Path
import sys
import tomllib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE.parent))

import ndu_reference_report as dependency_reports
import validate
import validation_matrix

REGISTRY = "registry+https://github.com/rust-lang/crates.io-index"
DEPENDENCY_ROOT = "hepta-ndu-original-dependencies"


def require(value, message):
    if not value:
        raise ValueError(message)


def frozen_closure(original_lock, expected):
    """Admit the shared active closure against feea's independent original lock."""
    packages = original_lock["package"]
    index = {(row["name"], row["version"], row.get("source")): row for row in packages}
    require(len(index) == len(packages), "duplicate original dependency identity")

    def resolve(spelling):
        fields = spelling.split()
        require(1 <= len(fields) <= 3, "invalid original dependency reference")
        matches = [row for row in packages if row["name"] == fields[0]
                   and (len(fields) < 2 or row["version"] == fields[1])
                   and (len(fields) < 3 or "(" + row.get("source", "") + ")" == fields[2])]
        require(len(matches) == 1, "missing or ambiguous original dependency: " + spelling)
        row = matches[0]
        return row["name"], row["version"], row.get("source")

    root = expected.get(DEPENDENCY_ROOT)
    require(root == {"dependencies": ["sha2"], "version": "0.0.0"},
            "shared dependency project no longer contains only SHA2")
    selected = {name: (name, row["version"], REGISTRY)
                for name, row in expected.items() if name != DEPENDENCY_ROOT}
    owner = index.get(("codex-hepta-types", "0.0.0", None))
    require(owner is not None and "sha2" in selected, "missing original type owner or SHA2")
    sha2_dependencies = [resolve(value) for value in owner.get("dependencies", [])
                         if value.split()[0] == "sha2"]
    require(sha2_dependencies == [selected["sha2"]],
            "shared SHA2 differs from the original Prompt type dependency")
    bindings = []
    for name, key in sorted(selected.items()):
        actual, wanted = index.get(key), expected[name]
        require(actual is not None and actual.get("checksum") == wanted["checksum"],
                "shared dependency differs from the original Prompt lock: " + name)
        original_edges = {resolve(value) for value in actual.get("dependencies", [])}
        require(set(wanted["dependencies"]) <= set(selected), "shared dependency closure is incomplete")
        active_edges = {selected[value] for value in wanted["dependencies"]}
        require(active_edges <= original_edges, "active dependency edge differs from original: " + name)
        bindings.append({"name": name, "version": key[1], "source": key[2],
                         "checksum": wanted["checksum"],
                         "active_dependencies": sorted(wanted["dependencies"])})
    return {"schema": "codex.hia.prompt-selection-original-dependencies.v1",
            "packages": bindings, "type_owner_sha2": list(selected["sha2"])}


def dependencies(work, rustc, env, original_lock, report, *, track, command):
    fixture = dependency_reports.runtime.FIXTURE
    expected_path = fixture / "dependency-authority/build-expectations.json"
    track(report, expected_path)
    expected = json.loads(expected_path.read_bytes())
    report["original_dependency_lock_binding"] = frozen_closure(
        tomllib.loads(original_lock.decode()), expected["expected_lock"])
    for name in dependency_reports.HELPERS:
        track(report, ROOT / name)
    track(report, Path(__file__))

    # Derive the same complete candidate identity used by the ordinary gates.
    # The unchanged producer independently binds these current source bytes.
    candidate = validation_matrix.identity(ROOT, validate.manifest(ROOT), validate.source_state(ROOT))
    reports = work / "reports"
    reports.mkdir()
    candidate_path = reports / "ndu-original-candidate.json"
    candidate_path.write_text(json.dumps(candidate, indent=2, sort_keys=True) + "\n")
    candidate_row = track(report, candidate_path)
    for name in candidate["files"]:
        track(report, ROOT / name)
    observation = {"path": str(rustc), "sha256": hashlib.sha256(rustc.read_bytes()).hexdigest(),
                   "version": report["original_rustc_version"]}
    environment, profile_observation = validate.ndu_shared_original_environment(env)
    report["original_dependency_profile_environment"] = profile_observation
    cache = Path(environment.get("CARGO_HOME", str(Path.home() / ".cargo"))) / "registry/cache/index.crates.io-1949cf8c6b5b557f"
    output = work / "ndu-original-dependencies"
    report_path = reports / "ndu-original-dependencies.json"
    command([sys.executable, "-B", HERE / "ndu_original_dependencies.py",
             "--rustc", rustc, "--rustc-observation", json.dumps(observation, sort_keys=True),
             "--archive-cache", cache, "--candidate-identity", candidate_path,
             "--candidate-identity-sha256", candidate_row["sha256"],
             "--output", output, "--report", report_path],
            work, "original-dependencies", report, environment, 130)
    _, captured = dependency_reports.admit_dependencies(report_path)
    require(captured["candidate"]["value"] == candidate, "dependency producer used another candidate")

    def retain(value):
        if isinstance(value, dict):
            if {"path", "bytes", "sha256"} <= value.keys():
                actual = track(report, Path(value["path"]))
                require(all(actual[key] == value[key] for key in ("bytes", "sha256")),
                        "captured dependency input changed")
            for child in value.values():
                retain(child)
        elif isinstance(value, list):
            for child in value:
                retain(child)

    retain(captured)
    report["original_dependency_report"] = track(report, report_path)
    sha2 = Path(captured["actual_sha2_rlib"]["path"]).resolve(strict=True)
    directory = output / "target" / dependency_reports.runtime.TARGET / "debug/deps"
    require(sha2.parent == directory, "original SHA2 artifact escaped its fresh target")
    rows = []
    for path in sorted(directory.iterdir()):
        require(path.is_file() and not path.is_symlink(), "unexpected original dependency entry")
        rows.append(track(report, path))
    report["original_dependency_artifact"] = captured["actual_compile_graph"]["artifacts"]["sha2:library"]["event"]
    report["original_dependency_inputs"] = rows
    report["original_dependency_target"] = str(output / "target")
    return directory, sha2, rows
