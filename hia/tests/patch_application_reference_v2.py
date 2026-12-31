"""Exact source admission for the published write-error reference.

No v1 oracle changes. This establishes provenance only; the complete reference,
actual default owner and actual native owner still require behavioral comparison.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

from file_update_oracle import identity
from patch_effects_oracle import admission as legacy

REFERENCE = "a53d6606382f736cc1069078a7b5589b015094c3"
REFERENCE_TREE = "44ae31b5929f5c057e82ffef68a5fd75edd0ce3d"
LIB_SHA = "2a72afc9b9c8514bc64b4d97400d5d1cf1ff5b2aee9bb6f4aa2b0e45531d4894"
TEST_SHA = "c19e41aeef5fe6b36b304377179e58e4dcc500155dcc1a196abed328e2c6c39e"
OBSERVER_PATH = "hia/tests/patch_effects_oracle/observed_fs.rs"
OBSERVER_BEFORE = "3e79e65ff366f3b938dcf87b6ae08c81a1fa15e8"
OBSERVER_AFTER = "e8a11b50cc6a5d3a2bf2517c9a96c024e2c8cb0f"
OBSERVER_SHA256 = "7bc228b84ea3c8f58cdb5eb987d2a52d6ce86aaec3333f0ae1d79e9958e94374"
RETAINED_V1 = {
    "hia/tests/patch_effects_oracle/admission.py":
        "524da7b2e4c88b4b7477ebe06bcbd89dda21b006e2c8027bff252d407b194f88",
    "hia/tests/file_update_oracle/identity.py":
        "16c2fa02a1b4013e156ad07ac94cf1fc7248543ea3a2926cb2c08ba078d85226",
    "hia/tests/file_update_oracle/cargo.py":
        "d05261823f3ab82d0ac4c8696be79f17d04b2f510ec0b8bbe4fa0368233bad0e",
}
OLD_WRITE = b'''            writeln!(stderr, "{msg}").map_err(|error| {
                ApplyPatchFailure::new(ApplyPatchError::from(error), delta.clone())
            })?;
'''
NEW_WRITE = b'''            // Preserve the existing write-failure prefix used by sandbox denial detection.
            // Other error messages retain their historical formatting and classification.
            if msg.starts_with("Failed to write file ") {
                writeln!(stderr, "{error:#}")
            } else {
                writeln!(stderr, "{msg}")
            }
            .map_err(|error| ApplyPatchFailure::new(ApplyPatchError::from(error), delta.clone()))?;
'''
TEST_REGISTRATION = b'''#[cfg(test)]
#[path = "error_output_tests.rs"]
mod error_output_tests;

'''
OLD_NATIVE_MODULE = b'#[cfg(feature = "hia-native")]\nmod hia_native;\n'
ROOT_TESTS = b'#[cfg(test)]\nmod tests {\n'


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def fingerprint(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def replace_once(raw, before, after, label):
    require(raw.count(before) == 1, "missing or duplicated exact source change: " + label)
    return raw.replace(before, after, 1)


def snapshot(repo, destination):
    tree = identity.git(repo, "rev-parse", REFERENCE + ":" + identity.CRATE).decode().strip()
    require(tree == REFERENCE_TREE, "published complete v2 reference tree differs")
    entries = identity.git(repo, "ls-tree", "-r", "-z", REFERENCE, identity.CRATE).split(b"\0")
    records = {}
    destination.mkdir(parents=True, exist_ok=False)
    for entry in filter(None, entries):
        info, relative = entry.split(b"\t", 1)
        mode, kind, blob = info.decode().split()
        name = relative.decode()
        require(kind == "blob" and mode in {"100644", "100755"}, "unsupported reference entry")
        path = destination / name
        require(path.is_relative_to(destination / identity.CRATE), "reference path escaped crate")
        raw = identity.git(repo, "cat-file", "blob", blob)
        record = fingerprint(raw)
        require(record["git_blob"] == blob, "reference bytes differ from Git object")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        path.chmod(int(mode, 8) & 0o777)
        records[name] = {"mode": mode, **record}
    require(len(records) == 102, "published complete v2 crate inventory differs")
    require(records[identity.CRATE + "/src/lib.rs"]["sha256"] == LIB_SHA,
            "published complete v2 library differs")
    require(records[identity.CRATE + "/src/error_output_tests.rs"]["sha256"] == TEST_SHA,
            "published physical-I/O regression differs")
    return {"commit": REFERENCE, "crate_tree": tree, "crate_files": len(records), "files": records}


def verify_snapshot(root, manifest):
    files = {str(p.relative_to(root)) for p in (root / identity.CRATE).rglob("*") if p.is_file()}
    require(files == set(manifest["files"]), "complete v2 reference inventory changed")
    for relative, record in manifest["files"].items():
        path = root / relative
        require(not path.is_symlink() and fingerprint(path.read_bytes()) ==
                {key: record[key] for key in ("bytes", "sha256", "git_blob")},
                "complete v2 reference bytes changed: " + relative)
        require(path.stat().st_mode & 0o777 == int(record["mode"], 8) & 0o777,
                "complete v2 reference mode changed: " + relative)


def recover_v1_projection(source, destination):
    projected = replace_once(source, NEW_WRITE, OLD_WRITE, "physical write error formatting")
    projected = replace_once(projected, TEST_REGISTRATION, b"", "physical I/O test registration")
    path = destination / identity.CRATE / "src/lib.rs"
    path.parent.mkdir(parents=True, exist_ok=False)
    path.write_bytes(projected)
    # This unchanged v1 code removes only its 33 exact routing edits and checks
    # every recovered byte against the frozen original library.
    recovered = legacy.recover_lib(destination)
    return {"projection": fingerprint(projected), "complete_v1_recovery": recovered}


def admit(producer, reference_repo, output):
    require(sys.flags.optimize == 0, "source admission cannot disable assertions")
    producer, reference_repo = producer.resolve(strict=True), reference_repo.resolve(strict=True)
    output = identity.outside(output, (producer, reference_repo))
    require(not output.exists(), "source admission output must be a new external directory")
    current = identity.clean_identity(producer)
    for relative, expected in RETAINED_V1.items():
        require(identity.sha(producer / relative) == expected, "retained v1 helper changed: " + relative)
    require(Path(legacy.__file__).resolve() == producer / "hia/tests/patch_effects_oracle/admission.py",
            "v1 helper must come from the producing checkout")
    output.mkdir(parents=True)
    # The published formatter moved one file-level import. Keep the v1 pin
    # intact and prove the entire prior observer by undoing only that move.
    observer_commit = identity.git(reference_repo, "cat-file", "commit", OBSERVER_AFTER)
    parents = [line[7:].decode() for line in observer_commit.split(b"\n\n", 1)[0].splitlines()
               if line.startswith(b"parent ")]
    require(parents == [OBSERVER_BEFORE], "observer formatting provenance differs")
    old_observer = identity.git(reference_repo, "show", OBSERVER_BEFORE + ":" + OBSERVER_PATH)
    new_observer = identity.git(reference_repo, "show", OBSERVER_AFTER + ":" + OBSERVER_PATH)
    require(fingerprint(old_observer)["sha256"] == legacy.OBSERVER_HASHES["observed_fs.rs"],
            "retained complete v1 observer differs")
    require(fingerprint(new_observer)["sha256"] == OBSERVER_SHA256 and
            (producer / OBSERVER_PATH).read_bytes() == new_observer,
            "published complete v2 observer differs")
    import_line = b"use codex_exec_server::LOCAL_FS;\n"
    old_lines = old_observer.splitlines(keepends=True)
    new_lines = new_observer.splitlines(keepends=True)
    require(old_lines.count(import_line) == new_lines.count(import_line) == 1 and
            old_lines[9] == new_lines[15] == import_line,
            "versioned observer import locations differ")
    new_lines.insert(9, new_lines.pop(15))
    require(b"".join(new_lines) == old_observer,
            "one import move must recover the entire unchanged v1 observer")
    observer_root = output / "observer-reference"
    observer_root.mkdir()
    (observer_root / "v1-observed_fs.rs").write_bytes(old_observer)
    (observer_root / "v2-observed_fs.rs").write_bytes(new_observer)
    (observer_root / "published-commit.txt").write_bytes(observer_commit)
    observer_reference = {"path": OBSERVER_PATH, "before_commit": OBSERVER_BEFORE,
        "after_commit": OBSERVER_AFTER, "before": fingerprint(old_observer),
        "after": fingerprint(new_observer), "moved_import": import_line.decode().strip(),
        "before_line": 10, "after_line": 16, "entire_prior_file_recovered": True,
        "retained_v1_pin": legacy.OBSERVER_HASHES["observed_fs.rs"],
        "observer_logic_or_assertions_replaced": False}
    reference_root = output / "reference"
    manifest = snapshot(reference_repo, reference_root)
    (output / "reference-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    old = identity.git(reference_repo, "show", identity.BASE + ":" + identity.CRATE + "/src/lib.rs")
    require(fingerprint(old) == {"bytes": 47657, "sha256": legacy.ORIGINAL_LIB_SHA256,
                               "git_blob": legacy.ORIGINAL_LIB_BLOB}, "retained v1 original changed")
    expected = replace_once(old, OLD_NATIVE_MODULE, b"", "obsolete default native module")
    expected = replace_once(expected, OLD_WRITE, NEW_WRITE, "published default formatting fix")
    expected = replace_once(expected, ROOT_TESTS, TEST_REGISTRATION + ROOT_TESTS, "published test")
    require(expected == (reference_root / identity.CRATE / "src/lib.rs").read_bytes(),
            "full published v2 library has an unreviewed change relative to v1")
    source = (producer / identity.CRATE / "src/lib.rs").read_bytes()
    current_test = (producer / identity.CRATE / "src/error_output_tests.rs").read_bytes()
    require(current_test == (reference_root / identity.CRATE / "src/error_output_tests.rs").read_bytes(),
            "producer does not retain the whole published I/O regression")
    recovered = recover_v1_projection(source, output / "v1-projection")
    mutations = {
        "unrelated_library_edit": b"const UNREVIEWED: () = ();\n" + source,
        "missing_format_fix": replace_once(source, NEW_WRITE, OLD_WRITE, "probe format"),
        "missing_regression": replace_once(source, TEST_REGISTRATION, b"", "probe registration"),
        "duplicate_format_fix": source + NEW_WRITE,
    }
    rejected = []
    for name, mutated in mutations.items():
        try:
            recover_v1_projection(mutated, output / ("mutation-" + name))
        except RuntimeError:
            rejected.append(name)
        else:
            raise RuntimeError("unreviewed source mutation admitted: " + name)
    try:
        legacy.recover_lib(producer)
    except RuntimeError as error:
        require(str(error) == "inverse routing must recover the entire unchanged original lib.rs",
                "v1 rejected the candidate for an unexpected reason")
    else:
        raise RuntimeError("unchanged v1 gate admitted a changed default reference")
    verify_snapshot(reference_root, manifest)
    require(identity.clean_identity(producer) == current, "producer changed during source admission")
    return {"schema": "codex.hia.patch-application-source-reference.v2", "passed": True,
            "producer": current, "reference": manifest, "reference_root": str(reference_root),
            "candidate_library": fingerprint(source), "retained_v1_helpers": RETAINED_V1,
            "observer_reference": observer_reference,
            "retained_v1_reference": {"commit": identity.BASE, "crate_tree": identity.CRATE_TREE,
                                      "library": fingerprint(old)},
            "source_version_projection": recovered, "rejected_mutations": rejected,
            "v1_current_source_rejection_retained": True, "behavior_qualified": False,
            "historical_behavior_reexecuted": False,
            "required_next_step": "Compile the whole reference; compare complete actual default/native public observations without normalization."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("producer", "reference-repo", "work-dir", "report"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    report = identity.outside(args.report, (args.producer.resolve(), args.reference_repo.resolve()))
    require(not report.exists(), "refusing to overwrite a source admission report")
    result = admit(args.producer, args.reference_repo, args.work_dir)
    report.parent.mkdir(parents=True, exist_ok=True)
    with report.open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"passed": True, "behavior_qualified": False, "reference": REFERENCE,
                      "producer": result["producer"], "report": str(report)}))


if __name__ == "__main__":
    main()
