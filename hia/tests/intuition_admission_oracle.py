"""Run unchanged typed Rust admission, canonical encoders, and Digest32 twice."""
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import struct
import sys
import tomllib

from automation_interval_math_oracle import command, identity
from intuition_admission_cases import DIGEST_FIELDS, batch_input, cases, encode_request

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MANIFEST = HERE / "fixtures/intuition_admission/manifest.json"
REVISION = "c9aecced79779485e57883d3e967137e7a887612"
PACKAGE = "hepta-intuition-admission-original-oracle"
BINARY = "intuition_admission_original"
CARGO_MANIFEST = '''[package]
name = "hepta-intuition-admission-original-oracle"
version = "0.0.0"
edition = "2024"

[workspace]

[[bin]]
name = "intuition_admission_original"
path = "original_oracle.rs"

[features]
hia-native = []

[dependencies]
sha2 = "=0.10.9"

[profile.checked]
inherits = "dev"
opt-level = 0
overflow-checks = true
debug = 0
incremental = false

[profile.optimized]
inherits = "release"
opt-level = 2
overflow-checks = false
debug = 0
incremental = false
'''


def admitted_bytes(row):
    path = ROOT / row["path"]
    actual = identity(path)
    assert all(actual[k] == row[k] for k in ("bytes", "sha256", "git_blob")), path
    return path.read_bytes()


def source():
    manifest = json.loads(MANIFEST.read_bytes())
    assert manifest["schema"] == "codex.hia.intuition-admission-original.v1"
    assert manifest["revision"] == REVISION
    original_manifest = json.loads(admitted_bytes(manifest["original_manifest"]))
    assert original_manifest["revision"] == REVISION
    assert original_manifest["files"] == manifest["files"]
    originals = {name: admitted_bytes(row) for name, row in manifest["files"].items()}
    blocks = {}
    for name, row in manifest["blocks"].items():
        raw = originals[row["file"]][row["byte_start"]:row["byte_end"]]
        assert len(raw) == row["bytes"]
        assert hashlib.sha256(raw).hexdigest() == row["sha256"]
        assert hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == row["git_blob"]
        blocks[name] = raw.decode("utf-8")
    assert manifest["original_admission_functions"] == [
        "validate_request", "canonical_candidate_set_digest_v1",
        "canonical_candidate_order_digest_v1", "validate_candidate_count", "push_id", "push_len",
    ]
    assert manifest["whole_original_modules"] == [
        "types_bounded", "types_identity", "types_fixed", "types_digest",
    ]
    authority = json.loads(admitted_bytes(manifest["dependency_authority"]))
    assert authority["original_revision"] == REVISION
    assert "sha2 0.10.9" in authority["declaring_package"]["dependencies"]
    generated = "#![allow(dead_code)]\nuse std::collections::BTreeSet;\nuse std::io::{self, Read, Write};\n"
    for name in manifest["whole_original_modules"]:
        generated += "mod " + name + " {\n" + originals[name].decode() + "\n}\n"
    generated += (
        "pub use types_bounded::{BoundedText, BoundedValueError};\n"
        "use types_identity::{AuthorityPosture, StableId};\n"
        "use types_fixed::{FixedQ32, ProbabilityQ32};\n"
        "use types_digest::Digest32;\n"
    )
    for name in ["max_candidates", "types", *manifest["original_admission_functions"]]:
        generated += "\n" + blocks[name] + "\n"
    generated += "\n" + admitted_bytes(manifest["framing"]).decode("utf-8")
    return generated, manifest


def lock_packages(raw, authority):
    rows = tomllib.loads(raw.decode("utf-8"))["package"]
    keys = ("name", "version", "source", "checksum")
    allowed = {tuple(row.get(k) for k in keys) for row in authority["allowed_packages"]}
    selected = []
    for row in rows:
        if row["name"] == PACKAGE:
            assert row["version"] == "0.0.0" and "source" not in row
            continue
        actual = tuple(row.get(k) for k in keys)
        assert actual in allowed, ("dependency drift from original lock", actual)
        selected.append({k: row.get(k) for k in keys})
    assert [p["version"] for p in selected if p["name"] == "sha2"] == ["0.10.9"]
    return selected


