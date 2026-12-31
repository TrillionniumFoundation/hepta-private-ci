"""Compile the byte-exact da8 coefficient helper against its locked standard SHA2."""
import sys

if sys.flags.optimize:
    raise RuntimeError("NDU qualification requires non-optimized Python")

from collections import Counter
import hashlib
import json
from pathlib import Path

from ndu_coefficient_profile_cases import cases, pack_blob, records, word
from ndu_coefficient_profile_dependencies import build_sha2
from intuition_request_admission_dependencies import LIMIT, command, identity, track, write_json
from intuition_request_admission_oracle import original_toolchain_snapshot

HERE = Path(__file__).resolve().parent
FIXTURE = HERE.parent / "fixtures/ndu_coefficient_profile"
MANIFEST = FIXTURE / "manifest.json"
REVISION = "da8cdade9b8909c856f143e8bbd063017b95d624"
TREE = "4dece17fffd9ed79ec61999b8b85f3ba65f0df87"
MANIFEST_SHA = "28a164adb58ba663189560ed77fceebb550a4c996895d3004942a3896dd2c1b8"
CORPUS_CASES = 798
CORPUS_BYTES = 319_200
CORPUS_SHA = "648c28b07c958433fee8a763b3f8a8d5e0a2c7972988e15ebe1447fda26bd318"
LABELS_SHA = "999d07ae35e2055e8820b783dbc0694019775c728e8460094a79f6a1915d0139"
EXPECTED_STATUSES = {0: 594, 1: 14, 2: 132, 3: 56, 4: 2}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def git_blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def fixture_path(name):
    if Path(name).name != name:
        raise ValueError("original fixture path is not one file name")
    return FIXTURE / name


def admit_originals(report):
    if track(report, MANIFEST)["sha256"] != MANIFEST_SHA:
        raise ValueError("frozen coefficient manifest differs")
    manifest = json.loads(MANIFEST.read_bytes())
    if (manifest["schema"] != "codex.hia.ndu-coefficient-profile-originals.v1"
            or manifest["source_commit"] != REVISION or manifest["source_tree"] != TREE
            or manifest["historical_qualification_transferred"] is not False
            or len(manifest["files"]) != 8 or len(manifest["slices"]) != 13):
        raise ValueError("original coefficient source identity differs")
    originals, names = {}, set()
    for row in manifest["files"]:
        path = fixture_path(row["fixture"])
        raw = path.read_bytes()
        track(report, path, row)
        if (git_blob(raw) != row["git_blob"] or row["source_path"] in originals
                or row["fixture"] in names):
            raise ValueError("full original source or unique identity differs")
        originals[row["source_path"]] = raw
        names.add(row["fixture"])
    for row in manifest["slices"]:
        path = fixture_path(row["fixture"])
        track(report, path, row)
        if row["fixture"] in names:
            raise ValueError("duplicate original source slice")
        names.add(row["fixture"])
        raw = originals[row["source_path"]][row["byte_start"]:row["byte_end"]]
        if path.read_bytes() != raw:
            raise ValueError("exact original function/type slice differs")
    lock = manifest["original_cargo_lock"]
    path = fixture_path(lock["fixture"])
    track(report, path, lock)
    if lock["source_commit"] != REVISION or git_blob(path.read_bytes()) != lock["git_blob"]:
        raise ValueError("complete original dependency lock differs")
    report["original_authority"] = {
        "revision": REVISION, "tree": TREE, "manifest_sha256": MANIFEST_SHA,
        "full_source_files": 8, "exact_slices": 13, "historical_results_reused": False,
        "oracle_kind": "extracted original function and exact value types",
        "whole_workspace_qualified": False, "standard_sha2_used": True,
    }
    return manifest


def compose_driver(work, manifest, report):
    template = HERE / "ndu_coefficient_profile_oracle_driver.rs.txt"
    track(report, template)
    admitted = {row["fixture"] for row in manifest["slices"]}

    def fragments(names):
        filenames = [name + ".rs.txt" for name in names]
        if any(name not in admitted for name in filenames):
            raise ValueError("unadmitted original driver fragment")
        return "\n".join(fixture_path(name).read_text() for name in filenames)

    replacements = {
        "DIGEST_TYPE": fragments(("digest_type",)),
        "DIGEST_METHODS": fragments((
            "digest_zero", "digest_from_array", "digest_of_bytes",
            "digest_as_array", "digest_is_zero")),
        "DIGEST_FORMAT": fragments(("digest_debug", "digest_display")),
        "COEFFICIENT_TYPES": fragments(("coefficient_types",)),
        "COEFFICIENT_ERROR": fragments(("coefficient_error",)),
        "COVARIANCE_TYPES": fragments(("covariance_types",)),
        "CONVERSION_TYPES": fragments(("conversion_types",)),
        "ORIGINAL_ADMISSION": fragments(("admit_ndu_coefficient_profile",)),
    }
    text = template.read_text()
    for name, value in replacements.items():
        marker = "@" + name + "@"
        if text.count(marker) != 1:
            raise ValueError("original driver placeholder differs")
        text = text.replace(marker, value)
    if "@" in text:
        raise ValueError("unsubstituted original driver placeholder")
    path = work / "exact-original-coefficient-driver.rs"
    with path.open("x") as stream:
        stream.write(text)
    track(report, path)
    return path


