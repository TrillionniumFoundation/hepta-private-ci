"""Compile all frozen original Types modules against the audited real SHA2 unit."""

from pathlib import Path

from learning_ledger_support import copy_frozen, execute, record, require

HERE = Path(__file__).resolve().parent
FROZEN_TYPES = HERE / "fixtures/ndu_original_reference/frozen"


def original_types_path(name):
    relative = Path(name)
    require(name.startswith("codex-rs/hepta-types/") and ".." not in relative.parts,
            "original Types path differs")
    return FROZEN_TYPES / (name + ".txt")


def compile_original_types(work, rustc, cc, closure, manifest, proofs, env, report):
    """Use the current Cargo producer only for its independently frozen SHA2 graph."""
    require(closure["passed"] is True
            and set(closure["roots"]) == {"codex_hepta_types", "sha2"},
            "original Types requires the audited Types/SHA2 dependency producer")
    source = work / "original-types-source"
    source.mkdir()
    copies = []
    for name, expected in manifest["types_sources"].items():
        row = copy_frozen(original_types_path(name), source / name, expected["sha256"])
        require(row["bytes"] == expected["bytes"], "copied original Types size differs")
        proofs.extend((row["source_identity"], row["frozen_identity"]))
        copies.append({"original_path": name, **row})
    require(len(copies) == 23 and sum(row["original_path"].endswith(".rs") for row in copies) == 22,
            "complete original Types module inventory differs")
    library = work / "libcodex_hepta_types_original.rlib"
    command = [str(rustc), "--edition=2024", "--crate-name=codex_hepta_types", "--crate-type=rlib",
               "-C", "opt-level=0", "-C", "debuginfo=1", "-C", "debug-assertions=yes",
               "-C", "overflow-checks=yes", "-C", "linker=" + str(cc),
               str(source / "codex-rs/hepta-types/src/lib.rs"),
               "--extern", "sha2=" + closure["roots"]["sha2"],
               "-L", "dependency=" + str(work / "frozen-dependencies/deps"), "-o", str(library)]
    executed = execute("frozen-original-types-rustc", command, work, report, env,
                       cwd=source / "codex-rs/hepta-types", timeout=180)
    frozen = copy_frozen(library, work / "libcodex_hepta_types_original.frozen.rlib")
    proofs.extend((frozen["source_identity"], frozen["frozen_identity"]))
    roots = {"codex_hepta_types": frozen["frozen_identity"]["path"],
             "sha2": closure["roots"]["sha2"]}
    require(roots["codex_hepta_types"] != closure["roots"]["codex_hepta_types"],
            "current dependency-producer Types must not supply the historical oracle")
    report["original_types_compilation"] = {
        "source_revision": manifest["revision"], "types_features": [],
        "source_root": str(source), "source_copies": copies,
        "command": executed, "binary": frozen["frozen_identity"],
        "sha2": record(roots["sha2"]), "roots": roots,
        "current_dependency_producer_types_used_as_expected": False,
        "actual_original_types_compiled": True,
        "scope": "All 22 unchanged historical Types modules; real SHA2 from the audited Cargo fingerprint closure."}
    return roots