def compile_originals(work, rustc, report, *, cargo=None):
    work = Path(work).resolve(strict=True)
    rustc = Path(rustc).resolve(strict=True)
    cargo = Path(cargo).resolve(strict=True) if cargo else rustc.with_name("cargo").resolve(strict=True)
    assert rustc.is_file() and cargo.is_file(), "explicit Rust 1.96 compiler and Cargo required"
    report.setdefault("inputs", {})
    text, manifest = source()
    authority = json.loads(admitted_bytes(manifest["dependency_authority"]))
    version = command([rustc, "--version", "--verbose"], work, "admission-rustc-version", report).read_text()
    assert version.splitlines()[0].split()[1] == "1.96.0", version
    cargo_version = command([cargo, "--version"], work, "admission-cargo-version", report).read_text()
    assert cargo_version.split()[1] == "1.96.0", cargo_version
    sysroot_text = command([rustc, "--print", "sysroot"], work, "admission-rustc-sysroot", report).read_text()
    sysroot = Path(sysroot_text.strip()).resolve(strict=True)
    tool_paths = {rustc, cargo, (sysroot / "bin/rustc").resolve(strict=True)}
    tool_paths.update(p.resolve(strict=True) for p in (sysroot / "lib").glob("*rustc_driver*"))
    tool_paths.update(p.resolve(strict=True) for p in (sysroot / "lib").glob("*LLVM*"))
    assert any("rustc_driver" in str(p) for p in tool_paths)
    report["original_tool_inputs"] = {str(p): identity(p) for p in sorted(tool_paths)}
    report["inputs"].update({p: row["sha256"] for p, row in report["original_tool_inputs"].items()})
    project = work / "typed-original-project"
    project.mkdir()
    generated = project / "original_oracle.rs"
    generated.write_text(text, encoding="utf-8")
    cargo_manifest = project / "Cargo.toml"
    cargo_manifest.write_text(CARGO_MANIFEST, encoding="utf-8")
    lock_seed = MANIFEST.parent / "original.Cargo.lock"
    seed_before = identity(lock_seed)
    seed_bytes = lock_seed.read_bytes()
    assert authority["original_revision"] == REVISION
    assert all(seed_before[key] == authority["original_lock"][key]
               for key in ("bytes", "sha256", "git_blob")), "complete original Cargo lock differs"
    report["inputs"][str(lock_seed)] = seed_before["sha256"]
    sha2_rows = [p for p in tomllib.loads(seed_bytes.decode())["package"]
                 if p["name"] == "sha2" and p["version"] == "0.10.9"]
    original_sha2 = [p for p in authority["allowed_packages"] if p["name"] == "sha2"]
    assert sha2_rows == original_sha2, "frozen seed must retain the original sha2 package"
    lock = project / "Cargo.lock"
    lock.write_bytes(seed_bytes)
    target = project / "target"
    # A separate, non-native oracle project uses the unchanged Rust source and
    # original library. It does not run product compilation or claim its policy gate.
    child = [sys.executable, "-c",
             "import os,sys; os.chdir(sys.argv[1]); os.execvpe(sys.argv[2],sys.argv[2:],os.environ)",
             str(project), "/usr/bin/env", "RUSTC_WRAPPER=", "RUSTC_WORKSPACE_WRAPPER=",
             "RUSTFLAGS=", "CARGO_ENCODED_RUSTFLAGS=", "RUSTC=" + str(rustc),
             "CARGO_TARGET_DIR=" + str(target), "CARGO_INCREMENTAL=0", str(cargo)]
    metadata_path = command(child + ["metadata", "--offline", "--format-version", "1",
                                    "--manifest-path", cargo_manifest],
                            work, "admission-original-metadata", report)
    metadata = json.loads(metadata_path.read_bytes())
    selected = lock_packages(lock.read_bytes(), authority)
    root_package = next(p for p in metadata["packages"] if p["name"] == PACKAGE)
    sha2_package = next(p for p in metadata["packages"] if p["name"] == "sha2")
    nodes = {p["id"]: p for p in metadata["resolve"]["nodes"]}
    assert nodes[root_package["id"]]["features"] == [], "original oracle cannot select native types"
    assert sorted(nodes[sha2_package["id"]]["features"]) == ["default", "std"]
    frozen_lock = identity(lock)
    report["original_source"] = identity(generated)
    report["original_source_authority"] = manifest
    report["original_dependency_authority"] = {
        "source": manifest["dependency_authority"], "seed": seed_before,
        "selected": selected, "sha2_features": nodes[sha2_package["id"]]["features"],
        "manifest": identity(cargo_manifest), "lock": frozen_lock,
    }
    binaries = {}
    for profile in ("checked", "optimized"):
        output = command(child + ["build", "--offline", "--locked", "--jobs", "1",
                                  "--manifest-path", cargo_manifest, "--profile", profile,
                                  "--message-format=json"],
                         work, "admission-original-build-" + profile, report)
        artifacts = [json.loads(line) for line in output.read_text().splitlines() if line]
        matches = [p for p in artifacts if p.get("reason") == "compiler-artifact"
                   and p.get("target", {}).get("name") == BINARY and p.get("executable")]
        assert len(matches) == 1, matches
        binary = Path(matches[0]["executable"]).resolve(strict=True)
        assert binary.is_relative_to(target.resolve(strict=True)), binary
        assert identity(lock) == frozen_lock, "locked oracle build changed dependencies"
        assert identity(lock_seed) == seed_before, "oracle modified frozen historical lock"
        binaries[profile] = binary
        report.setdefault("original_binaries", {})[profile] = identity(binary)
        report["inputs"][str(binary)] = identity(binary)["sha256"]
    return binaries