def original_answer(answer):
    if len(answer) < 8:
        raise ValueError("partial original status")
    status = word(answer, 0)
    if status == 0:
        if len(answer) != 289 or hashlib.sha256(answer[40:]).digest() != answer[8:40]:
            raise ValueError("actual original standard digest or captured preimage differs")
        return status, answer[40:]
    if status not in (1, 2, 3, 4) or len(answer) != 8:
        raise ValueError("unrecognized original semantic error")
    return status, b""


def run_admitted(work, rustc, host, manifest, report):
    version = command([rustc, "--version", "--verbose"], work, "01-rustc-version",
                      report, group="original").read_text()
    if not version.startswith("rustc 1.96.0 ") or f"host: {host}\n" not in version:
        raise ValueError("original coefficient qualification requires explicit Rust 1.96 on Linux")
    sha2, closure = build_sha2(work, rustc, host, FIXTURE, manifest, report)
    driver = compose_driver(work, manifest, report)
    inputs = work / "original-input.bin"
    labels = []
    with inputs.open("xb") as stream:
        for case in cases():
            labels.append(case.label)
            stream.write(pack_blob(case.source))
    current = track(report, inputs)
    if (len(labels) != CORPUS_CASES or len(set(labels)) != CORPUS_CASES
            or current["bytes"] != CORPUS_BYTES or current["bytes"] > LIMIT
            or current["sha256"] != CORPUS_SHA
            or sha(json.dumps(labels, separators=(",", ":")).encode()) != LABELS_SHA):
        raise ValueError("complete fixed coefficient corpus differs")
    inventory = work / "case-inventory.json"
    write_json(inventory, {"labels": labels, "count": len(labels)})
    track(report, inventory)
    answers = []
    for index, (name, optimization, overflow) in enumerate(
            (("o0_checked", "0", "yes"), ("o3_unchecked", "3", "no"))):
        binary = work / ("original-" + name)
        number = 2 + index * 2
        command([rustc, "--edition=2024", "--crate-name", "frozen_ndu_coefficient_oracle",
                 "-C", f"opt-level={optimization}", "-C", f"overflow-checks={overflow}",
                 "--extern", f"sha2={sha2}", "-L", f"dependency={closure}",
                 "-L", f"native={closure}", driver, "-o", binary],
                work, f"{number:02}-compile-{name}", report, group="original")
        track(report, binary)
        answer = command([binary], work, f"{number + 1:02}-execute-{name}",
                         report, group="original", stdin=inputs)
        statuses = Counter(original_answer(row)[0] for row in records(answer))
        if statuses != Counter(EXPECTED_STATUSES):
            raise ValueError("complete actual original outcome inventory differs")
        answers.append(answer)
    if identity(answers[0])["sha256"] != identity(answers[1])["sha256"]:
        raise ValueError("actual original optimization/overflow profiles disagree")
    if len(report["original_commands"]) != 5 or len(report["dependency_commands"]) != 2:
        raise ValueError("fixed original/dependency command inventory differs")
    report.update(original_cases=len(labels), original_statuses=dict(EXPECTED_STATUSES),
                  original_rust_oracle_executed=True, original_profiles_equal=True,
                  original_preimages_captured=True, original_errors_preserved=True)
    return inputs, answers[0]


def run_originals(work, rustc, report):
    manifest = admit_originals(report)
    rustc = Path(rustc).resolve(strict=True)
    if rustc.name != "rustc":
        raise ValueError("actual compiler executable required")
    host = "x86_64-unknown-linux-gnu"
    before = original_toolchain_snapshot(rustc, host, report, record_inputs=True)
    write_json(work / "original-toolchain-before.json", before)
    report["original_toolchain"] = {
        "before": track(report, work / "original-toolchain-before.json"), "unchanged": False}
    try:
        return run_admitted(work, rustc, host, manifest, report)
    finally:
        after = original_toolchain_snapshot(rustc, host, report, record_inputs=False)
        write_json(work / "original-toolchain-after.json", after)
        report["original_toolchain"].update(
            after=track(report, work / "original-toolchain-after.json"), unchanged=before == after)
        if before != after:
            raise ValueError("actual compiler or complete standard-library file set changed")

