"""Execute exact f713 encoding functions with the original standard hash crate."""
from pathlib import Path
import hashlib
import json
import struct

from intuition_encoding_cases import cases, pack_blob, pack_case, records, unpack_case, word
from intuition_encoding_dependencies import build_sha2
from intuition_request_admission_dependencies import LIMIT, command, identity, track, write_json
from intuition_request_admission_oracle import original_toolchain_snapshot

HERE = Path(__file__).resolve().parent
FIXTURE = HERE / "fixtures/intuition_encoding"
MANIFEST = FIXTURE / "manifest.json"
REVISION = "f7134ce85523c2b7839941c9b14e3e6b90d2640f"
TREE = "561ae488f54ecaa2bbb91cb9f324cd6b37eabecf"
MANIFEST_SHA = "0ab6e6551c3a599fac02b6297399127b7686d58d407c2a1128f8b8d7d74c3561"
CORPUS_CASES = 962
CORPUS_BYTES = 29_080_632
CORPUS_SHA = "9afb16ad7f4de8fefcbba3ce78b5e65e85c3cddc9eac357d76ff888903f107ab"
LABELS_SHA = "c22921fa6961737f19772de16ec7883ccde3e72d5a8e98f2dab76a60ef1658d1"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def git_blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def fixture_path(name):
    if Path(name).name != name:
        raise ValueError("oracle fixture path is not a single file name")
    return FIXTURE / name


def admit_originals(report):
    if track(report, MANIFEST)["sha256"] != MANIFEST_SHA:
        raise ValueError("frozen encoding authority manifest differs")
    manifest = json.loads(MANIFEST.read_bytes())
    if (manifest["schema"] != "codex.hia.intuition-encoding-original.v1"
            or manifest["source_commit"] != REVISION or manifest["source_tree"] != TREE
            or manifest["historical_qualification_transferred"] is not False):
        raise ValueError("encoding original source identity differs")
    originals = {}
    for row in [*manifest["files"], *manifest["value_sources"]]:
        path = fixture_path(row["fixture"])
        checked, raw = track(report, path), path.read_bytes()
        if checked["sha256"] != row["sha256"] or git_blob(raw) != row["git_blob"]:
            raise ValueError("full original source bytes or Git blob differ")
        source_path = row.get("source_path", row.get("path"))
        if source_path in originals:
            raise ValueError("duplicate original source authority")
        originals[source_path] = raw
        for function in row.get("functions", []):
            actual = b"".join(raw.splitlines(keepends=True)[function["start_line"] - 1:function["end_line"]])
            frozen = fixture_path(function["fixture"])
            track(report, frozen, function)
            if actual != frozen.read_bytes():
                raise ValueError("exact original function line range differs")
    slices = [manifest["candidate_bound"], manifest["calibrated_type_block"], *manifest["production_slices"],
              *manifest["digest_methods"], *manifest["receipt_expressions"]]
    for row in slices:
        path = fixture_path(row["fixture"])
        raw = originals[row["source_path"]][row["byte_start"]:row["byte_end"]]
        if "original_fragment_sha256" in row:
            if sha(raw) != row["original_fragment_sha256"]:
                raise ValueError("original receipt statement bytes differ")
            raw = row["prefix"].encode() + raw + row["suffix"].encode()
        if path.read_bytes() != raw or track(report, path)["sha256"] != row["sha256"]:
            raise ValueError("original type/helper/receipt expression differs")
    lock = manifest["original_cargo_lock"]
    path = fixture_path(lock["fixture"])
    track(report, path, lock)
    if lock["source_commit"] != REVISION or git_blob(path.read_bytes()) != lock["git_blob"]:
        raise ValueError("full original dependency lock identity differs")
    report["original_authority"] = {
        "revision": REVISION, "tree": TREE, "manifest_sha256": MANIFEST_SHA,
        "source_files": len(originals), "exact_functions": sum(len(row.get("functions", [])) for row in manifest["files"]),
        "exact_receipt_statement_blocks": len(manifest["receipt_expressions"]),
        "value_type_sources": 4, "live_hia_reference": False,
        "standard_sha2_used": True, "historical_results_reused": False,
    }
    return manifest


def compose_driver(work, manifest, report):
    template = HERE / "intuition_encoding_oracle_driver.rs.txt"
    track(report, template)
    text = template.read_text()
    replacements = {
        "BOUNDED_PATH": json.dumps(str(fixture_path("original_types_bounded.rs.txt"))),
        "FIXED_PATH": json.dumps(str(fixture_path("original_types_fixed.rs.txt"))),
        "IDENTITY_PATH": json.dumps(str(fixture_path("original_types_identity.rs.txt"))),
        "DIGEST_METHODS": "\n".join(fixture_path(row["fixture"]).read_text() for row in manifest["digest_methods"]),
        "CANDIDATE_BOUND": fixture_path("original_candidate_bound.rs.txt").read_text(),
        "CALIBRATED_TYPES": fixture_path("original_calibrated_types.rs.txt").read_text(),
        "ORIGINAL_FUNCTIONS": "\n".join(fixture_path(row["fixture"]).read_text()
                                        for file in manifest["files"] for row in file["functions"]),
        "PRODUCTION_TYPES": "\n".join(fixture_path(f"production_{name}.rs.txt").read_text() for name in (
            "BoundedValueError", "CanonicalRiskRuleV1", "ProductionSlowPathReasonV1", "ProductionDispositionV1",
            "QualifiedCalibratedError", "ProductionPolicyError")),
        "PRODUCTION_HELPERS": "\n".join(fixture_path(f"production_{name}.rs.txt").read_text() for name in (
            "push_production_disposition", "push_id", "risk_code", "risk_rule_code")),
        "PRODUCTION_EXPRESSION": fixture_path("original_production_expression.rs.txt").read_text(),
        "V2_EXPRESSION": fixture_path("original_v2_expression.rs.txt").read_text(),
        "V3_EXPRESSION": fixture_path("original_v3_expression.rs.txt").read_text(),
    }
    for name, value in replacements.items():
        marker = "@" + name + "@"
        if text.count(marker) != 1:
            raise ValueError("original scaffold placeholder differs")
        text = text.replace(marker, value)
    if "@" in text:
        raise ValueError("unsubstituted original scaffold placeholder")
    path = work / "exact-original-driver.rs"
    with path.open("x") as stream:
        stream.write(text)
    track(report, path)
    return path