def original_debug(status):
    names = ["", "CandidateCountOutOfRange", "CandidateSetMismatch",
             "CandidateOrderDigestMismatch", "CandidateCountMismatch",
             "ArtifactPolicyMismatch", "ArtifactObjectiveMismatch",
             "ArtifactGenerationMismatch", "ArtifactWindowInvalid", "ArtifactExpired",
             "CalibrationQualityInsufficient", "OodQualityInsufficient"]
    if status == 0:
        return "Ok(())"
    if 1 <= status <= 11:
        return "Err(" + names[status] + ")"
    if 256 <= status < 272:
        return "Err(EmptyDigest(" + json.dumps(DIGEST_FIELDS[status - 256][1]) + "))"
    if 513 <= status < 640:
        return "Err(NonCanonicalCandidateOrder)"
    if 768 <= status < 896:
        return 'Err(EmptyDigest("candidate support"))'
    raise AssertionError(("unexpected typed admission code", status))


def frame_from_typed(request, computed):
    r, c, o, b = request, request["calibration"], request["ood"], request["completeness"]
    count = len(r["candidates"])
    header = [1, count, b["candidate_count"], r["policy_generation"], r["sequence"],
              c["generation"], c["valid_from_sequence"], c["expires_after_sequence"], c["measured_ece_ppm"],
              o["generation"], o["valid_from_sequence"], o["expires_after_sequence"],
              o["measured_false_acceptance_ppm"], r["maximum_ece_ppm"],
              r["maximum_ood_false_acceptance_ppm"], 0]
    out = bytearray(struct.pack("<16Q", *header))
    for field, _ in DIGEST_FIELDS:
        value = r
        for part in field.split("."):
            value = value[part]
        out.extend(bytes.fromhex(value))
    for value in [c["policy_digest"], o["policy_digest"], c["objective_class_digest"]]:
        out.extend(bytes.fromhex(value))
    assert len(computed) == 64
    out.extend(computed)
    assert len(out) == 800
    if 1 <= count <= 128:
        for candidate in r["candidates"]:
            identifier = candidate["candidate_id"].encode("utf-8")
            assert 1 <= len(identifier) <= 128
            out.extend(struct.pack("<Q", len(identifier)))
            out.extend(identifier + bytes(128 - len(identifier)))
            out.extend(bytes.fromhex(candidate["support_digest"]))
    else:
        assert computed == bytes(64), "invalid-count original frame must not compute digest helpers"
    return bytes(out)


class PairedReader:
    def __init__(self, raw):
        self.raw, self.at = raw, 0

    def take(self, size):
        end = self.at + size
        assert size >= 0 and end <= len(self.raw), "truncated original Rust output"
        result = self.raw[self.at:end]
        self.at = end
        return result

    def u32(self):
        return struct.unpack("<I", self.take(4))[0]

    def field(self, maximum):
        size = self.u32()
        assert size <= maximum, ("unbounded original output", size, maximum)
        return self.take(size)