def check_bindings(original, bound):
    original_frames, original_companion = unpack_case(original)
    frames, companion = unpack_case(bound)
    if companion != original_companion or len(frames) != len(original_frames):
        raise ValueError("original binder changed transport inventory")
    for index, (before, after) in enumerate(zip(original_frames, frames, strict=True)):
        if index == 0 and word(before, 8) == 2:
            if len(before) != len(after) or before[:464] != after[:464] or before[496:] != after[496:]:
                raise ValueError("original binder changed a non-candidate-digest field")
        elif before != after:
            raise ValueError("original binder changed an unrelated frame")


def run_admitted(work, rustc, host, manifest, report):
    version = command([rustc, "--version", "--verbose"], work, "01-rustc-version", report, group="original").read_text()
    if not version.startswith("rustc 1.96.0 ") or f"host: {host}\n" not in version:
        raise ValueError("original encoder qualification requires explicit Rust 1.96 on Linux")
    sha2, closure = build_sha2(work, rustc, host, FIXTURE, manifest, report)
    driver = compose_driver(work, manifest, report)
    inputs = work / "original-unbound.bin"
    labels = []
    with inputs.open("xb") as stream:
        for case in cases():
            labels.append(case.label)
            stream.write(pack_blob(pack_case(case)))
    if inputs.stat().st_size > LIMIT:
        raise ValueError("original corpus exceeds the unchanged byte limit")
    report["original_unbound_input"] = track(report, inputs)
    labels_sha = sha(json.dumps(labels, sort_keys=True, separators=(",", ":")).encode())
    if (len(labels) != CORPUS_CASES or labels_sha != LABELS_SHA
            or report["original_unbound_input"]["bytes"] != CORPUS_BYTES
            or report["original_unbound_input"]["sha256"] != CORPUS_SHA):
        raise ValueError("complete fixed canonical-encoding corpus differs")
    write_json(work / "case-inventory.json", {"labels": labels, "count": len(labels)})
    track(report, work / "case-inventory.json")
    observed = []
    for index, (name, optimization, overflow) in enumerate((("o0_checked", "0", "yes"), ("o3_unchecked", "3", "no"))):
        binary = work / f"original-{name}"
        number = 2 + index * 3
        command([rustc, "--edition=2024", "--crate-name", "frozen_intuition_encoding_oracle",
                 "-C", f"opt-level={optimization}", "-C", f"overflow-checks={overflow}",
                 "--extern", f"sha2={sha2}", "-L", f"dependency={closure}", "-L", f"native={closure}",
                 driver, "-o", binary], work, f"{number:02}-compile-{name}", report, group="original")
        track(report, binary)
        bound = command([binary, "bind"], work, f"{number + 1:02}-bind-{name}", report, group="original", stdin=inputs)
        seen = 0
        for original, current in zip(records(inputs), records(bound), strict=True):
            check_bindings(original, current)
            seen += 1
        if seen != len(labels):
            raise ValueError("original binding case count differs")
        expected = command([binary, "encode"], work, f"{number + 2:02}-encode-{name}", report, group="original", stdin=bound)
        seen = 0
        for answer in records(expected):
            if len(answer) < 33 or hashlib.sha256(answer[32:]).digest() != answer[:32]:
                raise ValueError("actual original standard hash or captured preimage differs")
            seen += 1
        if seen != len(labels):
            raise ValueError("original encoding case count differs")
        observed.append((bound, expected))
    for index in (0, 1):
        if identity(observed[0][index])["sha256"] != identity(observed[1][index])["sha256"]:
            raise ValueError("original overflow/optimization profiles disagree")
    if len(report["original_commands"]) != 7 or len(report["dependency_commands"]) != 2:
        raise ValueError("original process inventory differs")
    report.update(original_cases=len(labels), original_rust_oracle_executed=True,
                  original_profiles_equal=True, original_preimages_captured=True)
    return observed[0]


def run_originals(work, rustc, report):
    manifest = admit_originals(report)
    rustc = Path(rustc).resolve(strict=True)
    if rustc.name != "rustc":
        raise ValueError("actual compiler executable required")
    host = "x86_64-unknown-linux-gnu"
    before = original_toolchain_snapshot(rustc, host, report, record_inputs=True)
    write_json(work / "original-toolchain-before.json", before)
    report["original_toolchain"] = {"before": track(report, work / "original-toolchain-before.json"), "unchanged": False}
    try:
        return run_admitted(work, rustc, host, manifest, report)
    finally:
        after = original_toolchain_snapshot(rustc, host, report, record_inputs=False)
        write_json(work / "original-toolchain-after.json", after)
        report["original_toolchain"].update(after=track(report, work / "original-toolchain-after.json"), unchanged=before == after)
        if before != after:
            raise ValueError("original compiler or complete standard-library file set changed")