def decode_pairs(raw, specs):
    reader = PairedReader(raw)
    assert reader.take(8) == b"IADMPA01"
    assert reader.u32() == len(specs)
    output = []
    for spec in specs:
        label = reader.field(256).decode("utf-8")
        assert label == spec["label"], "original case order changed"
        normalized = reader.field(100_000)
        frame = reader.field(22_304)
        expected = reader.take(24)
        original_result = reader.field(512).decode("utf-8")
        count = len(spec["request"]["candidates"])
        assert len(frame) == 800 + (168 * count if 1 <= count <= 128 else 0)
        schema, reply_count, status = struct.unpack("<3Q", expected)
        assert (schema, reply_count) == (1, count)
        assert status == spec["expected_status"], (label, status, spec["expected_status"], original_result)
        assert original_result == original_debug(status), (label, original_result, status)
        typed = deepcopy(spec["request"])
        for i, field in enumerate(("candidate_set_digest", "canonical_order_digest")):
            supplied = frame[416 + i * 32:448 + i * 32]
            computed = frame[736 + i * 32:768 + i * 32]
            mode = spec["set_mode" if i == 0 else "order_mode"]
            wanted = bytes.fromhex(typed["completeness"][field])
            if 1 <= count <= 128 and mode != 1:
                wanted = bytearray(computed)
                if mode == 2:
                    wanted[spec["set_xor" if i == 0 else "order_xor"]] ^= 1
                wanted = bytes(wanted)
            assert supplied == wanted, (label, "original digest constructor")
            typed["completeness"][field] = supplied.hex()
        resolved = {"request": typed, "set_mode": 1, "order_mode": 1, "set_xor": 0, "order_xor": 0}
        assert encode_request(resolved) == normalized, (label, "full typed original roundtrip")
        assert frame_from_typed(typed, frame[736:800]) == frame, (label, "full frame layout")
        output.append({"label": label, "frame": frame, "expected": expected,
                       "status": status, "original_result": original_result,
                       "typed_request": typed})
    assert reader.at == len(raw), "trailing original Rust output"
    by_label = {row["label"]: row for row in output}
    for spec in specs:
        if "binding_against" not in spec:
            continue
        actual, baseline = by_label[spec["label"]]["frame"], by_label[spec["binding_against"]]["frame"]
        assert actual[736:768] != baseline[736:768], (spec["label"], "set encoding did not bind changed field")
        assert (actual[768:800] != baseline[768:800]) == spec["order_digest_changes"], spec["label"]
    return output


def paired_cases(work, binaries, report):
    work = Path(work).resolve(strict=True)
    assert set(binaries) == {"checked", "optimized"}
    specs = cases()
    source_path = work / "typed-case-specifications.json"
    with source_path.open("x", encoding="utf-8") as output:
        json.dump(specs, output, indent=2, sort_keys=True)
        output.write("\n")
    input_path = work / "typed-case-inputs.bin"
    with input_path.open("xb") as output:
        output.write(batch_input(specs))
    streams = {}
    for profile in ("checked", "optimized"):
        binary = Path(binaries[profile]).resolve(strict=True)
        assert identity(binary) == report["original_binaries"][profile]
        streams[profile] = command([binary], work, "admission-original-run-" + profile,
                                   report, stdin_path=input_path)
    checked, optimized = (streams[p].read_bytes() for p in ("checked", "optimized"))
    assert checked == optimized, "checked and optimized original typed Rust disagree"
    rows = decode_pairs(checked, specs)
    transcript = work / "paired-cases.jsonl"
    with transcript.open("x", encoding="utf-8") as output:
        for row in rows:
            record = {**row, "frame": row["frame"].hex(), "expected": row["expected"].hex()}
            output.write(json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n")
    report["typed_oracle"] = {
        "schema": "codex.hia.intuition-admission-typed-pairs.v1",
        "case_count": len(rows), "profiles_equal": True,
        "case_families": dict(sorted(Counter(row["label"].split("/", 1)[0] for row in rows).items())),
        "status_counts": dict(sorted(Counter(row["status"] for row in rows).items())),
        "specifications": identity(source_path), "typed_batch": identity(input_path),
        "original_outputs": {profile: identity(path) for profile, path in streams.items()},
        "paired_jsonl": identity(transcript),
        "semantics": "Every result is emitted by the unchanged original Rust admission with the original canonical encoders and Digest32 implementation. Native or adapter results never generate expected output.",
    }
    report.setdefault("inputs", {})
    manifest = json.loads(MANIFEST.read_bytes())
    paths = [Path(__file__), HERE / "intuition_admission_cases.py",
             HERE / "automation_interval_math_oracle.py", MANIFEST]
    paths.extend(ROOT / row["path"] for row in manifest["files"].values())
    paths.extend(ROOT / manifest[key]["path"] for key in ("framing", "dependency_authority", "original_manifest"))
    paths.extend([source_path, input_path, transcript, *streams.values()])
    for path in paths:
        row = identity(path)
        report["inputs"][str(path.resolve(strict=True))] = row["sha256"]
    return rows
